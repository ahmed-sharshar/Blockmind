#!/usr/bin/env python3
"""BLOCKMIND final run (2026-12-09): one model interface for every final runner (Stage 1, Stage 2, question sets).

API (the Stage 2 and question-set runners call it; keep it exact):

    be = make_backend(model, *, stage="s1"|"s2"|"q", gpus=None, port=None, free_text=None, log_dir=None,
                      effort=None, workers=None)
        model      open models: the registry tag (stage s1: scripts/open_models_stage1.REGISTRY, e.g. glm46v_flash and
                   glm46v_flash_think are two configurations; stage s2 / q: scripts/open_models_stage2.REGISTRY, one tag per
                   model, thinking chosen per request). Closed models: the id in blockmind/level2/runner.MODELS.
        gpus/port  local servers only ("1,3" or ["1", "3"]); GPUs from final_common.ALLOWED_GPUS, "2" only while the
                   final pool holds final_common.GPU2_LOCK, never 0 / 4 / 5.
        free_text  None = automatic (True for the Kimi-VL tags, whose grammar engine is broken: l1_v5_open.FREE_TEXT);
                   True = no grammar is sent even when a schema is given. The caller then states the keys in the
                   prompt (Stage 1 prompts do; Stage 2 / q prompts add final_s2_prompts.format_line(schema)) and parses with
                   extract_json_object + its strict parser (be.free_text tells the caller).
        log_dir    server logs (local) and the batch-id file batches.json (closed, run_batch).
        effort     closed reasoning models only; default CLOSED_EFFORT (recorded in settings()).
        workers    concurrency of run_batch's synchronous path.
    be.start(); be.stop()            # local servers (vLLM / scripts/hf_vlm_server.py), stopped by PID; no-op for APIs
    out = be.complete(system=str, blocks=[{"type": "text", "text": ...} |
                                          {"type": "image", "path": ..., "sha256": ..., "media": "image/png|jpeg"}],
                      schema=dict|None, answer_tokens=int, thinking=bool, sampling="greedy"|"default",
                      cache_prefix_blocks=int|None, request_id=str)
        -> {"text": answer text, "reasoning": str|None, "stop_reason": str, "model_version": str,
            "usage": {"input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens"},
            "raw": provider response, "cost_usd": float|None}
        Failures raise BackendError (.status_code, .category, .retryable); the caller logs and retries.
    be.run_batch(requests) -> iterator of (request_id, out)
        requests: [complete() keyword dicts, each with its request_id]. Anthropic Message Batches, the OpenAI Batch
        API and the Gemini Batch API (50% price): submitted ids are written to <log_dir>/batches.json before polling,
        so an interrupted call resumes the same batches; a failed result yields out = {"error": {...}} and is
        re-submitted by a later call. Local servers: synchronous, `workers` requests at a time, same output.
    be.settings() -> dict for run.json (provider, model, temperature / sampling actually used, thinking, reasoning
        cap, effort, image resolution policy, ...); be.identity() -> the part that enters every request identity.

Fixed policy (final_common):
  reasoning cap     S1_REASONING_CAP for stage s1, S2_REASONING_CAP for s2 / q. Open models: the reasoning allowance
                    (the answer budget comes on top). Closed models: max_tokens = cap + answer_tokens whenever the model
                    thinks (the provider counts reasoning as output); effort as recorded.
  sampling          "greedy" = the single-answer policy: temperature 0, seed 0 for non-thinking open configurations;
                    the model card's sampling for open thinking configurations (vendors warn against greedy decoding
                    there); provider fixed for closed reasoning models (no temperature is sent).
                    "default" = sampling on (stability reruns, 3-sample families): thinking configurations as above;
                    non-thinking open configurations the card's recommended non-thinking sampling (NONTHINK_SAMPLING,
                    with its source); closed reasoning models provider fixed.
  serving           stage s1: the model's recorded Stage 1 engine config (results/human_benchmark/<tag>_all_aspects_v3/
                    open_model_engine.json must still match the registry) with --limit-mm-per-prompt 2, exactly as
                    scripts/l1_v5_open.py serves it. Stage s2 / q: the model's --think-all recipe from
                    scripts/open_models_stage2.py with the reasoning allowance set to S2_REASONING_CAP for every model.
  usage             input_tokens = every prompt token (cached ones included); cached_input_tokens = cache reads;
                    output_tokens = answer + reasoning; reasoning_tokens = the provider's reasoning count (None where
                    the provider or server does not report it: Anthropic, local servers).

  $PY scripts/final_backends.py settings --model glm46v_flash_think --stage s1     # print the settings record
"""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import urllib.request

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import open_models_stage1 as L1  # noqa: E402
import open_models_stage2 as O  # noqa: E402
from blockmind import config  # noqa: E402
from blockmind.level2 import runner as L2R  # noqa: E402  (MODELS: closed-model capabilities and rates)
from blockmind.openai_compat_client import LocalVLMClient, ProviderError  # noqa: E402

# Stage 1 serving: the engine settings a resumed run must match, and the thinking-on client wrapper
ENGINE_KEYS = ("model", "engine", "checkpoint_revision", "server_version", "server_args",
               "request_extra", "reasoning_allowance", "overlay", "thinking")
THINK_BUDGET = 4000   # placeholder budget the client replaces with the configured reasoning allowance


class ThinkingEverywhere:
    """Thinking-on run: every frozen request (temperature 0, thinking disabled, 256 tokens) is sent
    in the model's thinking mode instead. The client uses the configured allowance and the
    checkpoint's sampling defaults. The runner's cost guard assumes a 256-token answer, so output
    tokens are reported capped at 256 (the true count stays in usage.total_completion_tokens)."""

    def __init__(self, client):
        self.client, self.messages = client, self

    def create(self, *, max_tokens, temperature=None, thinking=None, **kwargs):
        raw = self.client.create(max_tokens=max_tokens + THINK_BUDGET, temperature=None,
                                 thinking={"type": "enabled", "budget_tokens": THINK_BUDGET}, **kwargs).model_dump()
        usage = raw.setdefault("usage", {})
        usage["total_completion_tokens"] = usage.get("output_tokens", 0)
        usage["output_tokens"] = min(usage["total_completion_tokens"], max_tokens)
        return _Raw(raw)

    def served_models(self):
        return self.client.served_models()

    def server_version(self):
        return self.client.server_version()


