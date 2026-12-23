"""Reuse the main Stage 2 run's answers for the identical requests of the free-note variant (closed models only).

final_free re-asks every memory question whose context has no notes (M_blind, M0, M_full, M_oracle, M_oracle_plain).
Those requests are byte-identical to the final variant's (same system prompt, photographs, question, schema, token
limit, effort and sample); only the request id differs, because the runner hashes the variant's prompt-version label
into it. This tool plans final_free with a dry run, recomputes for each planned request the id it would have under the
final variant's label, and, where that id is a completed answer in final's ledger, appends the answer to final_free's
ledger under final_free's id (cost_usd 0, reused_cost_usd and reused_from kept). A hash match is the proof that the two
requests are identical; nothing else is reused, and final_free then sends only the rest (the free-note chains and the
M_note questions).

  $PY -u scripts/final_closed_reuse.py --model gpt-6.2-sol --episodes a,b,... --out-root results/stage2_test/p0
"""
import argparse
import json
import runpy
import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
NEW = SCRIPTS.parent
sys.path[:0] = [str(NEW), str(SCRIPTS)]

import final_backends as FB  # noqa: E402,F401  (registers the GPT-6.2 models)
import final_closed_launch  # noqa: E402,F401  (registers claude-fable-5-2)
from blockmind.level2 import runner, spec  # noqa: E402

SUFFIX_FREE, SUFFIX_FINAL = "+final_free", "+final"
REUSABLE = {"M_blind", "M0", "M_full", "M_oracle", "M_oracle_plain"}   # contexts without the model's notes


def plan_pairs(model, episodes, out_root, effort):
    """(final_free request id, the id under final's label, {keys}) for every final_free request planned now. One
    request can serve several items (keys) when their requests are byte-identical (e.g. M_oracle and M_oracle_plain
    when the oracle note names no catalogue entry); the runner sends it once, in both variants."""
    pairs = []
    orig = runner._make

    def make(*a, **kw):
        r = orig(*a, **kw)
        pv = spec.PROMPT_VERSION
        if pv.endswith(SUFFIX_FREE):
            spec.PROMPT_VERSION = pv[: -len(SUFFIX_FREE)] + SUFFIX_FINAL
            try:
                twin = orig(*a, **kw)
            finally:
                spec.PROMPT_VERSION = pv
            pairs.append((r["request_id"], twin["request_id"], r["key"]))
        return r

    runner._make = make
    argv = sys.argv
    sys.argv = ["final_s2.py", "run", "--model", model, "--episodes", episodes, "--variants", "final_free",
                "--effort", effort, "--batch", "--dry-run", "--out-root", str(out_root)]
    try:
        runpy.run_path(str(SCRIPTS / "final_s2.py"), run_name="__main__")
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise
    finally:
        sys.argv = argv
        runner._make = orig
    dry = Path(out_root) / "_dry_run"
    if dry.exists():
        shutil.rmtree(dry)
    unique = {}                                   # the runner builds the same request more than once while planning
    for free_id, final_id, key in pairs:
        fin, keys = unique.setdefault(free_id, (final_id, set()))
        if fin != final_id:
            raise SystemExit(f"request {free_id} maps to two final ids")
        keys.add(key)
    return [(f, fin, keys) for f, (fin, keys) in unique.items()]


def rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--episodes", required=True)
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--effort", required=True)
    a = ap.parse_args()
    out_root = Path(a.out_root)
    final_ledger = out_root / a.model / "final" / "runner" / "requests.jsonl"
    free_ledger = out_root / a.model / "final_free" / "runner" / "requests.jsonl"
    final_rows = rows(final_ledger)
    if not final_rows:
        raise SystemExit(f"no final ledger at {final_ledger}: run the final variant first")
    started, completed = {}, {}
    for r in final_rows:
        if r.get("status") == "started":
            started[r["request_id"]] = r
        elif r.get("status") == "completed":
            completed[r["request_id"]] = r
    have = {r["request_id"] for r in rows(free_ledger) if r.get("status") == "completed"}
    pairs = plan_pairs(a.model, a.episodes, out_root, a.effort)
    new, skipped = [], 0
    for free_id, final_id, keys in pairs:
        if free_id in have or not all(k.split("|")[0] in REUSABLE for k in keys):
            continue
        done = completed.get(final_id)
        if done is None:
            skipped += 1
            continue
        if done.get("key") is not None and done["key"] not in keys:
            raise SystemExit(f"key mismatch for {free_id}: {done.get('key')} vs {sorted(keys)}")
        for src in (started.get(final_id), done):
            if src is None:
                continue
            row = dict(src, request_id=free_id, reused_from=final_id)
            if row.get("status") == "completed":
                row["reused_cost_usd"] = row.get("cost_usd", 0.0)
                row["cost_usd"] = 0.0
            new.append(row)
    free_ledger.parent.mkdir(parents=True, exist_ok=True)
    with free_ledger.open("a") as fh:
        for row in new:
            fh.write(json.dumps(row) + "\n")
    n = sum(1 for r in new if r.get("status") == "completed")
    print(f"{a.model} {out_root.name}: final_free planned {len(pairs)} requests now; reused {n} identical answers from "
          f"final; {skipped} without a completed final twin (sent normally)", flush=True)


if __name__ == "__main__":
    main()
