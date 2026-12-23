#!/usr/bin/env python3
"""Serving registry of the open models: the Stage 1 configurations.

REGISTRY holds, per configuration tag (`_think` = reasoning on), the Hugging Face checkpoint, the server environment
(vLLM 0.11 or 0.32, or scripts/hf_vlm_server.py for Molmo2-8B and LLaVA-OneVision-1.5-8B), the server arguments, the
template switches (reasoning on / off), the image policy (the model's own processor on the full 1280x1024 photograph),
the sampling (the model card's when reasoning, greedy otherwise) and the reasoning allowance. engine_config(tag) is the
record written to every run's run.json and checked when a run is resumed. scripts/final_s1.py starts and stops the
servers (docs/RUNNING_MODELS.md).

Environment: BM_VLM_ENV and BM_VLM2_ENV are the prefixes of the vLLM 0.11 and vLLM 0.32 server environments; HF_HOME
is the Hugging Face cache (servers run offline).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

REPO = Path(__file__).resolve().parents[1]
PY = Path(sys.executable)   # runner + scoring
# model-server environments (docs/RUNNING_MODELS.md): BM_VLM_ENV = vLLM 0.11 + transformers 4.57,
# BM_VLM2_ENV = vLLM 0.32 + transformers 5 (each the prefix of a Python environment: <env>/bin/python)
VENV = Path(os.environ.get("BM_VLM_ENV", sys.prefix))
VENV2 = Path(os.environ.get("BM_VLM2_ENV", sys.prefix))


def venv(tag):
    return VENV2 if REGISTRY[tag].get("env") == "vlm2" else VENV
HF_HOME = os.environ.get("HF_HOME", str(Path.home() / ".cache/huggingface"))

ONE_IMAGE = ["--limit-mm-per-prompt", '{"image":1,"video":0}']
COMMON_VLLM = ["--dtype", "bfloat16", "--generation-config", "vllm", "--seed", "0"]
NO_THINK = {"chat_template_kwargs": {"enable_thinking": False}}

# tag -> serving recipe. Order = launch order (Tier A, then Tier B).
REGISTRY = {
    "qwen3vl8b_instruct": dict(
        model="Qwen/Qwen3-VL-8B-Instruct", tier="A", engine="vllm", gpus=1, mem=0.85,
        args=[*COMMON_VLLM, "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        image="native 1280x1024 -> 80x64 patches of 16, merged 2x2 -> 1280 tokens"),
    "internvl35_8b": dict(
        model="OpenGVLab/InternVL3_5-8B", tier="A", engine="vllm", gpus=1, mem=0.85,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"max_dynamic_patch":12}'],
        image="card single-image default: dynamic 4x3 tiles of 448 + thumbnail -> 13 x 256 = 3328 tokens"),
    "glm41v_9b_thinking": dict(
        model="zai-org/GLM-4.1V-9B-Thinking", tier="A", engine="vllm", gpus=1, mem=0.85,
        args=[*COMMON_VLLM, "--max-model-len", "16384", *ONE_IMAGE, "--reasoning-parser", "glm45"],
        reasoning_allowance=8192, timeout=1800, workers=32,   # long reasoning: more concurrency
        image="processor default: 1280x1024 -> 1288x1036 (factor 28) -> 1702 tokens",
        notes="ALWAYS THINKS: no non-thinking mode exists. Reasoning up to 8192 tokens before the "
              "256-token JSON answer, greedy. Not like-for-like with thinking-off runs; report separately."),
    "kimivl_a3b_instruct": dict(
        model="moonshotai/Kimi-VL-A3B-Instruct", tier="A", engine="vllm", gpus=1, mem=0.85,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE],
        image="processor default in_token_limit 4096 patches -> 1044 tokens (its trained cap)"),
    "molmo2_8b": dict(
        model="allenai/Molmo2-8B", tier="A", engine="hf", gpus=1, workers=2,
        image="processor default (max_crops 8) -> 955 tokens",
        notes="transformers (vLLM 0.11 has no Molmo2); template has no system role, so the system "
              "text is placed at the top of the user text."),
    "llavaov15_8b": dict(
        model="lmms-lab/LLaVA-OneVision-1.5-8B-Instruct", tier="A", engine="hf", gpus=1, workers=2,
        image="processor default (max_pixels 3.24M): 1280x1024 -> 1288x1036 -> 1702 tokens",
        notes="transformers (vLLM 0.11 has no LLaVA-OV-1.5)."),
    "ovis25_9b": dict(
        model="AIDC-AI/Ovis2.5-9B", tier="A", engine="vllm", gpus=1, mem=0.85, request_extra=NO_THINK,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE],
        image="native 1280x1024 -> 40x32 merged patches -> about 1282 tokens",
        notes="enable_thinking=false passed explicitly (the template otherwise leaves thinking on)."),
    "minicpmv45": dict(
        model="openbmb/MiniCPM-V-4_5", tier="A", engine="vllm", gpus=1, mem=0.85, request_extra=NO_THINK,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE],
        image="card default slicing (max_slice_nums 9, 448 slices) -> about 448 tokens",
        notes="enable_thinking=false passed explicitly."),
    "qwen3vl32b_instruct_fp8": dict(
        model="Qwen/Qwen3-VL-32B-Instruct-FP8", tier="B", engine="vllm", gpus=1, mem=0.92,
        args=[*COMMON_VLLM[2:], "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        image="native 1280x1024 -> 1280 tokens", notes="official FP8 checkpoint (weights stay FP8)."),
    "internvl35_38b": dict(
        model="OpenGVLab/InternVL3_5-38B", tier="B", engine="vllm", gpus=2, mem=0.92,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"max_dynamic_patch":12}',
              "--tensor-parallel-size", "2", "--disable-custom-all-reduce"],
        image="card single-image default: 13 x 256 = 3328 tokens"),
    "glm45v_fp8": dict(
        model="zai-org/GLM-4.5V-FP8", tier="B", engine="vllm", gpus=3, mem=0.92, request_extra=NO_THINK,
        args=[*COMMON_VLLM[2:], "--max-model-len", "8192", *ONE_IMAGE, "--pipeline-parallel-size", "3"],
        image="processor default: 1702 tokens",
        notes="official FP8 checkpoint; enable_thinking=false (template adds /nothink and an empty think block)."),
    # Best checkpoint per family that fits one 48 GB GPU (tier "C"). Newer architectures run in vlm2.
    "qwen36_27b_fp8": dict(
        model="Qwen/Qwen3.6-27B-FP8", tier="C", engine="vllm", env="vlm2", gpus=1, mem=0.92, request_extra=NO_THINK,
        args=[*COMMON_VLLM[2:], "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        image="native 1280x1024 -> 1280 tokens", notes="official FP8; hybrid thinking, default on -> enable_thinking=false."),
    "qwen36_35b_a3b_fp8": dict(
        model="Qwen/Qwen3.6-35B-A3B-FP8", tier="C", engine="vllm", env="vlm2", gpus=1, mem=0.92, request_extra=NO_THINK,
        args=[*COMMON_VLLM[2:], "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"size":{"longest_edge":1310720,"shortest_edge":65536}}'],
        image="native 1280x1024 -> 1280 tokens", notes="official FP8 MoE (3B active); enable_thinking=false."),
    "internvl35_14b": dict(
        model="OpenGVLab/InternVL3_5-14B", tier="C", engine="vllm", gpus=1, mem=0.92,
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", "8192", *ONE_IMAGE,
              "--mm-processor-kwargs", '{"max_dynamic_patch":12}'],
        image="card single-image default: 13 x 256 = 3328 tokens", notes="largest InternVL3.5 that fits unquantized."),
    "glm46v_flash": dict(
        model="zai-org/GLM-4.6V-Flash", tier="C", engine="vllm", env="vlm2", gpus=1, mem=0.92, request_extra=NO_THINK,
        args=[*COMMON_VLLM, "--max-model-len", "8192", *ONE_IMAGE],
        image="processor default (factor 28)", notes="replaces GLM-4.1V; enable_thinking=false makes it like-for-like."),
    "minicpmv47_35b_a3b_fp8": dict(
        model="openbmb/MiniCPM-V-4.7-35B-A3B-FP8", tier="C", engine="vllm", env="vlm2", gpus=1, mem=0.92,
        request_extra=NO_THINK, args=[*COMMON_VLLM[2:], "--max-model-len", "8192", *ONE_IMAGE,   # native in transformers 5
                                      "--mm-processor-kwargs", '{"max_slice_nums":36}'],
        model_path="models/overlays/MiniCPM-V-4.7-35B-A3B-FP8",
        image="card single-image recommendation: max_slice_nums 36 (default 16x downsample)",
        notes="official FP8 MoE; enable_thinking=false. Served from an overlay: FP8 weights + the BF16 repo's "
              "tokenizer/processor configs (the FP8 repo points to a code file that does not exist); see OVERLAY.json."),
}
# Thinking-on variants (<tag>_think): the thinking-off entry's serving recipe and image policy
# unchanged, plus the stage 2 thinking setup (scripts/open_models_stage2.py): the model's thinking
# switch, the checkpoint's own sampling defaults, a 16,384-token reasoning allowance on top of the
# 256-token answer, and a reasoning parser. Context grows from 8,192 to 24,576 to fit the allowance.
# Every request of such a run thinks (scripts/run_all_aspects_open.py --thinking via the engine config).
THINK_ALLOWANCE = 16384
THINK_CONTEXT = "24576"
THINK_ON = {"chat_template_kwargs": {"enable_thinking": True}}
R1_SYSTEM = (
    "You are an AI assistant that rigorously follows this response protocol:\n\n"
    "1. First, conduct a detailed analysis of the question. Consider different angles, potential solutions, "
    "and reason through the problem step-by-step. Enclose this entire thinking process within <think> and "
    "</think> tags.\n\n"
    "2. After the thinking section, provide a clear, concise, and direct answer to the user's question. "
    "Separate the answer from the think section with a newline.\n\n"
    "Ensure that the thinking process is thorough but remains focused on the query. The final answer should "
    "be standalone and not reference the thinking section.")


def _think_variant(tag, parser_args, thinking, note):
    cfg = dict(REGISTRY[tag])
    args = list(cfg["args"])
    args[args.index("--max-model-len") + 1] = THINK_CONTEXT
    cfg.update(args=args + parser_args, request_extra={}, thinking=thinking, timeout=1800,
               notes=f"THINKING ON ({note}); thinking-off counterpart: {tag}")
    return cfg


_SERVER = lambda sampling: dict(request_extra=THINK_ON, sampling=sampling, allowance=THINK_ALLOWANCE, parser="server")
REGISTRY.update({
    "qwen36_27b_fp8_think": _think_variant("qwen36_27b_fp8", ["--reasoning-parser", "qwen3"],
        _SERVER({"temperature": 1.0, "top_p": 0.95, "top_k": 20}), "enable_thinking, qwen3 parser"),
    "internvl35_14b_think": _think_variant("internvl35_14b", [],
        dict(system_prefix=R1_SYSTEM, sampling={"temperature": 0.6, "top_p": 0.95, "top_k": 50},
             allowance=THINK_ALLOWANCE, parser="client", open="<think>", close="</think>"),
        "the model card's R1 thinking system prompt; the client splits reasoning, then answers under the schema"),
    "glm46v_flash_think": _think_variant("glm46v_flash", ["--reasoning-parser", "glm45"],
        _SERVER({"temperature": 0.8, "top_p": 0.6, "top_k": 2}), "enable_thinking, glm45 parser"),
    "minicpmv47_35b_a3b_fp8_think": _think_variant("minicpmv47_35b_a3b_fp8", ["--reasoning-parser", "minicpmv"],
        _SERVER({"temperature": 1.0, "top_p": 0.95, "top_k": 20}), "enable_thinking, minicpmv parser"),
    "ovis25_9b_think": _think_variant("ovis25_9b", ["--reasoning-parser", "qwen3"],
        _SERVER({"temperature": 0.6, "top_p": 0.95, "top_k": 20, "repetition_penalty": 1.05}),
        "enable_thinking, qwen3 parser"),
    "kimivl_a3b_thinking2506": dict(
        model="moonshotai/Kimi-VL-A3B-Thinking-2506", tier="C", engine="vllm", gpus=1, mem=0.92, request_extra={},
        args=[*COMMON_VLLM, "--trust-remote-code", "--max-model-len", THINK_CONTEXT, *ONE_IMAGE],
        thinking=dict(sampling={"temperature": 0.6}, allowance=THINK_ALLOWANCE, parser="client",
                      open="◁think▷", close="◁/think▷"), timeout=1800,
        image="processor default (Thinking-2506 limit)",
        notes="THINKING ON: Kimi-VL's thinking checkpoint (always thinks); thinking-off counterpart: kimivl_a3b_instruct"),
    # the second Qwen3.6 size (MoE, 3B active) with thinking, same recipe as the 27B
    "qwen36_35b_a3b_fp8_think": _think_variant("qwen36_35b_a3b_fp8", ["--reasoning-parser", "qwen3"],
        _SERVER({"temperature": 1.0, "top_p": 0.95, "top_k": 20}), "enable_thinking, qwen3 parser"),
})
# Qwen3.6-27B thinking with a 32,768-token reasoning allowance, run only on the points whose
# 16,384-token answers ran out of budget (sensitivity check; the main run is unchanged)
_r32k = _think_variant("qwen36_27b_fp8", ["--reasoning-parser", "qwen3"],
                       dict(_SERVER({"temperature": 1.0, "top_p": 0.95, "top_k": 20}), allowance=32768),
                       "enable_thinking, qwen3 parser, 32,768-token reasoning allowance")
_r32k["args"][_r32k["args"].index("--max-model-len") + 1] = "40960"
REGISTRY["qwen36_27b_fp8_think_r32k"] = _r32k
# the same check for Qwen3.6-35B-A3B thinking (40 of 5,852 requests ran out at 16,384)
_r32k = _think_variant("qwen36_35b_a3b_fp8", ["--reasoning-parser", "qwen3"],
                       dict(_SERVER({"temperature": 1.0, "top_p": 0.95, "top_k": 20}), allowance=32768),
                       "enable_thinking, qwen3 parser, 32,768-token reasoning allowance")
_r32k["args"][_r32k["args"].index("--max-model-len") + 1] = "40960"
REGISTRY["qwen36_35b_a3b_fp8_think_r32k"] = _r32k
# Not run here: the thinking checkpoints (Qwen3-VL-8B/32B-Thinking, Kimi-VL-A3B-Thinking-2506) and the
# thinking modes, because the Sonnet Level 1 run had thinking off.




def vlm_python(code, root=VENV):
    env = dict(os.environ, HF_HOME=HF_HOME, HF_HUB_OFFLINE="1", CUDA_VISIBLE_DEVICES="")
    return subprocess.run([str(root / "bin/python"), "-c", code], env=env, capture_output=True,
                          text=True, check=True).stdout.strip().splitlines()[-1]


def engine_config(tag):
    cfg = REGISTRY[tag]
    if cfg.get("local"):          # a local checkpoint: its revision is the sha256 of the files' crc32 list
        revision = "local-crc32-sha256:" + hashlib.sha256(
            (Path(cfg["model_path"]) / "crc32.txt").read_bytes()).hexdigest()
    else:
        snaps = list((Path(HF_HOME) / "hub" / f"models--{cfg['model'].replace('/', '--')}" / "snapshots").iterdir())
        if len(snaps) != 1:
            raise SystemExit(f"{tag}: expected one cached snapshot, found {len(snaps)}")
        revision = snaps[0].name
    if cfg["engine"] == "vllm":
        version = vlm_python("import vllm; print(vllm.__version__)", venv(tag))
        args = ["vllm serve", "--served-model-name", cfg["model"], *cfg["args"]]
    else:
        version = "hf-transformers-" + vlm_python("import transformers; print(transformers.__version__)")
        server = REPO / "scripts" / "hf_vlm_server.py"
        args = ["scripts/hf_vlm_server.py", "sha256:" + hashlib.sha256(server.read_bytes()).hexdigest(),
                "--dtype", "bfloat16"]
    return {"model": cfg["model"], "tag": tag, "tier": cfg["tier"], "engine": cfg["engine"],
            "checkpoint_revision": revision, "server_version": version, "server_args": args,
            "request_extra": cfg.get("request_extra", {}), "reasoning_allowance": cfg.get("reasoning_allowance", 0),
            "thinking": cfg.get("thinking"),
            "image_policy": cfg["image"], "notes": cfg.get("notes", ""),
            "overlay": (json.loads((Path(cfg["model_path"]) / "OVERLAY.json").read_text())
                        if cfg.get("model_path") and not cfg.get("local") else None),
            **({"local_checkpoint": cfg["model_path"]} if cfg.get("local") else {}),
            "decoding": "greedy (temperature 0 per request), seed 0, JSON-schema constrained (xgrammar), "
                        "256-token answer budget"}

