class _Raw:
    def __init__(self, raw):
        self._raw = raw

    def model_dump(self, mode="json"):
        return self._raw


S1_ENGINE_KEYS = ENGINE_KEYS

STAGES = ("s1", "s2", "q")
FREE_TEXT = frozenset({"kimivl_a3b_thinking2506", "kimivl_a3b_instruct"})   # answered without the JSON grammar
ONE_IMAGE, TWO_IMAGES = '{"image":1,"video":0}', '{"image":2,"video":0}'
POOL_OWNER = "final_pool"                       # owner written into final_common.GPU2_LOCK by scripts/final_pool.py
GPU_TOTAL_MB = 49140
STREAM_ABOVE = 16000                            # Anthropic SDK: longer requests must stream (timeout guard)
BATCH_DISCOUNT = 0.5
BATCH_MAX_ITEMS, BATCH_MAX_BYTES = 2000, 150_000_000
BATCH_POLL_SECONDS = 60
HUNG_SERVER = "Expected a cached item for mm_hash"   # vLLM 0.11 multimodal-cache fault (CLAUDE.md): server hangs

# Effort of the closed reasoning models (adaptive thinking; it cannot be switched off on these). Sonnet 5.5 = high and
# Opus 5.5 = medium follow the effort check of docs/level2_final_analysis_results.md section 6 ("the lowest effort at
# which the model thinks on most thinking requests"; Sonnet 5.5 at low / medium returned reasoning on 13% of thinking
# requests). The others have no measurement yet: medium until the trial run on the dev split applies the same rule.
CLOSED_EFFORT = {"claude-sonnet-5-5": "high", "claude-opus-5-5": "medium"}

# Closed models added after blockmind/level2 was frozen (the newest Astra and Sol). Registered into
# runner.MODELS at import, in the frozen table's format: rates = input, output, cache write (= input; OpenAI caching is
# automatic), cache read, USD per million tokens, standard tier, from developers.openai.com/api/docs/pricing on
# 2026-12-10 (batch = 50%, BATCH_DISCOUNT). Max output 128,000 from the model pages; effort levels as gpt-6-astra.
EXTRA_CLOSED_MODELS = {
    "gpt-6.2-astra": {"rates": (8.00, 40.00, 8.00, 0.40), "thinking": "adaptive", "can_disable": False,
                      "sampling": False, "provider": "openai", "max_output": 128000,
                      "efforts": ("low", "medium", "high", "xhigh")},
    "gpt-6.2-sol": {"rates": (2.00, 10.00, 2.00, 0.10), "thinking": "adaptive", "can_disable": False,
                    "sampling": False, "provider": "openai", "max_output": 128000,
                    "efforts": ("low", "medium", "high", "xhigh")},
    # GPT-6.3 Astra (released 2026-12-11; same prices as GPT-6.2 Astra on developers.openai.com/api/docs/pricing,
    # 2026-12-17; a cache write costs 1.25x input on GPT-5.6 and later, guides/prompt-caching); max output 128,000.
    "gpt-6.3-astra": {"rates": (8.00, 40.00, 10.00, 0.40), "thinking": "adaptive", "can_disable": False,
                      "sampling": False, "provider": "openai", "max_output": 128000,
                      "efforts": ("low", "medium", "high", "xhigh")},
    # Gemini 4 Neon and Hydrogen. Rates from aistudio.google.com/docs/pricing on 2026-12-17
    # (cache write = input: Gemini 4 caching is implicit; batch = 50%); max output and thinking from the Models API
    # (thinking cannot be switched off; thinkingLevel low / medium / high / xhigh).
    "gemini-4-neon": {"rates": (3.00, 15.00, 3.00, 0.15), "thinking": "adaptive", "can_disable": False,
                      "sampling": False, "provider": "gemini", "max_output": 65536,
                      "efforts": ("low", "medium", "high", "xhigh")},
    "gemini-4-hydrogen": {"rates": (1.50, 7.50, 1.50, 0.075), "thinking": "adaptive", "can_disable": False,
                          "sampling": False, "provider": "gemini", "max_output": 65536,
                          "efforts": ("low", "medium", "high", "xhigh")},
}
for _m, _caps in EXTRA_CLOSED_MODELS.items():
    L2R.MODELS.setdefault(_m, _caps)
CLOSED_EFFORT_DEFAULT = "medium"

