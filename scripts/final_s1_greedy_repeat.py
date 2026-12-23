#!/usr/bin/env python3
"""Greedy repeat of Stage 1 (exploratory, after the freeze).

Re-sends the main variant (single-answer policy: temperature 0 for every thinking-off configuration) for conditions A
and P on the robustness subset, into its own output root, for every thinking-off configuration. Comparing it with the
main run's answers on the same points gives the greedy run-to-run change rate: whether the greedy runs reproduce
(Molmo2 and LLaVA-OV on the transformers server too) and how much of the option-rotation drop sampling-free
noise can explain. The stability reruns cannot answer either: they sample on purpose (card sampling; Molmo2 and
LLaVA-OV have no card recommendation and sample at temperature 1).

Runs one configuration at a time on GPU 2, holding the shared GPU 2 lock exactly as final_pool.py does (taken before a
job, released after it); the pool keeps its pool/block_gpu2, so the two never share the GPU.

  $PY -u scripts/final_s1_greedy_repeat.py run [--models a,b]
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
NEW = SCRIPTS.parent
sys.path[:0] = [str(NEW), str(SCRIPTS)]
import final_pool as P  # noqa: E402

PY = sys.executable
OUT = NEW / "results/stage1_greedy_repeat"
MODELS = ["molmo2_8b", "llavaov15_8b", "qwen36_27b_fp8", "qwen36_35b_a3b_fp8", "minicpmv47_35b_a3b_fp8",
          "glm46v_flash", "internvl35_14b", "ovis25_9b", "kimivl_a3b_instruct"]
PORT = 8790


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--models", default=",".join(MODELS))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for model in a.models.split(","):
        job = f"greedy_repeat_{model}"
        while not P.lock_gpu2(job):
            print(f"{time.strftime('%F %T')} GPU 2 lock held by someone else; waiting", flush=True)
            time.sleep(120)
        try:
            argv = [PY, "-u", str(SCRIPTS / "final_s1.py"), "run", "--model", model, "--gpus", "2", "--port", str(PORT),
                    "--split", "test", "--subset", "robustness", "--variants", "main", "--conditions", "A,P",
                    "--out-root", str(OUT)]
            print(f"{time.strftime('%F %T')} start {model}", flush=True)
            rc = subprocess.call(argv, cwd=NEW)
            print(f"{time.strftime('%F %T')} {'ok' if rc == 0 else f'FAILED ({rc})'} {model}", flush=True)
        finally:
            P.unlock_gpu2(job)


if __name__ == "__main__":
    main()
