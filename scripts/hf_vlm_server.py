#!/usr/bin/env python3
"""Minimal OpenAI-compatible server for VLMs that vLLM 0.11 cannot serve (Molmo2, LLaVA-OV-1.5).

Serves the subset of /v1/chat/completions that blockmind.openai_compat_client sends, so these
models run the frozen benchmarks exactly like the vLLM-served ones:
  - the model's own processor and chat template (as on its model card), images as data URLs
  - greedy decoding at temperature 0 (or unset); sampling when a temperature > 0 is sent
    (Level 2 temperature-1 repeats), with the request's top_p / top_k if given
  - response_format json_schema -> xgrammar constrained decoding (the same grammar engine
    vLLM uses), stop tokens = the checkpoint's end-of-turn ids
  - one request at a time (a lock); concurrent HTTP clients just queue
Model quirks handled here, and recorded in the run's engine config:
  - Molmo2's template has no system role: the system text is placed at the top of the user
    text, separated by a blank line (the template puts the image first in either case)

Run with the `vlm` env:  CUDA_VISIBLE_DEVICES=0 python scripts/hf_vlm_server.py --model allenai/Molmo2-8B --port 8011
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import torch
import transformers
import xgrammar as xgr
from PIL import Image

SUPPORTED = ("allenai/Molmo2-8B", "lmms-lab/LLaVA-OneVision-1.5-8B-Instruct")


def decode_image(url):
    if not url.startswith("data:") or ";base64," not in url:
        raise ValueError("only base64 data URLs are supported")
    return Image.open(io.BytesIO(base64.b64decode(url.split(";base64,", 1)[1]))).convert("RGB")


def split_messages(messages):
    """OpenAI messages -> (system text, [(kind, value)] user parts in order). Single user turn only."""
    system, parts, users = "", [], 0
    for message in messages:
        if message["role"] == "system":
            system += message["content"] if isinstance(message["content"], str) else "".join(
                p["text"] for p in message["content"] if p["type"] == "text")
        elif message["role"] == "user":
            users += 1
            content = message["content"]
            for part in ([{"type": "text", "text": content}] if isinstance(content, str) else content):
                if part["type"] == "text":
                    parts.append(("text", part["text"]))
                elif part["type"] == "image_url":
                    parts.append(("image", decode_image(part["image_url"]["url"])))
                else:
                    raise ValueError(f"unsupported content part {part['type']}")
        else:
            raise ValueError(f"unsupported role {message['role']}")
    if users != 1:
        raise ValueError("exactly one user message is supported")
    return system, parts


class Backend:
    def __init__(self, model_id, device, dtype):
        self.model_id = model_id
        self.device = device
        if model_id == "lmms-lab/LLaVA-OneVision-1.5-8B-Instruct":
            import flash_attn  # noqa: F401  (remote code imports it)
            import transformers.modeling_flash_attention_utils as fa_utils
            if not hasattr(fa_utils, "flash_attn_varlen_func"):
                fa_utils.flash_attn_varlen_func = flash_attn.flash_attn_varlen_func
            self.processor = transformers.AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
            # flash attention: the default sdpa vision path builds a dense mask over the patches of
            # all images in a request (12 frames -> ~80k^2), which does not fit on a 48 GB GPU;
            # flash_attn_varlen computes the same per-image attention without it
            self.model = transformers.AutoModelForCausalLM.from_pretrained(
                model_id, trust_remote_code=True, dtype=dtype, device_map=device,
                attn_implementation="flash_attention_2")
        elif model_id == "allenai/Molmo2-8B":
            self.processor = transformers.AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
            self.model = transformers.AutoModelForImageTextToText.from_pretrained(
                model_id, trust_remote_code=True, dtype=dtype, device_map=device)
        else:
            raise SystemExit(f"unsupported model {model_id}; supported: {SUPPORTED}")
        self.model.eval()
        self.tokenizer = self.processor.tokenizer
        gen_eos = self.model.generation_config.eos_token_id
        gen_eos = gen_eos if isinstance(gen_eos, list) else [gen_eos] if gen_eos is not None else []
        im_end = self.tokenizer.convert_tokens_to_ids("<|im_end|>")
        self.stop_ids = sorted({i for i in [*gen_eos, self.tokenizer.eos_token_id, im_end]
                                if isinstance(i, int) and i >= 0})
        vocab = self.model.get_output_embeddings().weight.shape[0]
        info = xgr.TokenizerInfo.from_huggingface(self.tokenizer, vocab_size=vocab, stop_token_ids=self.stop_ids)
        self.compiler = xgr.GrammarCompiler(info)
        self.grammars = {}

    def inputs(self, system, parts):
        if self.model_id == "allenai/Molmo2-8B":
            texts = [v for k, v in parts if k == "text"]
            if system:
                texts[0] = system + "\n\n" + texts[0]
            content, t = [], iter(texts)
            for kind, value in parts:
                content.append({"type": "text", "text": next(t)} if kind == "text" else {"type": "image", "image": value})
            return self.processor.apply_chat_template([{"role": "user", "content": content}], tokenize=True,
                                                      add_generation_prompt=True, return_tensors="pt", return_dict=True)
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": [{"type": "text", "text": v} if k == "text" else {"type": "image"}
                                                     for k, v in parts]})
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        images = [v for k, v in parts if k == "image"]
        return self.processor(text=[text], images=images or None, return_tensors="pt")

    def generate(self, body):
        unknown = set(body) - {"model", "messages", "max_tokens", "temperature", "top_p", "top_k", "seed",
                               "response_format", "chat_template_kwargs"}
        if unknown:
            raise ValueError(f"unsupported request fields {sorted(unknown)}")
        if body.get("chat_template_kwargs"):
            raise ValueError("this model has no template switches (no thinking mode)")
        temperature = float(body.get("temperature") or 0.0)
        sampling = ({"do_sample": True, "temperature": temperature, "top_p": body.get("top_p", 1.0),
                     "top_k": body.get("top_k", 0)} if temperature > 0 else
                    {"do_sample": False, "temperature": None, "top_p": None, "top_k": None})
        system, parts = split_messages(body["messages"])
        inputs = self.inputs(system, parts)
        inputs = {k: v.to(self.model.device) if hasattr(v, "to") else v for k, v in inputs.items()}
        processors = []
        fmt = body.get("response_format")
        if fmt:
            if fmt.get("type") != "json_schema":
                raise ValueError("only json_schema response formats are supported")
            # keep the schema's own property order: the grammar forces fields in that order,
            # exactly as vLLM's xgrammar backend does
            schema = json.dumps(fmt["json_schema"]["schema"])
            if schema not in self.grammars:
                self.grammars[schema] = self.compiler.compile_json_schema(schema)
            processors.append(xgr.contrib.hf.LogitsProcessor(self.grammars[schema]))
        max_new = int(body.get("max_tokens") or 256)
        with torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=max_new, **sampling, repetition_penalty=None,
                                      eos_token_id=self.stop_ids, logits_processor=processors or None)
        new = out[0, inputs["input_ids"].shape[1]:].tolist()
        stopped = bool(new) and new[-1] in self.stop_ids
        text = self.tokenizer.decode(new, skip_special_tokens=True).strip()
        return text, ("stop" if stopped or len(new) < max_new else "length"), inputs["input_ids"].shape[1], len(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, choices=SUPPORTED)
    ap.add_argument("--port", type=int, default=8011)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--dtype", choices=["bfloat16", "float32"], default="bfloat16")
    args = ap.parse_args()
    backend = Backend(args.model, args.device, getattr(torch, args.dtype))
    lock = threading.Lock()
    version = f"hf-transformers-{transformers.__version__}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, value):
            data = json.dumps(value).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                self.send(200, {"status": "ok"})
            elif self.path == "/v1/models":
                self.send(200, {"data": [{"id": args.model}]})
            elif self.path == "/version":
                self.send(200, {"version": version})
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                return self.send(404, {"error": "not found"})
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if body.get("model") != args.model:
                    return self.send(400, {"error": "unknown model"})
                with lock:
                    t0 = time.monotonic()
                    text, finish, n_in, n_out = backend.generate(body)
                print(json.dumps({"event": "request", "prompt_tokens": n_in, "completion_tokens": n_out,
                                  "finish": finish, "seconds": round(time.monotonic() - t0, 2)}), flush=True)
            except ValueError as exc:
                return self.send(400, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"event": "error", "type": type(exc).__name__, "message": str(exc)[:300]}), flush=True)
                return self.send(500, {"error": type(exc).__name__})
            self.send(200, {"id": f"hfcmpl-{uuid.uuid4().hex}", "object": "chat.completion", "model": args.model,
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                                         "finish_reason": finish}],
                            "usage": {"prompt_tokens": n_in, "completion_tokens": n_out,
                                      "total_tokens": n_in + n_out}})

    print(json.dumps({"event": "ready", "model": args.model, "version": version, "stop_ids": backend.stop_ids}), flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
