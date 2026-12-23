"""Stage 2 and question sets for the closed models (GPT-6.2, Claude, Gemini 4): effort
check, then the open models' job list through the provider batch API under a budget on ACTUAL spend.  Nothing is sent
without a budget.

  $PY scripts/final_closed_s2_driver.py plan --model gpt-6.2-sol --effort high          # print every command, send nothing
  $PY -u scripts/final_closed_s2_driver.py effort-check --model gpt-6.2-sol            # dev only (~55 requests per effort)
  $PY -u scripts/final_closed_s2_driver.py run --model gpt-6.2-sol --effort E --groups main --budget B [--parallel 3]

effort-check: the effort rule of the protocol (lowest effort at which the model reasons on most requests), on the vision
phase of one dev walk at low / medium / high (results/effort_checks/<effort>);
prints the share of requests with reasoning and the cost per request.  The dev split is never reported.

run: the same jobs, variants, splits and output folders as the open models (pool_full/jobs.json, MiniCPM-V-4.7 rows
with the model swapped), through scripts/final_closed_launch.py (registers the GPT-6.2 models; GPT62_EFFORT /
BM_CLAUDE_EFFORT set the question-set effort; Claude runs get the launcher's cost settings: photos
BM_CLAUDE_IMAGE_SCALE, default 0.75 as for GPT-6.2, and BM_CLAUDE_CACHE_PLAN=1; Gemini runs BM_GEMINI_IMAGE_SCALE 0.75,
no cache waves (no request was served from Gemini's implicit cache) and a per-model batch size under the provider's
queue cap, see final_closed_launch.py).
final_s2.py's --max-cost is a worst-case reservation per variant directory, so it is set high
(CAP_PER_VARIANT) and the real control is --budget: before each job starts, the model's actual spend over every
Stage 2 / question-set ledger is summed and the driver stops at the budget.  A job already running can add at most its
own cost (largest: one walk part, see the cost estimate in docs/BENCHMARK.md).
Groups: main = s2_p0..p4 (final, final_blind, final_free) + q_p0..p4 (main, text_only);
robustness = s2rob_* + qrob_* (robustness subset).

Lanes: `run --jobs s2rob/stab1,s2rob/stab2,...` runs those jobs in that order (with
--parallel 1, one after another), and when every listed job is s2rob or every one is qrob, --budget counts only that
lane's ledgers (Stage 2 variants other than the main three; questions_test/rob_*), so two lanes can run side by side.
The prompts of the stability reruns, paraphrases, option rotations and facts-in-text share the main prompts' cached
prefix (system text, answer schema, photos; offline check in docs/BENCHMARK.md): run back to
back, within the 1-hour cache, only the first variant writes it.  For Claude the "other" job therefore sends its
rotations and facts_in_text first (variant order changes no request).
"""
import argparse
import glob
import json
import re
import os
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

NEW = Path(__file__).resolve().parents[1]
RES = NEW / "results"
PY = sys.executable
TEMPLATE = "minicpmv47_35b_a3b_fp8"           # the open model whose Stage 2 / question jobs are mirrored
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2",
          "gemini-4-neon", "gemini-4-hydrogen", "gpt-6.3-astra")
CAP_PER_VARIANT = {"gpt-6.2-sol": 1500.0, "gpt-6.2-astra": 6000.0,   # reservation only (worst case), not the budget
                   "claude-sonnet-5-5": 1500.0, "claude-opus-5-5": 3000.0, "claude-fable-5-2": 6000.0,
                   "gemini-4-neon": 3000.0, "gemini-4-hydrogen": 1500.0, "gpt-6.3-astra": 6000.0}
# Gemini batch queue cap (Tier 1, aistudio.google.com/docs/rate-limits 2026-12-17: Neon 5M, Hydrogen 3M queued tokens per
# model): prompt tokens per provider batch, so that three parallel jobs stay under it (BM_GEMINI_BATCH_TOKENS overrides)
GEMINI_BATCH_TOKENS = {"gemini-4-neon": 1_500_000, "gemini-4-hydrogen": 900_000}
DEV_WALKS = "scene_014_ARNzJeq3xxb_O310"     # one dev walk: ~55 vision-phase requests per effort
EFFORT_DIR = RES / "effort_checks"