# Non-thinking sampling for "sampling on" (stability reruns, 3-sample families), from each model card (HF snapshot
# README / generation_config.json in $HF_HOME, read 2026-12-09). Thinking configurations use the sampling
# recorded in their registry entries.
NONTHINK_SAMPLING = {
    "Qwen/Qwen3.6-27B-FP8": ({"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5},
                             "card: 'Instruct (or non-thinking) mode: temperature=0.7, top_p=0.80, top_k=20, min_p=0.0, "
                             "presence_penalty=1.5, repetition_penalty=1.0'"),
    "Qwen/Qwen3.6-35B-A3B-FP8": ({"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5},
                                 "card: same instruct-mode line as Qwen3.6-27B"),
    "openbmb/MiniCPM-V-4.7-35B-A3B-FP8": ({"temperature": 0.7, "top_p": 0.95, "top_k": 100, "min_p": 0.0,
                                           "presence_penalty": 0.0, "repetition_penalty": 1.03},
                                          "card: 'recommended instruct-mode sampling parameters'"),
    "zai-org/GLM-4.6V-Flash": ({"temperature": 0.8, "top_p": 0.6, "top_k": 2},
                               "card 'Evaluation Settings' = generation_config.json (the registry's thinking sampling; "
                               "the card also lists repetition_penalty 1.1, which the registry omits for thinking too)"),
    "AIDC-AI/Ovis2.5-9B": ({"temperature": 0.6, "top_p": 0.95, "top_k": 20, "repetition_penalty": 1.05},
                           "no mode-specific card line; generation_config.json (= the registry's thinking sampling)"),
    "OpenGVLab/InternVL3_5-14B": ({"temperature": 0.8, "top_p": 0.8},
                                  "no stated non-thinking recommendation; the card's OpenAI-API serving example"),
    "moonshotai/Kimi-VL-A3B-Instruct": ({"temperature": 0.2}, "card: 'For Instruct models, Temperature = 0.2'"),
    "allenai/Molmo2-8B": ({"temperature": 1.0}, "no recommendation in the card or generation_config.json: plain "
                                                "sampling at temperature 1"),
    "lmms-lab/LLaVA-OneVision-1.5-8B-Instruct": ({"temperature": 1.0}, "no recommendation (generation_config.json is "
                                                                       "near-greedy): plain sampling at temperature 1"),
}
HF_SAMPLING_KEYS = {"temperature", "top_p", "top_k"}      # what scripts/hf_vlm_server.py accepts


class BackendError(Exception):
    """One failed request. category: billing | authentication | forbidden | not_found | rate_limit | invalid_request |
    provider_error | transport | server_hung; retryable is True for transport, 408/409/429 and 5xx."""

    def __init__(self, message, *, status_code=None, category=None, retryable=None):
        super().__init__(message)
        self.status_code = status_code
        m = message.casefold()
        self.category = category or ("billing" if ("credit balance" in m or "billing" in m or "insufficient_quota" in m)
                                     else {401: "authentication", 403: "forbidden", 404: "not_found",
                                           429: "rate_limit", 400: "invalid_request"}.get(
                                         status_code, "transport" if status_code is None else "provider_error"))
        if self.category == "billing" and status_code == 429:
            retryable = False                    # OpenAI: quota exhausted comes back as 429
        self.retryable = (status_code is None or status_code in (408, 409, 429, 500, 502, 503, 504, 529)) \
            if retryable is None else retryable


def _gpus(gpus):
    if gpus is None:
        return []
    return [g.strip() for g in (gpus.split(",") if isinstance(gpus, str) else gpus) if str(g).strip()]


def gpu2_held():
    """GPU 2 may be used only while the final pool holds the shared lock (owner file written by final_pool.py)."""
    owner = C.GPU2_LOCK / "owner"
    return C.GPU2_LOCK.is_dir() and owner.exists() and owner.read_text().strip() == POOL_OWNER


def check_gpus(gpus):
    gpus = _gpus(gpus)
    if not gpus:
        raise ValueError("local models need --gpus")
    bad = [g for g in gpus if g in C.FORBIDDEN_GPUS]
    if bad:
        raise ValueError(f"GPU(s) {bad} are never used (final_common.FORBIDDEN_GPUS)")
    for g in gpus:
        if g == "2" and not gpu2_held():
            raise ValueError(f"GPU 2 only while the final pool holds {C.GPU2_LOCK} (owner {POOL_OWNER})")
        if g != "2" and g not in C.ALLOWED_GPUS:
            raise ValueError(f"GPU {g} is not in final_common.ALLOWED_GPUS {C.ALLOWED_GPUS}")
    return gpus


def gpu_free_mb():
    out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.free", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, check=True).stdout
    return {i.strip(): int(f) for i, f in (line.split(",") for line in out.strip().splitlines())}


def _sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class _Images:
    """base64 of each image path, read once, checked against the recorded sha256."""

    def __init__(self):
        self.cache, self.lock = {}, threading.Lock()

    def b64(self, path, digest):
        key = (str(path), digest)
        with self.lock:
            if key in self.cache:
                return self.cache[key]
        data = Path(path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise BackendError(f"image changed on disk: {path}", category="invalid_request", retryable=False)
        value = base64.b64encode(data).decode()
        with self.lock:
            if len(self.cache) > 4000:
                self.cache.clear()
            self.cache[key] = value
        return value


def anthropic_content(blocks, images, cache_prefix_blocks=None, ttl="1h"):
    """Our blocks -> Anthropic user content (base64 images, order kept); cache_control on the last prefix block."""
    content = []
    for b in blocks:
        if b["type"] == "text":
            content.append({"type": "text", "text": b["text"]})
        elif b["type"] == "image":
            content.append({"type": "image", "source": {"type": "base64", "media_type": b["media"],
                                                        "data": images.b64(b["path"], b["sha256"])}})
        else:
            raise ValueError(f"unknown block type {b['type']}")
    if cache_prefix_blocks:
        if not 0 < cache_prefix_blocks <= len(content):
            raise ValueError(f"cache_prefix_blocks {cache_prefix_blocks} outside 1..{len(content)}")
        content[cache_prefix_blocks - 1]["cache_control"] = {"type": "ephemeral", "ttl": ttl}
    return content


def _texts(raw):
    text = "".join(p.get("text", "") for p in raw.get("content", []) if p.get("type") == "text")
    think = "".join(p.get("thinking", "") or "" for p in raw.get("content", []) if p.get("type") == "thinking")
    return text, (think or raw.get("reasoning_text") or None)


# ── base ──────────────────────────────────────────────────────────────────────
class Backend:
    provider = "?"

    def __init__(self, model, stage, free_text=None, log_dir=None, workers=None):
        if stage not in STAGES:
            raise ValueError(f"stage must be one of {STAGES}")
        self.model, self.stage = model, stage
        self.cap = C.S1_REASONING_CAP if stage == "s1" else C.S2_REASONING_CAP
        self.free_text = bool(free_text)
        self.log_dir = Path(log_dir) if log_dir else None
        self.workers = workers or 4
        self.images = _Images()

    def start(self):
        return self

    def stop(self):
        return None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    def identity(self):
        """What enters every request identity (anything here changes the request ids)."""
        s = self.settings_static()
        return {k: s.get(k) for k in ("provider", "model", "stage", "reasoning_cap", "effort", "answer_format")}

    def settings(self):
        return self.settings_static()

    def run_batch(self, requests):
        """Synchronous fallback: `workers` requests at a time; errors come back as {"error": ...}."""
        requests = list(requests)
        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as pool:
            futures = {pool.submit(self._safe, r): r["request_id"] for r in requests}
            for fut in as_completed(futures):
                yield futures[fut], fut.result()

    def _safe(self, req):
        kw = dict(req)
        try:
            return self.complete(**kw)
        except BackendError as exc:
            return {"error": {"message": str(exc)[:500], "status_code": exc.status_code, "category": exc.category,
                              "retryable": exc.retryable}}

    @staticmethod
    def _check_blocks(blocks):
        for b in blocks:
            if b["type"] == "image" and b.get("media") not in ("image/png", "image/jpeg"):
                raise ValueError(f"image block needs media image/png or image/jpeg: {b}")
            if b["type"] not in ("text", "image"):
                raise ValueError(f"unknown block {b['type']}")


# ── local open models ─────────────────────────────────────────────────────────
class _LocalClient(LocalVLMClient):
    """LocalVLMClient plus per-request extra sampling keys (top_p, top_k, ...) for sampled non-thinking requests; the
    frozen client takes only a temperature there. Thread-local, so concurrent requests do not mix."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._local = threading.local()

    def _call(self, method, path, body=None):
        extra = getattr(self._local, "extra", None)
        if body is not None and extra and path == "/v1/chat/completions":
            body = {**body, **extra}
        return super()._call(method, path, body)


class LocalBackend(Backend):
    """One open model on a local server (vLLM, or scripts/hf_vlm_server.py for Molmo2 / LLaVA-OV-1.5)."""

    def __init__(self, model, stage, gpus=None, port=None, free_text=None, log_dir=None, workers=None):
        auto = model in FREE_TEXT
        super().__init__(model, stage, auto if free_text is None else free_text, log_dir,
                         workers or (16 if stage == "s1" else 8))
        self.gpus, self.port = _gpus(gpus), port
        self.server, self.client, self._engine = None, None, None
        if stage == "s1":
            if model not in L1.REGISTRY:
                raise ValueError(f"{model}: not a Stage 1 registry tag (scripts/open_models_stage1.REGISTRY)")
            self.cfg = copy.deepcopy(L1.REGISTRY[model])
            self.served = self.cfg["model"]
            self.thinking_cfg = self.cfg.get("thinking")
            if self.thinking_cfg and int(self.thinking_cfg["allowance"]) != C.S1_REASONING_CAP:
                raise ValueError(f"{model}: reasoning allowance {self.thinking_cfg['allowance']} != S1_REASONING_CAP")
            if self.cfg.get("reasoning_allowance"):
                raise ValueError(f"{model}: always-reasoning configuration with a fixed {self.cfg['reasoning_allowance']}-"
                                 "token allowance; not part of the final protocol")
            self.always_thinks = bool(self.thinking_cfg)      # Stage 1 configurations are one mode each
            self.can_disable = not self.thinking_cfg
        else:
            base = model
            if base not in O.REGISTRY:
                raise ValueError(f"{model}: not a Stage 2 registry tag (scripts/open_models_stage2.REGISTRY: "
                                 f"{sorted(O.REGISTRY)})")
            n = max(1, len(self.gpus))
            cfg = O.config_for(base, n, think_all=base in O.THINK_ALL_CONTEXT)
            if cfg.get("thinking"):
                cfg["thinking"] = {**cfg["thinking"], "allowance": C.S2_REASONING_CAP}
            self.cfg, self.served = cfg, cfg["model"]
            self.thinking_cfg = cfg.get("thinking")
            self.can_disable = cfg.get("can_disable", True)
            self.always_thinks = not self.can_disable
        self.engine_kind = self.cfg["engine"]
        self.provider = "local-vllm" if self.engine_kind == "vllm" else "local-hf"
        if workers is None and self.cfg.get("workers"):
            self.workers = int(self.cfg["workers"])        # the registry's concurrency (transformers servers: 2)

    # serving record
    def engine(self):
        if self._engine is None:
            if self.stage == "s1":
                live = L1.engine_config(self.model)
                rec = NEW / "results/human_benchmark" / f"{self.model}_all_aspects_v3" / "open_model_engine.json"
                if rec.exists():
                    saved = json.loads(rec.read_text())
                    changed = [k for k in S1_ENGINE_KEYS if live.get(k) != saved.get(k)]
                    if changed:
                        raise SystemExit(f"{self.model}: the registry no longer reproduces the recorded Stage 1 serving "
                                         f"({changed})")
                live["server_override"] = (
                    {"--limit-mm-per-prompt": TWO_IMAGES, "reason": "two photographs in S1-A2 / S1-P2; capacity only "
                     "(as scripts/l1_v5_open.py)"} if self.engine_kind == "vllm" else None)
                live["recorded_stage1_engine"] = str(rec) if rec.exists() else None
            else:
                live = O.engine_config(self.model, self.cfg)
                live["reasoning_allowance_final"] = C.S2_REASONING_CAP if self.thinking_cfg else None
            self._engine = live
        return self._engine

    def _command(self):
        cfg = self.cfg
        env_root = L1.venv(self.model) if self.stage == "s1" else O.venv(cfg)
        env = dict(os.environ, PATH=f"{env_root / 'bin'}:{os.environ.get('PATH', '')}", HF_HOME=L1.HF_HOME,
                   HF_HUB_OFFLINE="1", CUDA_VISIBLE_DEVICES=",".join(self.gpus), NCCL_P2P_DISABLE="1",
                   VLLM_WORKER_MULTIPROC_METHOD="spawn", TRANSFORMERS_VERBOSITY="error")
        cuda = env_root / "lib/python3.12/site-packages/nvidia/cu13"
        if cuda.exists():
            env.update(CUDA_HOME=str(cuda), PATH=f"{cuda / 'bin'}:{env['PATH']}", VLLM_USE_FLASHINFER_SAMPLER="0")
        if self.engine_kind == "vllm":
            args = list(cfg["args"])
            if self.stage == "s1":
                args = [TWO_IMAGES if a == ONE_IMAGE else a for a in args]
            # FINAL_GPU_MEM: the pool's memory share beside other users (KV capacity only; answers unchanged)
            mem = os.environ.get("FINAL_GPU_MEM", str(cfg["mem"]))
            cmd = [str(env_root / "bin/vllm"), "serve", cfg.get("model_path", cfg["model"]), "--served-model-name",
                   cfg["model"], *args, "--gpu-memory-utilization", mem, "--host", "127.0.0.1", "--port", str(self.port)]
        else:
            cmd = [str(env_root / "bin/python"), str(NEW / "scripts/hf_vlm_server.py"), "--model", cfg["model"],
                   "--port", str(self.port), "--device", "cuda:0", "--dtype", "bfloat16"]
        return cmd, env

    @property
    def server_log(self):
        d = self.log_dir or (C.RESULTS / "logs")
        return d / f"{self.model}_{self.stage}_server.log"

    def start(self):
        if self.client is not None:
            return self
        self.gpus = check_gpus(self.gpus)
        if not self.port:
            raise ValueError("local models need --port")
        need = len(self.gpus) if self.stage != "s1" else self.cfg["gpus"]
        if len(self.gpus) != need:
            raise ValueError(f"{self.model} needs {need} GPU(s), got {self.gpus}")
        engine = self.engine()
        share = float(os.environ.get("FINAL_GPU_MEM", self.cfg.get("mem", 0.9)))
        free = gpu_free_mb()
        short = [g for g in self.gpus if free.get(g, 0) < (share * GPU_TOTAL_MB if self.engine_kind == "vllm" else 26000)]
        if short:
            raise SystemExit(f"GPU(s) {short} do not have the free memory this server needs (free {free}); "
                             "other users may be on them: wait, or use the pool")
        cmd, env = self._command()
        self.server_log.parent.mkdir(parents=True, exist_ok=True)
        print(f"{time.strftime('%F %T')} {self.model} ({self.stage}): GPUs {','.join(self.gpus)} port {self.port}\n  "
              + " ".join(cmd), flush=True)
        with open(self.server_log, "a") as log:
            self.server = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.time() + self.cfg.get("startup_timeout", 1800)
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=5) as r:
                    if r.status == 200:
                        break
            except Exception:
                pass
            if self.server.poll() is not None or time.time() > deadline:
                self.stop()
                raise SystemExit(f"{self.model}: server failed to start; see {self.server_log}")
            time.sleep(5)
        request_extra = engine.get("request_extra") if self.stage == "s1" else self.cfg["nothink"]
        self.client = _LocalClient(f"http://127.0.0.1:{self.port}", self.served,
                                   timeout=self.cfg.get("timeout", 1800 if self.thinking_cfg else 600) if self.stage == "s1"
                                   else 3600, request_extra=request_extra,
                                   reasoning_allowance=engine.get("reasoning_allowance", 0) if self.stage == "s1" else 0,
                                   thinking=self.thinking_cfg)
        if self.client.server_version() != engine["server_version"]:
            self.stop()
            raise SystemExit(f"{self.model}: server version {self.client.server_version()} differs from the engine "
                             f"record {engine['server_version']}")
        if self.served not in self.client.served_models():
            self.stop()
            raise SystemExit(f"{self.served} is not served on port {self.port}")
        print(f"{time.strftime('%F %T')} {self.model}: server ready (pid {self.server.pid})", flush=True)
        return self

    def stop(self):
        """Stop the server we started, by its process group (its own PID; start_new_session)."""
        server, self.server, self.client = self.server, None, None
        if server is None:
            return
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(server.pid, sig)
                server.wait(timeout=120)
                break
            except ProcessLookupError:
                break
            except Exception:
                continue
        print(f"{time.strftime('%F %T')} {self.model}: server stopped (pid {server.pid})", flush=True)

    def _sampling(self, thinking, sampling):
        """(temperature sent, extra sampling keys, description) of a request."""
        if sampling not in ("greedy", "default"):
            raise ValueError("sampling must be 'greedy' or 'default'")
        if thinking:
            return None, {}, f"model card {json.dumps(self.thinking_cfg.get('sampling', {}), sort_keys=True)}"
        if sampling == "greedy":
            return 0.0, {}, "greedy (temperature 0, seed 0)"
        if self.served not in NONTHINK_SAMPLING:
            raise ValueError(f"{self.model}: no recorded non-thinking card sampling (NONTHINK_SAMPLING)")
        s, _ = NONTHINK_SAMPLING[self.served]
        extra = {k: v for k, v in s.items() if k != "temperature"}
        if self.engine_kind == "hf" and set(extra) - HF_SAMPLING_KEYS:
            raise ValueError(f"{self.model}: hf_vlm_server takes only {sorted(HF_SAMPLING_KEYS)}")
        return float(s["temperature"]), extra, f"model card (non-thinking) {json.dumps(s, sort_keys=True)}"

    def complete(self, *, system, blocks, schema=None, answer_tokens, thinking, sampling="greedy",
                 cache_prefix_blocks=None, request_id=None):
        if self.client is None:
            raise RuntimeError("call start() first")
        self._check_blocks(blocks)
        if thinking and not self.thinking_cfg:
            raise ValueError(f"{self.model} ({self.stage}) has no thinking mode" +
                             (" (Stage 1: use the _think configuration)" if self.stage == "s1" else ""))
        if not thinking and self.always_thinks:
            raise ValueError(f"{self.model} ({self.stage}) always thinks" +
                             (" (Stage 1: use the configuration without _think)" if self.stage == "s1" else ""))
        temperature, extra, _ = self._sampling(thinking, sampling)
        content = anthropic_content(blocks, self.images)
        grammar = {} if (schema is None or self.free_text) else {
            "output_config": {"format": {"type": "json_schema", "schema": schema}}}
        kw = dict(model=self.served, system=system, messages=[{"role": "user", "content": content}], **grammar)
        try:
            if thinking:
                # the frozen thinking path: the client replaces the placeholder budget by the configured allowance
                raw = ThinkingEverywhere(self.client).create(max_tokens=int(answer_tokens), **kw).model_dump(mode="json")
            else:
                self.client._local.extra = extra
                try:
                    raw = self.client.create(max_tokens=int(answer_tokens), temperature=temperature,
                                             thinking={"type": "disabled"}, **kw).model_dump(mode="json")
                finally:
                    self.client._local.extra = None
        except ProviderError as exc:
            hung = self.server_log.exists() and HUNG_SERVER in _tail(self.server_log)
            raise BackendError(("server hung (vLLM multimodal cache fault; stop the job and resume) " if hung else "")
                               + str(exc), status_code=exc.status_code,
                               category="server_hung" if hung else None, retryable=False if hung else None) from None
        text, reasoning = _texts(raw)
        usage = raw.get("usage") or {}
        return {"text": text, "reasoning": reasoning, "stop_reason": raw.get("stop_reason"),
                "model_version": raw.get("model"), "raw": raw, "cost_usd": None,
                "usage": {"input_tokens": usage.get("input_tokens"), "cached_input_tokens": None,
                          "output_tokens": usage.get("total_completion_tokens", usage.get("output_tokens")),
                          "reasoning_tokens": None}}

    def settings_static(self):
        greedy = (self._sampling(True, "greedy")[2] if self.always_thinks else "greedy (temperature 0, seed 0)")
        if self.always_thinks:
            default = greedy
        elif self.served in NONTHINK_SAMPLING:
            default = (f"model card (non-thinking) {json.dumps(NONTHINK_SAMPLING[self.served][0], sort_keys=True)}; "
                       f"source: {NONTHINK_SAMPLING[self.served][1]}")
        else:
            default = "not recorded (sampling='default' refused)"
        think_s = self._sampling(True, "default")[2] if self.thinking_cfg else None
        return {
            "provider": self.provider, "model": self.model, "served_model": self.served, "stage": self.stage,
            "reasoning_cap": (int(self.thinking_cfg["allowance"]) if self.thinking_cfg else 0),
            "effort": None,
            "answer_format": "free_text (no grammar; the strict parser reads the text)" if self.free_text
                             else "json_schema (server-side grammar, xgrammar)",
            "thinking": ("always (this configuration thinks on every request)" if self.always_thinks else
                         "per request (thinking=True uses the model's thinking mode)" if self.thinking_cfg else
                         "off (no thinking mode in this configuration)"),
            "thinking_mode": self.thinking_cfg,
            "temperature": {"greedy": None if self.always_thinks else 0.0,
                            "default": (self.thinking_cfg or {}).get("sampling", {}).get("temperature")
                            if self.always_thinks else (NONTHINK_SAMPLING.get(self.served, ({},))[0].get("temperature"))},
            "sampling": {"greedy": greedy, "default": default, "thinking_requests": think_s},
            "max_tokens_rule": "answer_tokens (+ the reasoning allowance on thinking requests)",
            "image_resolution": self.cfg.get("image"),
            "cache": "server prefix caching (automatic); cache_prefix_blocks ignored",
            "batch": "synchronous, workers at a time",
            "gpus": self.gpus, "port": self.port,
        }

    def settings(self):
        s = self.settings_static()
        s["engine"] = self.engine()
        return s


def _tail(path, n=200_000):
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - n))
        return fh.read().decode(errors="replace")


# ── closed models ─────────────────────────────────────────────────────────────
class ClosedBackend(Backend):
    """Common to the API providers: thinking mode, max_tokens rule, effort, cost."""

    def __init__(self, model, stage, effort=None, log_dir=None, workers=None):
        super().__init__(model, stage, False, log_dir, workers or 4)
        if model not in L2R.MODELS:
            raise ValueError(f"{model}: not in blockmind/level2/runner.MODELS")
        self.caps = L2R.MODELS[model]
        self.mode = self.caps["thinking"]                     # adaptive | budget
        self.can_disable = self.caps["can_disable"]
        self.accepts_temperature = self.caps["sampling"]
        self.effort = effort or (CLOSED_EFFORT.get(model, CLOSED_EFFORT_DEFAULT) if self.mode == "adaptive" else None)
        allowed = self.caps.get("efforts", ("low", "medium", "high", "xhigh", "max"))
        if self.effort is not None and self.effort not in allowed:
            raise ValueError(f"{model}: effort {self.effort!r} not in {allowed}")
        i, o, w, r = self.caps["rates"]
        self.rates = {"input": i, "output": o, "cache_write": w, "cache_read": r}

    def thinks(self, thinking):
        return bool(thinking) or not self.can_disable

    def max_tokens(self, answer_tokens, thinking):
        return int(answer_tokens) + (self.cap if self.thinks(thinking) else 0)

    def temperature(self, thinking, sampling):
        if sampling not in ("greedy", "default"):
            raise ValueError("sampling must be 'greedy' or 'default'")
        if self.thinks(thinking) or not self.accepts_temperature:
            return None                                         # provider fixed
        return 0.0 if sampling == "greedy" else 1.0

    def reservation(self, est_input_tokens, answer_tokens, thinking, batch=False):
        """Worst-case USD of one request (every prompt token at the cache-write rate, the full max_tokens)."""
        cost = (est_input_tokens * max(self.rates["input"], self.rates["cache_write"]) +
                self.max_tokens(answer_tokens, thinking) * self.rates["output"]) / 1e6
        return cost * (BATCH_DISCOUNT if batch else 1.0)

    def settings_static(self):
        always = not self.can_disable
        provider_fixed = "provider fixed (no temperature sent; the provider rejects or ignores it with reasoning)"
        return {
            "provider": self.provider, "model": self.model, "stage": self.stage, "reasoning_cap": self.cap,
            "effort": self.effort,
            "answer_format": "json_schema (provider structured outputs)",
            "thinking": (f"always on ({self.mode}; the provider cannot switch it off), effort {self.effort}" if always
                         else f"per request ({self.mode})"),
            "temperature": {"greedy": None if always or not self.accepts_temperature else 0.0,
                            "default": None if always or not self.accepts_temperature else 1.0},
            "sampling": {"greedy": provider_fixed if always or not self.accepts_temperature else "temperature 0",
                         "default": provider_fixed if always or not self.accepts_temperature else "temperature 1"},
            "max_tokens_rule": f"answer_tokens + {self.cap} (reasoning cap) when the model thinks, else answer_tokens",
            "rates_usd_per_million": self.rates, "batch_discount": BATCH_DISCOUNT,
            "model_max_output": self.caps.get("max_output"),
        }

    def _result(self, raw, cost):
        text, reasoning = _texts(raw)
        u = raw.get("usage") or {}
        cached = u.get("cache_read_input_tokens") or 0
        total_in = (u.get("input_tokens") or 0) + cached + (u.get("cache_creation_input_tokens") or 0)
        return {"text": text, "reasoning": reasoning, "stop_reason": raw.get("stop_reason"),
                "model_version": raw.get("model"), "raw": raw, "cost_usd": cost,
                "usage": {"input_tokens": total_in, "cached_input_tokens": cached,
                          "output_tokens": u.get("output_tokens"), "reasoning_tokens": u.get("reasoning_tokens")}}

    def cost(self, usage, batch=False):
        r = self.rates
        creation = usage.get("cache_creation") or {}
        one_hour = creation.get("ephemeral_1h_input_tokens") or 0
        five_min = creation.get("ephemeral_5m_input_tokens")
        if five_min is None:
            five_min = (usage.get("cache_creation_input_tokens") or 0) - one_hour
        total = ((usage.get("input_tokens") or 0) * r["input"] + five_min * r["cache_write"] + one_hour * 2.0 * r["input"]
                 + (usage.get("cache_read_input_tokens") or 0) * r["cache_read"]
                 + (usage.get("output_tokens") or 0) * r["output"]) / 1e6
        return total * (BATCH_DISCOUNT if batch else 1.0)

    # batch bookkeeping (resumable): <log_dir>/batches.json
    def _state_path(self):
        if not self.log_dir:
            raise ValueError("run_batch needs log_dir (the batch-id file lives there)")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        return self.log_dir / "batches.json"

    def _load_state(self):
        p = self._state_path()
        return json.loads(p.read_text()) if p.exists() else {"batches": {}, "failed": {}}

    def _save_state(self, state):
        p = self._state_path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1) + "\n")
        os.replace(tmp, p)

    def run_batch(self, requests):
        if not hasattr(self, "_batch_submit"):
            yield from super().run_batch(requests)
            return
        requests = {r["request_id"]: r for r in requests}
        state = self._load_state()
        owner = {}
        for bid, b in state["batches"].items():
            for rid in b["request_ids"]:
                if rid in requests and bid not in state["failed"].get(rid, []):
                    owner[rid] = bid                         # the latest batch that holds it and did not fail it
        new = [rid for rid in requests if rid not in owner]
        chunk, size = [], 0
        for rid in new + [None]:
            if rid is not None:
                params = self._batch_params(requests[rid])
                n = len(json.dumps(params))
            if chunk and (rid is None or len(chunk) >= BATCH_MAX_ITEMS or size + n > BATCH_MAX_BYTES):
                bid = self._batch_submit([(c, p) for c, p in chunk])
                state["batches"][bid] = {"provider": self.provider, "model": self.model, "submitted_at":
                                         time.strftime("%FT%T%z"), "request_ids": [c for c, _ in chunk]}
                self._save_state(state)
                print(f"{time.strftime('%F %T')} {self.model}: batch {bid} submitted ({len(chunk)} requests)", flush=True)
                for c, _ in chunk:
                    owner[c] = bid
                chunk, size = [], 0
            if rid is not None:
                chunk.append((rid, params))
                size += n
        pending = sorted(set(owner.values()))
        while pending:
            for bid in list(pending):
                status, counts = self._batch_status(bid)
                if status == "processing":
                    continue
                pending.remove(bid)
                seen = set()
                for rid, raw, err in self._batch_results(bid):
                    if rid not in requests or owner.get(rid) != bid:
                        continue
                    seen.add(rid)
                    if raw is not None:
                        yield rid, self._result(raw, self.cost(raw.get("usage") or {}, batch=True))
                    else:
                        state["failed"].setdefault(rid, []).append(bid)
                        self._save_state(state)
                        yield rid, {"error": {"message": json.dumps(err)[:500], "status_code": (err or {}).get("status_code"),
                                              "category": "batch_" + str(((err or {}).get("error") or {}).get("type", "error")),
                                              "retryable": True}}
                for rid in [r for r, b in owner.items() if b == bid and r not in seen]:
                    state["failed"].setdefault(rid, []).append(bid)
                    self._save_state(state)
                    yield rid, {"error": {"message": f"batch {bid} ended ({status}) without a result", "status_code": None,
                                          "category": "batch_missing", "retryable": True}}
            if pending:
                print(f"{time.strftime('%F %T')} {self.model}: waiting for batches {pending}", flush=True)
                time.sleep(BATCH_POLL_SECONDS)


class AnthropicBackend(ClosedBackend):
    provider = "anthropic"

    def __init__(self, model, stage, effort=None, log_dir=None, workers=None, client=None):
        super().__init__(model, stage, effort, log_dir, workers)
        if self.caps.get("provider", "anthropic") != "anthropic":
            raise ValueError(f"{model} is not an Anthropic model")
        self._client = client

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=config.anthropic_api_key(), max_retries=0, timeout=1800.0)
        return self._client

    def kwargs(self, *, system, blocks, schema, answer_tokens, thinking, sampling, cache_prefix_blocks):
        self._check_blocks(blocks)
        ttl = "1h"
        cache = {"cache_control": {"type": "ephemeral", "ttl": ttl}} if cache_prefix_blocks else {}
        kw = {"model": self.model, "max_tokens": self.max_tokens(answer_tokens, thinking),
              "system": [{"type": "text", "text": system, **cache}],
              "messages": [{"role": "user", "content": anthropic_content(blocks, self.images, cache_prefix_blocks, ttl)}]}
        oc = {}
        if self.thinks(thinking):
            if self.mode == "adaptive":
                kw["thinking"] = {"type": "adaptive", "display": "summarized"}
                oc["effort"] = self.effort
            else:
                kw["thinking"] = {"type": "enabled", "budget_tokens": self.cap}
        else:
            kw["thinking"] = {"type": "disabled"}
        t = self.temperature(thinking, sampling)
        if t is not None:
            kw["temperature"] = t
        if schema is not None:
            oc["format"] = {"type": "json_schema", "schema": schema}
        if oc:
            kw["output_config"] = oc
        return kw

    def complete(self, *, system, blocks, schema=None, answer_tokens, thinking, sampling="greedy",
                 cache_prefix_blocks=None, request_id=None):
        kw = self.kwargs(system=system, blocks=blocks, schema=schema, answer_tokens=answer_tokens, thinking=thinking,
                         sampling=sampling, cache_prefix_blocks=cache_prefix_blocks)
        import anthropic
        import httpx
        try:
            if kw["max_tokens"] > STREAM_ABOVE:
                with self.client.messages.stream(**kw) as stream:
                    raw = stream.get_final_message().model_dump(mode="json")
            else:
                raw = self.client.messages.create(**kw).model_dump(mode="json")
        except anthropic.APIStatusError as exc:
            raise BackendError(f"HTTP {exc.status_code}: {str(exc)[:400]}", status_code=exc.status_code) from None
        except (anthropic.APIConnectionError, anthropic.APITimeoutError, httpx.HTTPError) as exc:
            raise BackendError(f"transport: {type(exc).__name__}") from None   # includes a stream cut mid-response
        return self._result(raw, self.cost(raw.get("usage") or {}))

    def _batch_params(self, req):
        return self.kwargs(system=req["system"], blocks=req["blocks"], schema=req.get("schema"),
                           answer_tokens=req["answer_tokens"], thinking=req["thinking"],
                           sampling=req.get("sampling", "greedy"), cache_prefix_blocks=req.get("cache_prefix_blocks"))

    def _batch_submit(self, items):
        import anthropic
        try:
            return self.client.messages.batches.create(requests=[{"custom_id": c, "params": p} for c, p in items]).id
        except anthropic.APIStatusError as exc:
            raise BackendError(f"HTTP {exc.status_code}: {str(exc)[:400]}", status_code=exc.status_code) from None
        except (anthropic.APIConnectionError, anthropic.APITimeoutError) as exc:
            raise BackendError(f"transport: {type(exc).__name__}") from None

    def _batch_status(self, bid):
        b = self.client.messages.batches.retrieve(bid)
        return ("ended" if b.processing_status == "ended" else "processing"), b.request_counts.model_dump()

    def _batch_results(self, bid):
        for entry in self.client.messages.batches.results(bid):
            res = entry.result
            if res.type == "succeeded":
                yield entry.custom_id, res.message.model_dump(mode="json"), None
            else:
                err = getattr(res, "error", None)
                err = err.model_dump() if hasattr(err, "model_dump") else err
                yield entry.custom_id, None, {"status_code": None, "error": {"type": res.type, "detail": err}}

    def settings_static(self):
        s = super().settings_static()
        s.update(image_resolution="sent as rendered (1280x1024 PNG / JPEG, base64); Anthropic resizes larger images "
                                  "server-side; the input tokens per request are in usage",
                 cache="cache_control (ttl 1h) on the system text and the last block of the shared prefix "
                       "(cache_prefix_blocks); none when cache_prefix_blocks is None",
                 batch="Anthropic Message Batches (50%), batch ids in <log_dir>/batches.json",
                 thinking_request=("{'type': 'adaptive', 'display': 'summarized'} + output_config.effort"
                                   if self.mode == "adaptive" else f"{{'type': 'enabled', 'budget_tokens': {self.cap}}}"),
                 streaming=f"requests with max_tokens > {STREAM_ABOVE} stream")
        return s


class ProviderBackend(ClosedBackend):
    """OpenAI and Gemini through blockmind/provider_clients (already Anthropic-shaped; effort mapping there)."""

    def __init__(self, model, stage, effort=None, log_dir=None, workers=None, client=None):
        super().__init__(model, stage, effort, log_dir, workers)
        self.provider = self.caps.get("provider")
        if self.provider not in ("openai", "gemini"):
            raise ValueError(f"{model}: provider {self.provider!r} has no client here")
        if self.can_disable:
            raise ValueError(f"{model}: expected a reasoning model that cannot switch reasoning off")
        self._client = client
        self._batch_submit = self._client_batch_submit

    @property
    def client(self):
        if self._client is None:
            from blockmind.provider_clients import make_client
            self._client = make_client(self.provider, self.model, self.caps["max_output"])
        return self._client

    def kwargs(self, *, system, blocks, schema, answer_tokens, thinking, sampling, cache_prefix_blocks):
        self._check_blocks(blocks)
        self.temperature(thinking, sampling)          # validates; always provider fixed here
        oc = {"effort": self.effort}
        if schema is not None:
            oc["format"] = {"type": "json_schema", "schema": schema}
        mt = self.max_tokens(answer_tokens, thinking)
        if mt > self.caps["max_output"]:
            raise ValueError(f"{self.model}: max_tokens {mt} above the model's maximum output {self.caps['max_output']}")
        return {"model": self.model, "max_tokens": mt, "system": system, "output_config": oc,
                "messages": [{"role": "user", "content": anthropic_content(blocks, self.images)}]}

    def complete(self, *, system, blocks, schema=None, answer_tokens, thinking, sampling="greedy",
                 cache_prefix_blocks=None, request_id=None):
        from blockmind.provider_clients import ProviderHTTPError
        kw = self.kwargs(system=system, blocks=blocks, schema=schema, answer_tokens=answer_tokens, thinking=thinking,
                         sampling=sampling, cache_prefix_blocks=cache_prefix_blocks)
        try:
            raw = self.client.create(**kw).model_dump(mode="json")
        except ProviderHTTPError as exc:
            raise BackendError(str(exc)[:500], status_code=exc.status_code) from None
        return self._result(raw, self.cost(raw.get("usage") or {}))

    def _batch_params(self, req):
        return self.kwargs(system=req["system"], blocks=req["blocks"], schema=req.get("schema"),
                           answer_tokens=req["answer_tokens"], thinking=req["thinking"],
                           sampling=req.get("sampling", "greedy"), cache_prefix_blocks=req.get("cache_prefix_blocks"))

    def _client_batch_submit(self, items):
        from blockmind.provider_clients import ProviderHTTPError
        try:
            return self.client.batch_submit(items)
        except ProviderHTTPError as exc:
            raise BackendError(str(exc)[:500], status_code=exc.status_code) from None

    def _batch_status(self, bid):
        state, counts = self.client.batch_status(bid)
        return ("processing" if state == "processing" else state), counts

    def _batch_results(self, bid):
        yield from self.client.batch_results(bid)

    def settings_static(self):
        s = super().settings_static()
        s.update(image_resolution=("data URL, 'detail' not set (OpenAI default: auto)" if self.provider == "openai"
                                   else "inlineData, media resolution not set (Gemini default)"),
                 cache="automatic provider prefix caching (cache_prefix_blocks ignored)",
                 batch=("OpenAI" if self.provider == "openai" else "Gemini")
                 + " Batch API (50%), batch ids in <log_dir>/batches.json",
                 thinking_request=("reasoning_effort" if self.provider == "openai" else "thinkingConfig.thinkingLevel")
                 + f" = {self.effort}")
        return s


# ── factory ───────────────────────────────────────────────────────────────────
def is_closed(model):
    return model in L2R.MODELS and model not in L1.REGISTRY and model not in O.REGISTRY


def make_backend(model, *, stage="s1", gpus=None, port=None, free_text=None, log_dir=None, effort=None, workers=None):
    if is_closed(model):
        if free_text:
            raise ValueError("free_text applies to local models only (closed models use structured outputs)")
        provider = L2R.MODELS[model].get("provider", "anthropic")
        cls = AnthropicBackend if provider == "anthropic" else ProviderBackend
        return cls(model, stage, effort=effort, log_dir=log_dir, workers=workers)
    if effort:
        raise ValueError("effort applies to closed reasoning models only")
    return LocalBackend(model, stage, gpus=gpus, port=port, free_text=free_text, log_dir=log_dir, workers=workers)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("settings", help="print a backend's settings record (no server is started)")
    s.add_argument("--model", required=True)
    s.add_argument("--stage", default="s1", choices=STAGES)
    s.add_argument("--engine", action="store_true", help="local: include the engine record (queries the env)")
    a = ap.parse_args()
    be = make_backend(a.model, stage=a.stage)
    print(json.dumps(be.settings() if (a.engine or isinstance(be, ClosedBackend)) else be.settings_static(), indent=1))


if __name__ == "__main__":
    main()
