#!/usr/bin/env python3
"""Serving registry of the open models for Stage 2 and the question sets.

Every model answers with reasoning on in every request (config_for(tag, think_all=True)). The whole output, reasoning
included, is capped at 64,000 tokens, and each server's context window is raised to hold the largest prompt plus that
cap (THINK_ALL_CONTEXT); InternVL3.5-14B and Ovis2.5-9B have 40,960-token windows, so their reasoning allowance is what
fits. Several GPUs serve one model tensor-parallel. REGISTRY holds the checkpoint, environment, template switches,
image policy (InternVL: 4 tiles + a thumbnail per frame) and sampling; engine_config is recorded in run.json and
checked on resume; start_server / stop_server are used by scripts/final_s2.py and scripts/final_questions.py.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
from blockmind.openai_compat_client import LocalVLMClient  # noqa: E402
from blockmind.level2 import runner, spec, dataset as dataset_mod  # noqa: E402
import open_models_stage1 as L1  # noqa: E402  (envs, HF cache, version helpers)

TWELVE = ["--limit-mm-per-prompt", '{"image":12,"video":0}']
BASE = ["--generation-config", "vllm", "--seed", "0"]
NO_THINK = {"chat_template_kwargs": {"enable_thinking": False}}
THINK = {"chat_template_kwargs": {"enable_thinking": True}}
ALLOWANCE = 16384
R1_SYSTEM = (
    "You are an AI assistant that rigorously follows this response protocol:\n\n"
    "1. First, conduct a detailed analysis of the question. Consider different angles, potential solutions, "
    "and reason through the problem step-by-step. Enclose this entire thinking process within <think> and "
    "</think> tags.\n\n"
    "2. After the thinking section, provide a clear, concise, and direct answer to the user's question. "
    "Separate the answer from the think section with a newline.\n\n"
    "Ensure that the thinking process is thorough but remains focused on the query. The final answer should "
    "be standalone and not reference the thinking section.")

REGISTRY = {
    "qwen36_27b_fp8": dict(
        model="Qwen/Qwen3.6-27B-FP8", env="vlm2", engine="vllm", mem=0.92, nothink=NO_THINK,
        args=[*BASE, "--max-model-len", "49152", *TWELVE, "--reasoning-parser", "qwen3",
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        thinking=dict(request_extra=THINK, sampling={"temperature": 1.0, "top_p": 0.95, "top_k": 20},
                      allowance=ALLOWANCE, parser="server"),
        image="native 1280x1024 per frame -> 1280 tokens"),
    # Stage 1's best open model on material and thermal: same family, processor, parser and
    # sampling as Qwen3.6-27B; MoE with 3B active, fits one 48 GB GPU
    "qwen36_35b_a3b_fp8": dict(
        model="Qwen/Qwen3.6-35B-A3B-FP8", env="vlm2", engine="vllm", mem=0.92, nothink=NO_THINK,
        args=[*BASE, "--max-model-len", "49152", *TWELVE, "--reasoning-parser", "qwen3",
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        thinking=dict(request_extra=THINK, sampling={"temperature": 1.0, "top_p": 0.95, "top_k": 20},
                      allowance=ALLOWANCE, parser="server"),
        image="native 1280x1024 per frame -> 1280 tokens"),
    "internvl35_14b": dict(
        model="OpenGVLab/InternVL3_5-14B", env="vlm", engine="vllm", mem=0.92, nothink={},
        args=[*BASE, "--dtype", "bfloat16", "--trust-remote-code", "--max-model-len", "40960", *TWELVE,
              "--mm-processor-kwargs", '{"max_dynamic_patch":4}'],
        thinking=dict(system_prefix=R1_SYSTEM, sampling={"temperature": 0.6, "top_p": 0.95, "top_k": 50},
                      allowance=ALLOWANCE, parser="client", open="<think>", close="</think>"),
        image="4 tiles of 448 + thumbnail per frame -> 1280 tokens (12 frames + reasoning must fit 40,960)"),
    "glm46v_flash": dict(
        model="zai-org/GLM-4.6V-Flash", env="vlm2", engine="vllm", mem=0.92, nothink=NO_THINK,
        args=[*BASE, "--dtype", "bfloat16", "--max-model-len", "49152", *TWELVE, "--reasoning-parser", "glm45"],
        thinking=dict(request_extra=THINK, sampling={"temperature": 0.8, "top_p": 0.6, "top_k": 2},
                      allowance=ALLOWANCE, parser="server"),
        image="processor default -> about 1702 tokens per frame"),
    "minicpmv47_35b_a3b_fp8": dict(
        model="openbmb/MiniCPM-V-4.7-35B-A3B-FP8", env="vlm2", engine="vllm", mem=0.92, nothink=NO_THINK,
        model_path="models/overlays/MiniCPM-V-4.7-35B-A3B-FP8",
        args=[*BASE, "--max-model-len", "32768", *TWELVE, "--reasoning-parser", "minicpmv",
              "--mm-processor-kwargs", '{"max_slice_nums":36}'],
        thinking=dict(request_extra=THINK, sampling={"temperature": 1.0, "top_p": 0.95, "top_k": 20},
                      allowance=ALLOWANCE, parser="server"),
        image="max_slice_nums 36 -> about 461 tokens per frame"),
    "kimivl_a3b_instruct": dict(
        model="moonshotai/Kimi-VL-A3B-Instruct", env="vlm", engine="vllm", mem=0.92, nothink={},
        args=[*BASE, "--dtype", "bfloat16", "--trust-remote-code", "--max-model-len", "32768", *TWELVE],
        thinking=None, image="processor default -> about 1044 tokens per frame",
        notes="no thinking mode in this checkpoint (thinking = Kimi-VL-A3B-Thinking-2506, run separately)"),
    "kimivl_a3b_thinking2506": dict(
        model="moonshotai/Kimi-VL-A3B-Thinking-2506", env="vlm", engine="vllm", mem=0.92, nothink={},
        args=[*BASE, "--dtype", "bfloat16", "--trust-remote-code", "--max-model-len", "49152", *TWELVE],
        thinking=dict(sampling={"temperature": 0.6}, allowance=ALLOWANCE, parser="client",
                      open="◁think▷", close="◁/think▷"),
        can_disable=False, image="processor default (Thinking-2506 limit) per frame",
        notes="always thinks: thinking phase only; vLLM has no parser for its tags, so the client splits them"),
    "ovis25_9b": dict(
        model="AIDC-AI/Ovis2.5-9B", env="vlm", engine="vllm", mem=0.92, nothink=NO_THINK,
        args=[*BASE, "--dtype", "bfloat16", "--trust-remote-code", "--max-model-len", "40960", *TWELVE,
              "--reasoning-parser", "qwen3"],
        thinking=dict(request_extra=THINK, sampling={"temperature": 0.6, "top_p": 0.95, "top_k": 20,
                                                     "repetition_penalty": 1.05},
                      allowance=ALLOWANCE, parser="server"),
        image="native 1280x1024 -> about 1282 tokens per frame"),
    "molmo2_8b": dict(
        model="allenai/Molmo2-8B", env="vlm", engine="hf", nothink={}, thinking=None, workers=2,
        image="processor default (max_crops 8) per frame", notes="no thinking mode; no system role (prepended)"),
    "llavaov15_8b": dict(
        model="lmms-lab/LLaVA-OneVision-1.5-8B-Instruct", env="vlm", engine="hf", nothink={}, thinking=None,
        workers=2, image="processor default -> about 1702 tokens per frame",
        notes="no thinking mode; served with attn_implementation=flash_attention_2 (sdpa OOMs on 12 frames)"),
}
ENGINE_KEYS = ("model", "engine", "checkpoint_revision", "server_version", "server_args", "nothink", "thinking",
               "overlay", "think_all")

# --think-all: (max-model-len, reasoning allowance). The allowance plus the largest answer budget (700) stays
# within the 64,000-token cap. Largest prompts: 12 frames; the client two-step
# (InternVL, Kimi) resends prompt + reasoning and then needs room for the answer.
CAP = 64000
THINK_ALL_CONTEXT = {
    "qwen36_27b_fp8": (86016, 63300),           # prompt <= 17.0k; window 262,144
    "qwen36_35b_a3b_fp8": (86016, 63300),       # same prompts and processor as the 27B; window 262,144
    "glm46v_flash": (90112, 63300),             # prompt <= 22.1k; window 131,072
    "minicpmv47_35b_a3b_fp8": (73728, 63300),   # prompt <= 7.2k; window 262,144
    "kimivl_a3b_thinking2506": (90112, 63300),  # prompt <= 21.9k; window 131,072
    "internvl35_14b": (40960, 22000),           # window 40,960: 17.0k + 22.7k + 0.7k
    "ovis25_9b": (40960, 22000),                # window 40,960
}


def venv(cfg):
    return L1.VENV2 if cfg["env"] == "vlm2" else L1.VENV


def config_for(tag, n_gpus=1, think_all=False):
    """The registry recipe, with tensor parallelism over several GPUs and the --think-all context and cap."""
    cfg = copy.deepcopy(REGISTRY[tag])
    if think_all:
        if tag not in THINK_ALL_CONTEXT:
            raise SystemExit(f"{tag}: no thinking mode; --think-all has nothing to run")
        length, allowance = THINK_ALL_CONTEXT[tag]
        args = cfg["args"]
        args[args.index("--max-model-len") + 1] = str(length)
        cfg.update(think_all=True, thinking={**cfg["thinking"], "allowance": allowance})
    if n_gpus > 1:
        if cfg["engine"] != "vllm":
            raise SystemExit(f"{tag}: only vLLM-served models run on several GPUs")
        # no peer-to-peer between these GPUs (PCIe switches): vLLM's custom all-reduce hangs after graph
        # capture, so tensor parallelism uses NCCL only
        cfg["args"] = [*cfg["args"], "--tensor-parallel-size", str(n_gpus), "--disable-custom-all-reduce"]
    return cfg


PHASES_ONLY = set()      # --phases: run a subset of the model's phases (ablations); empty = all


def phases_for(cfg):
    if cfg.get("think_all"):
        phases = tuple(p for p in spec.PHASES if p != "variance")
    elif not cfg.get("can_disable", True):
        phases = ("thinking",)
    else:
        phases = tuple(p for p in spec.PHASES if p != "thinking" or cfg["thinking"])
    return tuple(p for p in phases if not PHASES_ONLY or p in PHASES_ONLY)


def engine_config(tag, cfg=None):
    cfg = cfg or REGISTRY[tag]
    snaps = list((Path(L1.HF_HOME) / "hub" / f"models--{cfg['model'].replace('/', '--')}" / "snapshots").iterdir())
    if len(snaps) != 1:
        raise SystemExit(f"{tag}: expected one cached snapshot, found {len(snaps)}")
    if cfg["engine"] == "vllm":
        version = L1.vlm_python("import vllm; print(vllm.__version__)", venv(cfg))
        args = ["vllm serve", "--served-model-name", cfg["model"], *cfg["args"]]
    else:
        import hashlib
        server = REPO / "scripts" / "hf_vlm_server.py"
        version = "hf-transformers-" + L1.vlm_python("import transformers; print(transformers.__version__)")
        args = ["scripts/hf_vlm_server.py", "sha256:" + hashlib.sha256(server.read_bytes()).hexdigest(),
                "--dtype", "bfloat16"]
    record = {"model": cfg["model"], "tag": tag, "engine": cfg["engine"], "checkpoint_revision": snaps[0].name,
              "server_version": version, "server_args": args, "nothink": cfg["nothink"], "thinking": cfg["thinking"],
              "phases": list(phases_for(cfg)), "image_policy": cfg["image"], "notes": cfg.get("notes", ""),
              "overlay": json.loads((Path(cfg["model_path"]) / "OVERLAY.json").read_text())
              if cfg.get("model_path") else None}
    if cfg.get("think_all"):
        allowance = cfg["thinking"]["allowance"]
        record.update(think_all=True, output_cap=min(CAP, allowance + 700),
                      output_cap_note="64,000 tokens" if allowance + 700 >= CAP else
                      f"context-limited: {allowance} reasoning tokens + the answer budget (window "
                      f"{cfg['args'][cfg['args'].index('--max-model-len') + 1]})")
    return record


def register(tag, cfg=None):
    """Make the frozen runner accept this model (local inference: token rates are ~0)."""
    cfg = cfg or REGISTRY[tag]
    runner.MODELS[cfg["model"]] = {"rates": (1e-6, 1e-6, 1e-6, 1e-6),
                                   "thinking": "budget" if cfg["thinking"] else "none",
                                   "can_disable": cfg.get("can_disable", True), "sampling": True}


def start_server(tag, gpus, port, log_path, cfg=None):
    cfg = cfg or REGISTRY[tag]
    env = dict(os.environ, PATH=f"{venv(cfg) / 'bin'}:{os.environ.get('PATH', '')}", HF_HOME=L1.HF_HOME,
               HF_HUB_OFFLINE="1", CUDA_VISIBLE_DEVICES=",".join(gpus), NCCL_P2P_DISABLE="1",
               VLLM_WORKER_MULTIPROC_METHOD="spawn", TRANSFORMERS_VERBOSITY="error")
    cuda = venv(cfg) / "lib/python3.12/site-packages/nvidia/cu13"
    if cuda.exists():
        env.update(CUDA_HOME=str(cuda), PATH=f"{cuda / 'bin'}:{env['PATH']}", VLLM_USE_FLASHINFER_SAMPLER="0")
    if cfg["engine"] == "vllm":
        cmd = [str(venv(cfg) / "bin/vllm"), "serve", cfg.get("model_path", cfg["model"]),
               "--served-model-name", cfg["model"], *cfg["args"], "--gpu-memory-utilization", str(cfg["mem"]),
               "--host", "127.0.0.1", "--port", str(port)]
    else:
        cmd = [str(venv(cfg) / "bin/python"), str(REPO / "scripts/hf_vlm_server.py"), "--model", cfg["model"],
               "--port", str(port), "--device", "cuda:0", "--dtype", "bfloat16"]
    with open(log_path, "a") as log:
        server = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.time() + 1800
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if r.status == 200:
                    return server
        except Exception:
            pass
        if server.poll() is not None or time.time() > deadline:
            stop_server(server)
            raise SystemExit(f"{tag}: server failed to start; see {log_path}")
        time.sleep(5)


def stop_server(server):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(server.pid, sig)
            server.wait(timeout=120)
            return
        except ProcessLookupError:
            return
        except Exception:
            continue


def check_run(out, cfg):
    """Pipeline checks on a finished run: completion, validity, thinking capture, sample diversity."""
    ledger = [json.loads(l) for l in (out / "requests.jsonl").open()]
    done = {r["request_id"]: r for r in ledger if r["status"] == "completed"}
    failed = [r for r in ledger if r["status"] == "failed"]
    preds = [json.loads(l) for l in (out / "predictions.jsonl").open()]
    by = defaultdict(Counter)
    for p in preds:
        by[(p["phase"], p["family"])]["valid" if p["valid"] else p["status"] if p["status"] != "completed"
                                      else "invalid"] += 1
    problems = []
    lines = [f"requests completed {len(done)}, failed attempts {len(failed)} "
             f"{dict(Counter((r.get('error_type'), r.get('http_status')) for r in failed))}"]
    for (phase, fam), c in sorted(by.items()):
        lines.append(f"  {phase:9s} {fam:13s} {dict(c)}")
        if c.get("failed") or c.get("pending"):
            problems.append(f"{phase}/{fam} {dict(c)}")
    # invalid answers are model answers (scored wrong, as for Claude) unless the answer is empty
    invalid = [r for r in done.values() if r.get("parsed") and not r["parsed"]["valid"]]
    empty = [r for r in invalid if not r["response_text"].strip() and r.get("stop_reason") != "max_tokens"]
    reasons = Counter(e.split(":")[-1] for r in invalid for e in r["parsed"]["errors"])
    lines.append(f"  invalid model answers {len(invalid)} {dict(reasons)}; empty without hitting the cap {len(empty)}")
    if empty:
        problems.append(f"{len(empty)} empty answers that did not hit the cap")
    repaired = sum(bool(r.get("usage", {}).get("answer_after_unclosed_reasoning")) for r in done.values())
    if repaired:
        lines.append(f"  answers requested after unclosed reasoning: {repaired}")
    thinking = [r for r in done.values() if r["key"].startswith("thinking|")]
    if thinking:
        with_t = sum(bool(r.get("thinking_text")) or r.get("stop_reason") == "max_tokens" for r in thinking)
        capped = sum(r.get("stop_reason") == "max_tokens" for r in thinking)
        outs = sorted(r["usage"].get("output_tokens", 0) for r in thinking)
        lines.append(f"  thinking: {len(thinking)} requests, reasoning captured in {with_t}, "
                     f"stopped at cap {capped}, output tokens median {outs[len(outs) // 2]} max {outs[-1]}")
        if with_t < len(thinking):
            problems.append(f"reasoning missing in {len(thinking) - with_t} thinking requests")
    groups = defaultdict(list)
    for p in preds:
        if p["phase"] in ("thinking", "variance") and p["valid"]:
            groups[(p["phase"], p["item_id"])].append(json.dumps(p["answer"], sort_keys=True))
    for phase in ("thinking", "variance"):
        g = [v for (ph, _), v in groups.items() if ph == phase and len(v) > 1]
        if g:
            same = sum(len(set(v)) == 1 for v in g)
            lines.append(f"  {phase}: {same}/{len(g)} items with identical answers across samples")
    vision = [r for r in done.values() if r["key"].startswith("vision|")]
    if vision:
        toks = sorted(r["usage"].get("input_tokens", 0) for r in vision)
        lines.append(f"  vision prompt tokens (12 frames): min {toks[0]} median {toks[len(toks) // 2]} max {toks[-1]}")
    return lines, problems