def claude(model):
    return model.startswith("claude-")


def gemini(model):
    return model.startswith("gemini-")


def env(effort, model):
    """Launcher settings. GPT-6.2: effort, OpenAI cache routing on (request metadata only; GPT62_CACHE_KEY=0 turns it
    off). Claude: effort, photos at BM_CLAUDE_IMAGE_SCALE (default 0.75, as GPT-6.2), BM_CLAUDE_CACHE_PLAN (default 1)."""
    if claude(model):
        return {**os.environ, "BM_CLAUDE_EFFORT": effort,
                "BM_CLAUDE_IMAGE_SCALE": os.environ.get("BM_CLAUDE_IMAGE_SCALE", "0.75"),
                "BM_CLAUDE_CACHE_PLAN": os.environ.get("BM_CLAUDE_CACHE_PLAN", "1")}
    if gemini(model):
        return {**os.environ, "BM_GEMINI_EFFORT": effort,
                "BM_GEMINI_IMAGE_SCALE": os.environ.get("BM_GEMINI_IMAGE_SCALE", "0.75"),
                "BM_GEMINI_CACHE_PLAN": os.environ.get("BM_GEMINI_CACHE_PLAN", "0"),   # no cache hits (12-17)
                "BM_GEMINI_BATCH_TOKENS": os.environ.get("BM_GEMINI_BATCH_TOKENS", str(GEMINI_BATCH_TOKENS[model]))}
    return {**os.environ, "GPT62_EFFORT": effort, "GPT62_CACHE_KEY": os.environ.get("GPT62_CACHE_KEY", "1"),
            "GPT62_CACHE_PLAN": os.environ.get("GPT62_CACHE_PLAN", "0")}


def run_settings(effort, model):
    """What a model's Stage 2 / question outputs were made with (one setting per model: request ids do not carry it)."""
    e = env(effort, model)
    if claude(model):
        return {"image_scale": e["BM_CLAUDE_IMAGE_SCALE"], "effort": effort, "cache_plan": e["BM_CLAUDE_CACHE_PLAN"]}
    if gemini(model):
        return {"image_scale": e["BM_GEMINI_IMAGE_SCALE"], "effort": effort, "cache_plan": e["BM_GEMINI_CACHE_PLAN"]}
    s = {"image_scale": os.environ.get("GPT62_IMAGE_SCALE", "1"), "effort": effort,
         "cache_key": os.environ.get("GPT62_CACHE_KEY", "1")}
    if e["GPT62_CACHE_PLAN"] == "1":                     # the waves (final_closed_launch.py); absent for GPT-6.2
        s["cache_plan"] = "1"
    return s


