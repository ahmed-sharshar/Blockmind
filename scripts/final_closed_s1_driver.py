"""Stage 1 closed-model runs through the provider batch API, sent in chunks under a budget on ACTUAL spend.

final_s1.py's --max-cost reserves the worst case of every request (full reasoning cap at output rates), which for a
batch of thousands of requests is far above what the requests really cost. This driver keeps final_s1.py unchanged and
calls it chunk by chunk (--limit grows by CHUNK points; the ledger resumes), setting each call's --max-cost to the
ledger's spend so far plus the chunk's worst case, and stops before a chunk when the model's actual spend across every
Stage 1 output dir has reached --budget.

  $PY -u scripts/final_closed_s1_driver.py --model gpt-6.2-sol --group main --budget 35
  $PY -u scripts/final_closed_s1_driver.py --model claude-sonnet-5-5 --group main --budget 20 [--image-scale 0.75]
  $PY -u scripts/final_closed_s1_driver.py --model gemini-4-neon --group main --budget 120
Claude models run through scripts/final_closed_launch.py with its cost settings (BM_CLAUDE_CACHE_PLAN=1; photos at
--image-scale, default 1 = full size as for GPT-6.2 on Stage 1); the settings are recorded per model in
results/closed_s1_logs/settings_<model>.json, and a run with other settings is refused.
Groups mirror the open-model jobs in scripts/open_model_jobs.json (same variants, splits, out-roots).
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

NEW = Path(__file__).resolve().parents[1]
RES = NEW / "results"
PY = sys.executable

GROUPS = {  # name: (extra args, out-root, points in the selection, max requests per point)
    "main": (["--split", "test", "--variants", "main"], "stage1", 1790, 4),
    "stability": (["--split", "test", "--subset", "robustness", "--variants", "stability:1,stability:2,stability:3"],
                  "stage1_robustness/stability", 198, 12),
    "paraphrase": (["--split", "test", "--subset", "robustness", "--variants",
                    "paraphrase:1,paraphrase:2,paraphrase:3,paraphrase:4,paraphrase:5"],
                   "stage1_robustness/paraphrase", 198, 20),
    "other": (["--split", "test", "--subset", "robustness", "--variants",
               "format:free,format:choice,marker:alt,rotation:1,rotation:2"], "stage1_robustness/other", 198, 10),
    "arms": (["--split", "test", "--variants", "object:named,material:1,material:2,material:3"],
             "stage1_robustness/exploratory", None, None),
}
WORST_BATCH_USD = {"gpt-6.2-astra": 0.36, "gpt-6.2-sol": 0.09,   # per request: input + 16,640 output tokens, batch rate
                   "claude-sonnet-5-5": 0.09, "claude-opus-5-5": 0.18, "claude-fable-5-2": 0.35,
                   "gemini-4-neon": 0.13, "gemini-4-hydrogen": 0.07, "gpt-6.3-astra": 0.36}
EFFORT = {"claude-sonnet-5-5": "xhigh", "claude-fable-5-2": "xhigh",   # Stage 1 rule on 20 dev points, 2026-12-16
          # Gemini 4: the same rule on the same 20 dev points: every level reasons
          # on 40/40, so low; mean output 291 (Neon) / 232 (Hydrogen) tokens at low, 1,432 / 814 at high
          "gemini-4-neon": "low", "gemini-4-hydrogen": "low",
          "gpt-6.3-astra": "high"}   # as GPT-6.2 on Stage 1


def model_spend(model):
    total = 0.0
    for f in glob.glob(str(RES / "stage1*" / "**" / model / "**" / "requests.jsonl"), recursive=True):
        for line in open(f):
            r = json.loads(line)
            if r.get("status") == "completed" and r.get("cost_usd"):
                total += r["cost_usd"]
    return total


def ledger_spend(out_root, model):
    total = 0.0
    for f in glob.glob(str(RES / out_root / model / "**" / "requests.jsonl"), recursive=True):
        for line in open(f):
            r = json.loads(line)
            if r.get("status") == "completed" and r.get("cost_usd"):
                total += r["cost_usd"]
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=sorted(WORST_BATCH_USD))
    ap.add_argument("--group", required=True, choices=sorted(GROUPS))
    ap.add_argument("--budget", type=float, required=True, help="stop when the model's actual Stage 1 spend reaches this")
    ap.add_argument("--effort", help="default: high for GPT-6.2 (as run), EFFORT for Claude (the Stage 1 rule) and Gemini")
    ap.add_argument("--image-scale", default="1", help="Claude only: photo scale (BM_CLAUDE_IMAGE_SCALE)")
    ap.add_argument("--chunk", type=int, default=300, help="points per chunk")
    a = ap.parse_args()
    a.effort = a.effort or EFFORT.get(a.model) or ("high" if a.model.startswith("gpt-") else None)
    if a.effort is None:
        raise SystemExit(f"{a.model}: no Stage 1 effort yet; run the effort rule on dev and pass --effort")
    claude = a.model.startswith("claude-")
    env, launch = None, []
    if claude:
        settings = {"image_scale": a.image_scale, "effort": a.effort, "cache_plan": "1"}
        marker = RES / "closed_s1_logs" / f"settings_{a.model}.json"
        marker.parent.mkdir(exist_ok=True)
        if marker.exists() and json.loads(marker.read_text()) != settings:
            raise SystemExit(f"{marker} records {marker.read_text().strip()}; this run asks {settings}")
        marker.write_text(json.dumps(settings) + "\n")
        env = {**os.environ, "BM_CLAUDE_IMAGE_SCALE": a.image_scale, "BM_CLAUDE_CACHE_PLAN": "1",
               "BM_CLAUDE_EFFORT": a.effort}
        launch = ["scripts/final_closed_launch.py"]
    elif a.image_scale != "1":
        raise SystemExit("--image-scale is for the Claude models")
    extra, out_root, n_points, per_point = GROUPS[a.group]
    worst = WORST_BATCH_USD[a.model]
    limits = [None] if n_points is None else list(range(a.chunk, n_points, a.chunk)) + [None]
    for lim in limits:
        spent = model_spend(a.model)
        if spent >= a.budget:
            print(f"{time.strftime('%F %T')} STOP: {a.model} actual Stage 1 spend ${spent:.2f} >= budget ${a.budget}",
                  flush=True)
            sys.exit(2)
        reqs = (lim or n_points or 500) * (per_point or 1)
        cap = ledger_spend(out_root, a.model) + reqs * worst * 1.05
        cmd = [PY, "-u", *(launch or ["scripts/final_s1.py"]), *(["final_s1.py"] if launch else []), "run",
               "--model", a.model, *extra, "--effort", a.effort, "--batch",
               "--max-cost", f"{cap:.2f}", "--out-root", str(RES / out_root)]
        if lim is not None:
            cmd += ["--limit", str(lim)]
        print(f"{time.strftime('%F %T')} {a.group} limit={lim} cap=${cap:.2f} (model spend so far ${spent:.2f})",
              flush=True)
        rc = subprocess.call(cmd, cwd=NEW, env=env)
        if rc != 0:
            print(f"{time.strftime('%F %T')} final_s1.py exited {rc}; stopping", flush=True)
            sys.exit(rc)
    print(f"{time.strftime('%F %T')} {a.group} done; {a.model} Stage 1 spend ${model_spend(a.model):.2f}", flush=True)


if __name__ == "__main__":
    main()
