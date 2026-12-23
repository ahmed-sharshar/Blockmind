#!/usr/bin/env python3
"""BLOCKMIND final run (2026-12-09): the GPU pool for every open-model final job (Stage 1, Stage 2, question sets).

A job file (JSON list) under results/pool/ lists the jobs:

    {"job_id": "s1_glm46v_flash_main", "estimate_h": 0.4, "gpus_needed": 1,
     "command": "$PY -u scripts/final_s1.py run --model glm46v_flash --gpus {gpus} --port {port} --split test",
     "min_free_mb": 46000,          # optional: free memory each GPU must have (default MIN_FREE_MB)
     "mem_share": 0.92,             # optional: exported as FINAL_GPU_MEM (the server's memory share; KV capacity only)
     "after": ["job_id", ...],      # optional: start only when these jobs are done
     "priority": 0}                 # optional: lower first (then by estimate_h, see --order)

{gpus} becomes the comma-separated GPU list, {port} a free port, {job_id} the id; the command runs from the repository root in its own
tmux session (final_<job_id>) with its log in pool/logs/<job_id>.log, and the session writes its exit code to
pool/exit/<job_id>.

Rules (final_common): GPUs ALLOWED_GPUS ("1", "3", "4", "5", "6", "7"), plus "2" only while the pool holds the shared atomic-mkdir
lock final_common.GPU2_LOCK (owner "final_pool"; taken when a job starts there, released when it ends, never longer);
never 0, even if idle. One job (model) per GPU. Shortest estimated job first (--order longest: longest first). A GPU is skipped while
pool/block_gpu<N> exists, or while it has less free memory than the job needs (other users share the machine). A job is skipped while pool/held/<job_id>
exists. A failed job is retried once. State lives in pool/ (running/, exit/, done/, failed/, retry/, held/), so the
scheduler can be stopped and restarted: running jobs are re-adopted from running/ (their tmux sessions keep going).

    tmux new-session -d -s final_pool "cd . && $PY -u scripts/final_pool.py run --jobs results/pool/jobs.json 2>&1 | tee -a results/pool/pool.log"
    $PY scripts/final_pool.py status [--jobs FILE]
    $PY scripts/final_pool.py block 3 [--reason TEXT]       # keep the pool off GPU 3
    $PY scripts/final_pool.py release 3                     # allow GPU 3 again (GPU 2: also frees an orphaned lock)
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402

PY = sys.executable
POOL = C.RESULTS / "pool"
JOBS = POOL / "jobs.json"
OWNER = "final_pool"                 # final_backends.POOL_OWNER: the backends accept GPU 2 only under this owner
MIN_FREE_MB = 46000                  # a vLLM server at the registry's 0.92 share needs 45.2 GB of a 48 GB GPU
TICK = 30
PORT_BASE = 8800
RETRIES = 1


def candidate_gpus():
    return [g for g in C.ALLOWED_GPUS if g not in C.FORBIDDEN_GPUS]


def log(msg):
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    POOL.mkdir(parents=True, exist_ok=True)
    with (POOL / "queue.log").open("a") as fh:
        fh.write(line + "\n")


def session_name(job_id):
    return "final_" + re.sub(r"[^A-Za-z0-9_-]", "_", job_id)


def tmux_alive(name):
    return subprocess.run(["tmux", "has-session", "-t", f"={name}"], capture_output=True).returncode == 0


def free_mb():
    out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.free", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, check=True).stdout
    return {i.strip(): int(f) for i, f in (line.split(",") for line in out.strip().splitlines())}


def other_queue_gpus():
    """GPUs held by another queue on the machine (none in the release)."""
    return set()


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


# ── GPU 2 lock (for a GPU shared with other jobs: atomic mkdir, owner file) ───────
def lock_gpu2(job_id, lock=None):
    lock = Path(lock or C.GPU2_LOCK)
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError:
        return False
    (lock / "owner").write_text(OWNER + "\n")
    (lock / "session").write_text(session_name(job_id) + "\n")
    (lock / "started").write_text(time.strftime("%FT%T%z") + "\n")
    (lock / "note").write_text(f"BLOCKMIND final pool job {job_id}\n")
    return True


def unlock_gpu2(job_id, lock=None):
    """Remove the lock only if this pool holds it for this job."""
    lock = Path(lock or C.GPU2_LOCK)
    try:
        owner = (lock / "owner").read_text().strip()
        session = (lock / "session").read_text().strip()
    except OSError:
        return False
    if owner == OWNER and session == session_name(job_id):
        shutil.rmtree(lock, ignore_errors=True)
        return True
    return False


# ── jobs and state ────────────────────────────────────────────────────────────
def load_jobs(path, order="shortest"):
    jobs = json.loads(Path(path).read_text())
    seen = set()
    for j in jobs:
        missing = {"job_id", "command", "gpus_needed", "estimate_h"} - set(j)
        if missing:
            raise SystemExit(f"job {j.get('job_id')}: missing {sorted(missing)}")
        if j["job_id"] in seen:
            raise SystemExit(f"duplicate job_id {j['job_id']}")
        seen.add(j["job_id"])
        if not 1 <= int(j["gpus_needed"]) <= len(candidate_gpus()):
            raise SystemExit(f"job {j['job_id']}: gpus_needed {j['gpus_needed']}")
        if "{gpus}" not in j["command"]:
            print(f"note: job {j['job_id']} does not use {{gpus}}", flush=True)
    sign = -1.0 if order == "longest" else 1.0      # longest first = fewer idle GPUs at the end of a long run
    # optional "priority" (default 0): lower first, then by estimate (e.g. Stage 1, then main runs, then robustness)
    return sorted(jobs, key=lambda j: (int(j.get("priority", 0)), sign * float(j["estimate_h"]), j["job_id"]))


def dirs():
    for d in ("running", "exit", "done", "failed", "retry", "held", "logs"):
        (POOL / d).mkdir(parents=True, exist_ok=True)


def state():
    done = {p.name for p in (POOL / "done").glob("*")}
    failed = {p.name for p in (POOL / "failed").glob("*")}
    held = {p.name for p in (POOL / "held").glob("*")}
    running = {p.stem: json.loads(p.read_text()) for p in (POOL / "running").glob("*.json")}
    return done, failed, held, running


def finish(job_id, rec, lock=None):
    """A running job has ended: its exit file exists, or its tmux session is gone without one (counted as failed)."""
    code_file = POOL / "exit" / job_id
    code = int(code_file.read_text().strip() or 1) if code_file.exists() else 1
    (POOL / "running" / f"{job_id}.json").unlink()
    code_file.unlink(missing_ok=True)
    if "2" in rec["gpus"]:
        unlock_gpu2(job_id, lock)
    hours = (time.time() - rec["started"]) / 3600
    if code == 0:
        (POOL / "done" / job_id).write_text(time.strftime("%F %T") + "\n")
        log(f"ok {job_id} (GPUs {','.join(rec['gpus'])}, {hours:.2f} h)")
    elif rec.get("attempt", 1) <= RETRIES:
        (POOL / "retry" / job_id).write_text(str(rec.get("attempt", 1) + 1))
        log(f"FAILED {job_id} (GPUs {','.join(rec['gpus'])}, exit {code}); will retry")
    else:
        (POOL / "failed" / job_id).write_text(f"exit {code}\n")
        log(f"FAILED {job_id} (GPUs {','.join(rec['gpus'])}, exit {code}); giving up")


def launch(job, gpus, port):
    job_id, name = job["job_id"], session_name(job["job_id"])
    logf = POOL / "logs" / f"{job_id}.log"
    cmd = (job["command"].replace("{gpus}", ",".join(gpus)).replace("{port}", str(port))
           .replace("{job_id}", job_id).replace("$PY", PY))
    env = f"FINAL_POOL_JOB={shlex.quote(job_id)} FINAL_POOL_GPUS={','.join(gpus)}"
    if job.get("mem_share") is not None:
        env += f" FINAL_GPU_MEM={float(job['mem_share']):.2f}"
    script = (f"cd {shlex.quote(str(NEW))} && echo \"$(date '+%F %T') pool start: GPUs {','.join(gpus)} port {port}\" "
              f">> {shlex.quote(str(logf))} && env {env} bash -c {shlex.quote(cmd)} >> {shlex.quote(str(logf))} 2>&1; "
              f"echo $? > {shlex.quote(str(POOL / 'exit' / job_id))}")
    if tmux_alive(name):
        raise RuntimeError(f"tmux session {name} already exists")
    subprocess.run(["tmux", "new-session", "-d", "-s", name, "bash", "-c", script], check=True)
    return name, cmd


def pick(job, idle, free):
    """GPUs for this job from the idle ones that have the memory it needs (GPU 2 last: it needs the shared lock)."""
    need = int(job["gpus_needed"])
    want = int(job.get("min_free_mb", MIN_FREE_MB))
    fits = [g for g in idle if free.get(g, 0) >= want]
    fits.sort(key=lambda g: (g == "2", free.get(g, 0)))     # the tightest GPU that fits first; GPU 2 only if needed
    return fits[:need] if len(fits) >= need else None


def run(jobs_path, tick=TICK, lock=None, exit_when_done=True, order="shortest"):
    dirs()
    jobs = load_jobs(jobs_path, order)
    by_id = {j["job_id"]: j for j in jobs}
    log(f"pool start: {len(jobs)} jobs from {jobs_path}; GPUs {','.join(candidate_gpus())} (2 only under the lock)")
    while True:
        done, failed, held, running = state()
        for job_id, rec in running.items():
            if (POOL / "exit" / job_id).exists() or not tmux_alive(rec["session"]):
                finish(job_id, rec, lock)
        done, failed, held, running = state()
        busy = {g for rec in running.values() for g in rec["gpus"]}
        pending = [j for j in jobs if j["job_id"] not in done | failed | held | set(running)]
        ours_pending = [j for j in pending if all(a in done for a in j.get("after", []))]
        if not pending and not [r for r in running if r in by_id]:
            log("pool: all jobs finished" + (f" (held: {', '.join(sorted(held))})" if held else "")
                + (f" (failed: {', '.join(sorted(failed & set(by_id)))})" if failed & set(by_id) else ""))
            if exit_when_done:
                return
        shared = other_queue_gpus()
        idle = [g for g in candidate_gpus() if g not in busy and g not in shared
                and not (POOL / f"block_gpu{g}").exists()]
        free = free_mb() if idle and ours_pending else {}
        for job in ours_pending:
            gpus = pick(job, idle, free)
            if not gpus:
                continue
            if "2" in gpus and not lock_gpu2(job["job_id"], lock):
                gpus = pick(job, [g for g in idle if g != "2"], free)
                if not gpus:
                    continue
            ports = {r["port"] for r in running.values()}
            port = next(p for p in range(PORT_BASE, PORT_BASE + 1000) if p not in ports and port_free(p))
            retry = POOL / "retry" / job["job_id"]
            attempt = int(retry.read_text()) if retry.exists() else 1
            try:
                name, cmd = launch(job, gpus, port)
            except Exception as exc:
                if "2" in gpus:
                    unlock_gpu2(job["job_id"], lock)
                log(f"could not start {job['job_id']}: {exc}")
                continue
            rec = {"session": name, "gpus": gpus, "port": port, "started": time.time(), "attempt": attempt,
                   "estimate_h": job["estimate_h"], "command": cmd}
            (POOL / "running" / f"{job['job_id']}.json").write_text(json.dumps(rec) + "\n")
            running[job["job_id"]] = rec
            retry.unlink(missing_ok=True)
            idle = [g for g in idle if g not in gpus]
            log(f"start {job['job_id']} on GPUs {','.join(gpus)} (port {port}, est {job['estimate_h']} h, attempt "
                f"{attempt}, tmux {name}, log {POOL / 'logs' / (job['job_id'] + '.log')})")
        time.sleep(tick)


def status(jobs_path):
    dirs()
    done, failed, held, running = state()
    jobs = load_jobs(jobs_path) if Path(jobs_path).exists() else []
    for j in jobs:
        n = j["job_id"]
        if n in running:
            r = running[n]
            s = (f"RUNNING GPUs {','.join(r['gpus'])} port {r['port']} for {(time.time() - r['started']) / 3600:.2f} h "
                 f"(tmux {r['session']}{'' if tmux_alive(r['session']) else ', session gone'})")
        else:
            s = ("done" if n in done else "FAILED" if n in failed else "held" if n in held else
                 "pending (retry)" if (POOL / "retry" / n).exists() else "pending")
        print(f"{float(j['estimate_h']):6.2f} h  {n:50s} {s}")
    for n in set(running) - {j["job_id"] for j in jobs}:
        print(f"         {n:50s} RUNNING (not in this job file)")
    blocks = sorted(p.name for p in POOL.glob("block_gpu*"))
    lock = C.GPU2_LOCK
    owner = (lock / "owner").read_text().strip() if (lock / "owner").exists() else ("held (no owner file)" if lock.exists() else "free")
    print(f"blocked: {', '.join(blocks) or 'none'} | GPU 2 lock: {owner} | other queue's jobs on GPUs: "
          f"{', '.join(sorted(other_queue_gpus())) or 'none'}")


def block(gpu, reason=""):
    if gpu not in candidate_gpus():
        raise SystemExit(f"GPU {gpu} is never used by the pool anyway")
    POOL.mkdir(parents=True, exist_ok=True)
    (POOL / f"block_gpu{gpu}").write_text(f"{time.strftime('%F %T')} {reason}\n")
    log(f"blocked GPU {gpu} {reason}")


def release(gpu, lock=None):
    (POOL / f"block_gpu{gpu}").unlink(missing_ok=True)
    log(f"released GPU {gpu}")
    if gpu == "2":
        lock = Path(lock or C.GPU2_LOCK)
        _, _, _, running = state() if (POOL / "running").exists() else (None, None, None, {})
        owner = (lock / "owner").read_text().strip() if (lock / "owner").exists() else None
        if owner == OWNER and not any("2" in r["gpus"] for r in running.values()):
            shutil.rmtree(lock, ignore_errors=True)
            log("GPU 2 lock held by the pool without a running job: released")


def main():
    global POOL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool-dir", default=str(POOL), help="state directory (tests use a scratch one)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--jobs", default=str(JOBS))
    r.add_argument("--gpu2-lock", default=None, help=argparse.SUPPRESS)      # tests: a scratch lock path
    r.add_argument("--tick", type=int, default=TICK)
    r.add_argument("--keep-running", action="store_true", help="keep polling after every job has finished")
    r.add_argument("--order", choices=("shortest", "longest"), default="shortest",
                   help="job order by estimate_h (default shortest first)")
    s = sub.add_parser("status")
    s.add_argument("--jobs", default=str(JOBS))
    b = sub.add_parser("block")
    b.add_argument("gpu")
    b.add_argument("--reason", default="")
    rl = sub.add_parser("release")
    rl.add_argument("gpu")
    a = ap.parse_args()
    POOL = Path(a.pool_dir)
    if a.cmd == "run":
        run(a.jobs, a.tick, lock=a.gpu2_lock, exit_when_done=not a.keep_running, order=a.order)
    elif a.cmd == "status":
        status(a.jobs)
    elif a.cmd == "block":
        block(a.gpu, a.reason)
    else:
        release(a.gpu)


if __name__ == "__main__":
    main()