def rows(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


MAIN_VARIANTS = ("final", "final_blind", "final_free")


def spend(model, scope="all"):
    """Actual spend over the model's Stage 2 / question-set ledgers: all of them, or one robustness lane (s2rob: Stage 2
    variants other than the main three; qrob: questions_test/rob_*)."""
    total = 0.0
    pats = {"all": [RES / "stage2_test" / "**" / model / "**" / "requests.jsonl",
                    RES / "questions_test" / "**" / f"{model}*" / "**" / "requests.jsonl"],
            "s2rob": [RES / "stage2_test" / "*" / model / "*" / "**" / "requests.jsonl"],
            "qrob": [RES / "questions_test" / "rob_*" / f"{model}*" / "**" / "requests.jsonl"]}[scope]
    seen = set()
    for pat in pats:
        for f in glob.glob(str(pat), recursive=True):
            if f in seen:
                continue
            if scope == "s2rob" and Path(f).relative_to(RES / "stage2_test").parts[2] in MAIN_VARIANTS:
                continue
            seen.add(f)
            total += sum(r.get("cost_usd") or 0.0 for r in rows(f))
    return total


def jobs(model, effort, groups):
    """[(job id, group, [argv, ...])]: the open models' job list with the model swapped. Stage 2 walk parts run as
    final + final_blind, then final_closed_reuse.py (answers of byte-identical requests), then final_free."""
    data = json.load(open(NEW / "scripts/open_model_jobs.json"))
    data = data["jobs"] if isinstance(data, dict) else data
    out = []
    for j in data:
        jid = j["job_id"]
        if TEMPLATE not in jid or jid.startswith(("s1", "s1x")) or "_think" in jid:
            continue
        group = "robustness" if jid.startswith(("s2rob_", "qrob_")) else "main"
        if group not in groups:
            continue
        cmd = j["command"].replace("--gpus {gpus} --port {port}", "").replace(f"--model {TEMPLATE}", f"--model {model}")
        if " scripts/final_s2.py " in cmd:
            args = cmd.split("scripts/final_s2.py", 1)[1].split()
            args += ["--effort", effort, "--batch", "--max-cost", str(CAP_PER_VARIANT[model])]
            base = [PY, "-u", "scripts/final_closed_launch.py", "final_s2.py"]
            v = args.index("--variants") + 1
            if args[v] == "final,final_blind,final_free":
                first, last = list(args), list(args)
                first[v], last[v] = "final,final_blind", "final_free"
                ep = args[args.index("--episodes") + 1]
                root = args[args.index("--out-root") + 1]
                steps = [base + first,
                         [PY, "-u", "scripts/final_closed_reuse.py", "--model", model, "--episodes", ep,
                          "--out-root", root, "--effort", effort],
                         base + last]
            else:
                if claude(model) or gemini(model) or os.environ.get("GPT62_CACHE_PLAN") == "1":   # shared prefix first
                    vs = args[v].split(",")
                    share = [x for x in vs if x.startswith("rotation:") or x == "facts_in_text"]
                    args[v] = ",".join(share + [x for x in vs if x not in share])
                steps = [base + args]
        elif " scripts/final_questions.py " in cmd:
            args = cmd.split("scripts/final_questions.py", 1)[1].split()
            steps = [[PY, "-u", "scripts/final_closed_launch.py", "final_questions.py", *args, "--allow-paid"]]
        else:
            raise SystemExit(f"unexpected job {jid}")
        out.append((jid.replace(TEMPLATE, model.replace(".", "")), group, steps))
    return out


def effort_stats(model, e):
    led = glob.glob(str(EFFORT_DIR / e / model / "**" / "requests.jsonl"), recursive=True)
    done = [r for f in led for r in rows(f) if r.get("status") == "completed"]
    u = [r.get("usage") or {} for r in done]
    rt = [x.get("reasoning_tokens") or (x.get("output_tokens_details") or {}).get("thinking_tokens") or 0 for x in u]
    cached = sum(x.get("cache_read_input_tokens") or 0 for x in u)
    total_in = cached + sum((x.get("input_tokens") or 0) + (x.get("cache_creation_input_tokens") or 0) for x in u)
    cost = [r.get("cost_usd") or 0 for r in done]
    return {"n": len(done), "reasoned": sum(x > 0 for x in rt), "median_reasoning": statistics.median(rt) if rt else 0,
            "mean_reasoning": statistics.mean(rt) if rt else 0, "cost_per_request": statistics.mean(cost) if cost else 0,
            "total": sum(cost), "cached_share": cached / max(1, total_in)}


def effort_check(model, efforts, cap, stop_at_first=False):
    """Run the dev walk at each effort in order; with stop_at_first, stop at the first effort at which the model reasons
    on most requests (the protocol's rule). Returns {effort: stats}."""
    out = {}
    for e in efforts:
        argv = [PY, "-u", "scripts/final_closed_launch.py", "final_s2.py", "run", "--model", model,
                "--episodes", DEV_WALKS, "--variants", "final", "--phases", "vision", "--effort", e, "--batch",
                "--max-cost", str(cap), "--out-root", str(EFFORT_DIR / e)]
        print(f"{time.strftime('%F %T')} effort {e}: {' '.join(argv[2:])}", flush=True)
        rc = subprocess.call(argv, cwd=NEW, env=env(e, model))
        if rc:
            raise SystemExit(f"effort {e}: exit {rc}")
        st = out[e] = effort_stats(model, e)
        print(f"{model} {e:6s}: {st['reasoned']}/{st['n']} requests reasoned, median {st['median_reasoning']:.0f} "
              f"(mean {st['mean_reasoning']:.0f}) reasoning tokens, ${st['cost_per_request']:.4f} per request (batch), "
              f"total ${st['total']:.2f}, {100 * st['cached_share']:.0f}% of input tokens cached", flush=True)
        if stop_at_first and st["n"] and st["reasoned"] > st["n"] / 2:
            break
    return out


def auto(model, budget, parallel):
    """Effort check (low -> medium -> high -> xhigh, then max for Claude; stop at the first passing), log it, then the
    main group, with no stop in between. Effort directories already complete resume from their ledgers without
    sending. If no setting passes, the highest one runs (the closest to the rule) and the log says so."""
    ladder = ["low", "medium", "high", "xhigh"] + (["max"] if claude(model) else [])
    stats = effort_check(model, ladder, 60.0, stop_at_first=True)
    passing = [e for e, st in stats.items() if st["n"] and st["reasoned"] > st["n"] / 2]
    effort = passing[0] if passing else ladder[-1]
    desc = "; ".join(f"{e} {st['reasoned']}/{st['n']}" for e, st in stats.items())
    st = stats[effort]
    rule = ("the lowest at which it reasons on most requests" if passing else
            "the highest setting; no setting reasons on most requests")
    line = (f"| {time.strftime('%Y-%m-%d')} | Closed models on Stage 2 and the question sets: {model} at effort {effort}, "
            f"{rule} on the vision phase of one dev walk ({desc} requests with "
            f"reasoning; {st['median_reasoning']:.0f} median reasoning tokens, {100 * st['cached_share']:.0f}% of input "
            f"cached); provider batch API; " + ("photos at BM_CLAUDE_IMAGE_SCALE, cache plan (scripts/final_closed_launch.py); "
            if claude(model) else "OpenAI prompt_cache_key per photo set (request metadata); ") + "the byte-identical "
            f"note-free memory requests of final_free reuse the final variant's answers (scripts/final_closed_reuse.py); "
            f"main group only, budget ${budget:.0f} on actual spend (scripts/final_closed_s2_driver.py). | Effort rule "
            f"as for Stage 1, applied on dev; batch, cache routing and reuse change price, not the requests. | dev effort "
            f"check `{EFFORT_DIR.relative_to(NEW)}` |\n")
    EFFORT_DIR.mkdir(parents=True, exist_ok=True)
    with open(EFFORT_DIR / "decisions.md", "a") as fh:
        fh.write(line)
    print(f"{time.strftime('%F %T')} {model}: effort {effort} chosen; logged in the analysis plan; starting main", flush=True)
    run(model, effort, ["main"], budget, parallel, dry=False)


BENIGN = re.compile(r"reasoning missing in \d+ thinking requests")


def benign_failure(log, offset):
    """True when a final_s2 step exited 1 only for 'reasoning missing'. That check is for open models (their thinking
    text must come back); OpenAI never returns reasoning text, only reasoning token counts, which the ledger keeps
    (usage.reasoning_tokens), and Claude at its rule effort answers some requests without thinking. Any other problem or a traceback still fails the step."""
    with open(log, "rb") as fh:
        fh.seek(offset)
        text = fh.read().decode("utf-8", "replace")
    if "Traceback" in text:
        return False
    found = [line.split(": ", 1)[1] for line in text.splitlines() if line.startswith("PROBLEMS ") and ": " in line]
    items = [x for f in found if f != "none" for x in f.split("; ")]
    return bool(items) and all(BENIGN.fullmatch(x) for x in items)


def run(model, effort, groups, budget, parallel, dry, only=None):
    todo = jobs(model, effort, groups)
    if only:                                              # an ordered lane: "s2rob/stab1" = job s2rob_<model>_stab1
        by = {jid: (jid, g, st) for jid, g, st in todo}
        name = {t: "{}_{}_{}".format(*t.split("/", 1)[:1], model.replace(".", ""), t.split("/", 1)[1]) for t in only}
        missing = [t for t in only if name[t] not in by]
        if missing:
            raise SystemExit(f"unknown jobs {missing}; have {sorted(by)}")
        todo = [by[name[t]] for t in only]
    kinds = {jid.split("_")[0] for jid, _, _ in todo}
    scope = next(iter(kinds)) if len(kinds) == 1 and kinds <= {"s2rob", "qrob"} else "all"
    logdir = RES / "closed_s2_logs"
    logdir.mkdir(exist_ok=True)
    if dry:
        for jid, g, steps in todo:
            for argv in steps:
                print(f"[{g}] {jid}: {json.dumps(run_settings(effort, model))} {' '.join(argv[2:])}")
        print(f"{len(todo)} jobs; budget scope {scope}: actual spend so far ${spend(model, scope):.2f} "
              f"(all Stage 2 / questions ${spend(model):.2f})")
        return
    marker = logdir / f"settings_{model}.json"           # one photo scale and effort per model's Stage 2 outputs
    settings = run_settings(effort, model)
    if marker.exists() and json.loads(marker.read_text()) != settings:
        raise SystemExit(f"{marker} records {marker.read_text().strip()}; this run asks {settings}")
    marker.write_text(json.dumps(settings) + "\n")
    lock, stop = threading.Lock(), threading.Event()
    queue = list(todo)

    def worker():
        while not stop.is_set():
            with lock:
                if not queue:
                    return
                s = spend(model, scope)
                if s >= budget:
                    print(f"{time.strftime('%F %T')} STOP: {model} {scope} spend ${s:.2f} >= budget ${budget}",
                          flush=True)
                    stop.set()
                    return
                jid, g, steps = queue.pop(0)
            print(f"{time.strftime('%F %T')} start {jid} (spend so far ${s:.2f})", flush=True)
            rc = 0
            with open(logdir / f"{jid}.log", "a") as fh:
                for argv in steps:
                    fh.flush()
                    start = fh.tell()
                    rc = subprocess.call(argv, cwd=NEW, stdout=fh, stderr=subprocess.STDOUT, env=env(effort, model))
                    if rc == 1 and "final_s2.py" in argv and benign_failure(logdir / f"{jid}.log", start):
                        print(f"{time.strftime('%F %T')} {jid}: only 'reasoning missing' (OpenAI returns reasoning "
                              "token counts, not text; Claude answers some requests without thinking); continuing", flush=True)
                        rc = 0
                    if rc:
                        break
            print(f"{time.strftime('%F %T')} {'ok' if rc == 0 else f'FAILED ({rc})'} {jid}; "
                  f"{scope} spend ${spend(model, scope):.2f}", flush=True)

    threads = [threading.Thread(target=worker) for _ in range(parallel)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"{time.strftime('%F %T')} finished; {model} {scope} spend ${spend(model, scope):.2f} (all Stage 2 / questions "
          f"${spend(model):.2f})", flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--model", required=True, choices=MODELS)
    p.add_argument("--effort", default="high")
    p.add_argument("--groups", default="main,robustness")
    p.add_argument("--jobs", default="", help="ordered lane, e.g. s2rob/stab1,s2rob/stab2")
    e = sub.add_parser("effort-check")
    e.add_argument("--model", required=True, choices=MODELS)
    e.add_argument("--efforts", default="low,medium,high")
    e.add_argument("--max-cost", type=float, default=60.0, help="reservation cap per effort directory")
    au = sub.add_parser("auto")
    au.add_argument("--model", required=True, choices=MODELS)
    au.add_argument("--budget", type=float, required=True)
    au.add_argument("--parallel", type=int, default=3)
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, choices=MODELS)
    r.add_argument("--effort", required=True, choices=("low", "medium", "high", "xhigh", "max"))
    r.add_argument("--groups", default="main")
    r.add_argument("--budget", type=float, required=True)
    r.add_argument("--parallel", type=int, default=3)
    r.add_argument("--jobs", default="", help="ordered lane, e.g. s2rob/stab1,s2rob/stab2 (default: every job of --groups)")
    a = ap.parse_args()
    if a.cmd == "plan":
        run(a.model, a.effort, a.groups.split(","), 0, 1, dry=True, only=[x for x in a.jobs.split(",") if x])
    elif a.cmd == "auto":
        auto(a.model, a.budget, a.parallel)
    elif a.cmd == "effort-check":
        effort_check(a.model, a.efforts.split(","), a.max_cost)
    else:
        run(a.model, a.effort, a.groups.split(","), a.budget, a.parallel, dry=False, only=[x for x in a.jobs.split(",") if x])


if __name__ == "__main__":
    main()
