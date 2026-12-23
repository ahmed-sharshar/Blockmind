"""Run the Stage 2: every phase from one command, resumable and cost-capped.

Ledger rules (same as the Level 1 runner): every provider attempt is logged
before it is sent and after it ends; completed requests are never re-sent; a
run directory is bound to one frozen dataset, model and prompt/code version.
"""
from __future__ import annotations

import base64
from collections import Counter, OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import threading
import time

from blockmind import config
from . import dataset as dataset_mod, prompts, spec

RUNNER_VERSION = 4   # shared schema, 1h cache, batch mode, vision A/B/C = thinking sample 1 under think_all
DEFAULT_MODEL = config.SUBJECT_MODEL          # claude-sonnet-4-6, the Level 1 model
# Per-model API surface (Anthropic documentation). A fixed thinking budget exists only on
# Sonnet 4.6 and Haiku 4.5; newer models take adaptive thinking with an effort level and
# reject sampling parameters; Sonnet 5.5, Opus 5.5 and Fable 5.1 cannot switch thinking off
# (Models API), so every phase of those runs thinks at ADAPTIVE_EFFORT. Rates
# are USD per million tokens: input, output, cache write, cache read.
MODELS = {
    "claude-sonnet-4-6": {"rates": (3.00, 15.00, 3.75, 0.30), "thinking": "budget", "can_disable": True, "sampling": True},
    "claude-haiku-4-5": {"rates": (1.00, 5.00, 1.25, 0.10), "thinking": "budget", "can_disable": True, "sampling": True},
    "claude-sonnet-5": {"rates": (2.00, 10.00, 2.50, 0.20), "thinking": "adaptive", "can_disable": True, "sampling": False},
    "claude-sonnet-5-5": {"rates": (2.00, 10.00, 2.50, 0.10), "thinking": "adaptive", "can_disable": False, "sampling": False},
    "claude-opus-5-5": {"rates": (4.00, 20.00, 5.00, 0.20), "thinking": "adaptive", "can_disable": False, "sampling": False},
    # Other providers (final-runs protocol): reasoning cannot be switched off, no temperature; prices from the
    # providers' pricing pages.
    # Rates: input, output, cache write (= input; caching is automatic), cache read.
    "gpt-6-astra": {"rates": (10.00, 50.00, 10.00, 1.00), "thinking": "adaptive", "can_disable": False, "sampling": False,
                    "provider": "openai", "max_output": 128000, "efforts": ("low", "medium", "high", "xhigh")},
    "gpt-5.6-sol": {"rates": (4.00, 20.00, 4.00, 0.40), "thinking": "adaptive", "can_disable": False, "sampling": False,
                    "provider": "openai", "max_output": 128000, "efforts": ("low", "medium", "high", "xhigh")},
    "gemini-4-argon": {"rates": (4.00, 20.00, 4.00, 0.20), "thinking": "adaptive", "can_disable": False, "sampling": False,
                       "provider": "gemini", "max_output": 32768, "efforts": ("low", "medium", "high")},
    "gemini-3.1-pro-preview": {"rates": (2.00, 12.00, 2.00, 0.20), "thinking": "adaptive", "can_disable": False,
                               "sampling": False, "provider": "gemini", "max_output": 65536,
                               "efforts": ("low", "medium", "high")},
    "claude-fable-5-1": {"rates": (10.00, 50.00, 12.50, 0.25), "thinking": "adaptive", "can_disable": False, "sampling": False},
}
ADAPTIVE_EFFORT = "medium"        # adaptive models: depth is set by effort, not a token budget
ADAPTIVE_MAX_TOKENS = 64000      # about 2x the largest request seen
STREAM_ABOVE = 16000             # larger max_tokens need a streaming request (SDK timeout guard)
MODEL = DEFAULT_MODEL             # set per run by run(model=...)
THINK_ALL = False                 # run(think_all=True): every phase thinks (final-run protocol)
# Cost settings. Structured outputs put the answer schema in the cached prefix, so per-family schemas would make
# every (episode, family) pair rewrite the 12 frames, and a 5-minute cache would expire between phases. SHARED_SCHEMA gives every family one schema (prompts.unified_schema), so an
# episode's frames are written once; CACHE_TTL "1h" keeps them through a long pass; BATCH sends each pass
# through the provider's batch API at half price. Under THINK_ALL the vision-phase A/B/C request is the same
# request as thinking sample 1, so it is sent once and both rows read the same answer.
SHARED_SCHEMA = False
CACHE_TTL = "5m"                  # "5m" (write 1.25x input) or "1h" (write 2x input)
BATCH = False
BATCH_DISCOUNT = 0.5              # Anthropic and OpenAI batch pricing: half the standard input and output rates
BATCH_POLL_SECONDS = 60
BATCH_MAX_BYTES = 150_000_000     # per batch: Anthropic 256 MB, OpenAI 200 MB
BATCH_MAX_ITEMS = 2000


def _catalogue_ids():
    return sorted(spec.material_type_of())


def _cache_control():
    return {"type": "ephemeral", "ttl": "1h"} if CACHE_TTL == "1h" else {"type": "ephemeral"}


def _cost(usage, discount=1.0):
    """USD for one response: 5-minute cache writes at the catalogue rate, 1-hour writes at 2x input."""
    creation = usage.get("cache_creation") or {}
    one_hour = creation.get("ephemeral_1h_input_tokens") or 0
    five_min = creation.get("ephemeral_5m_input_tokens")
    if five_min is None:
        five_min = (usage.get("cache_creation_input_tokens") or 0) - one_hour
    write = five_min * RATES["cache_write"] + one_hour * 2.0 * RATES["input"]
    total = (usage.get("input_tokens", 0) * RATES["input"] + write
             + (usage.get("cache_read_input_tokens") or 0) * RATES["cache_read"]
             + usage.get("output_tokens", 0) * RATES["output"]) / 1e6
    return total * discount


def _rates(model):
    i, o, w, r = MODELS[model]["rates"]
    return {"input": i, "output": o, "cache_write": w, "cache_read": r}


RATES = _rates(MODEL)
IMAGE_TOKENS_RESERVE = 1800                   # Sonnet 4.6 caps images near 1,600 tokens
TYPICAL_OUTPUT = {"P_surface": 60, "P_opening": 60, "A_exposure": 260, "B_passage": 25, "V_reseen": 25,
                  "D_same_type": 10, "C_heating": 10, "M_recall": 35, "M_applyA": 130, "M_applyD": 10,
                  "note": 230}
THINKING_OUTPUT = 1500                        # typical thinking tokens per request (estimate only)
VARIANCE_TEMPERATURE = 1.0


def _now():
    return datetime.now(timezone.utc).isoformat()


def _sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _hash(value):
    return dataset_mod.stable_hash(value)


def _read_ledger(path):
    if not path.exists():
        return []
    rows = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Ledger line {number} is truncated; inspect {path} before resuming") from exc
    return rows


# ── request specifications ────────────────────────────────────────────────────
def _in_variance_subset(item_id):
    return int(hashlib.sha256(("variance|" + item_id).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < spec.VARIANCE_FRACTION


def _make(ds, *, phase, condition, family, item, episode, blocks, schema, max_tokens,
          temperature=0.0, k=None, sample=None, note_round=None, thinking=False):
    system = prompts.system_text(ds["catalogue_text"])
    config_ = MODELS[MODEL]
    thinking_budget = None
    thinking = thinking or THINK_ALL
    if thinking and config_["thinking"] == "budget":
        # A fixed budget requires the default temperature (1) and room for the answer.
        thinking_budget = spec.THINKING_BUDGET
        temperature, max_tokens = 1.0, thinking_budget + max_tokens
    elif thinking or not config_["can_disable"]:
        # thinking cannot be switched off on this model: the other phases think too
        thinking_budget = f"adaptive:{ADAPTIVE_EFFORT}"
        temperature, max_tokens = None, ADAPTIVE_MAX_TOKENS
    elif not config_["sampling"]:
        temperature = None                     # sampling parameters are rejected on this model
    if SHARED_SCHEMA and schema is not None:
        schema = prompts.unified_schema(_catalogue_ids())
        blocks = list(blocks) + [{"type": "text", "text": prompts.section_instruction(family)}]
    identity = {"model": MODEL, "prompt_version": spec.PROMPT_VERSION, "system_sha256": _sha_text(system),
                "blocks": [b["text"] if b["type"] == "text" else {"image": b["sha256"]} for b in blocks],
                "schema": schema, "max_tokens": max_tokens, "temperature": temperature, "sample": sample}
    if thinking_budget:
        identity["thinking_budget"] = thinking_budget
    if THINK_ALL and phase == "vision" and family in spec.THINKING_FAMILIES and sample is None:
        # an always-thinking run's vision answer is the very request of thinking sample 1: share its id
        identity["sample"] = 1
    image_blocks = [b for b in blocks if b["type"] == "image"]
    last_image = max((i for i, b in enumerate(blocks) if b["type"] == "image"), default=None)
    prefix = blocks[: last_image + 1] if last_image is not None else []
    # Structured outputs put the answer schema into the prompt prefix, so requests share a
    # cache entry only when both the image prefix and the schema match.
    # Changing thinking settings also invalidates cached message prefixes.
    cache_key = _hash({"system": identity["system_sha256"], "schema": schema, "thinking": thinking_budget,
                       "prefix": [b["text"] if b["type"] == "text" else b["sha256"] for b in prefix]})
    text_chars = len(system) + sum(len(b["text"]) for b in blocks if b["type"] == "text") \
        + len(json.dumps(schema or {}))
    est_input = text_chars / 3.0 + 600 + IMAGE_TOKENS_RESERVE * len(image_blocks)
    reservation = (est_input * RATES["cache_write"] + max_tokens * RATES["output"]) / 1e6
    item_id = item["item_id"] if item else None
    key = f"{condition}|{item_id or episode['episode_id']}|k={k}|s={sample}|note={note_round}"
    return {"key": key, "request_id": _hash(identity), "phase": phase, "condition": condition,
            "family": family, "item_id": item_id, "episode_id": episode["episode_id"],
            "split": episode["split"], "round": k, "sample": sample, "note_round": note_round,
            "system": system, "blocks": blocks, "schema": schema, "max_tokens": max_tokens,
            "temperature": temperature, "thinking_budget": thinking_budget,
            "cache_key": cache_key, "reservation_usd": reservation,
            "n_images": len(image_blocks), "est_text_tokens": text_chars / 3.5}


def build_requests(ds, episode_ids, phases, notes=None):
    """All requests for the selected phases, except M_note when notes are not yet known."""
    catalogue_ids = sorted(spec.material_type_of())
    items = [row for row in ds["items"] if row["episode_id"] in episode_ids]
    episodes = ds["episodes"]
    out = []
    l2 = [row for row in items if row["family"] in spec.L2_FAMILIES]
    memory = [row for row in items if row["family"] in spec.MEMORY_FAMILIES]
    for phase in spec.PHASES:
        if phase not in phases:
            continue
        if phase in ("blind", "vision"):
            for item in l2:
                ep = episodes[item["episode_id"]]
                blocks = prompts.context_blocks(phase, ep) + [{"type": "text", "text": prompts.question_text(item, ep)}]
                out.append(_make(ds, phase=phase, condition=phase, family=item["family"], item=item, episode=ep,
                                 blocks=blocks, schema=prompts.schema(item["family"], catalogue_ids),
                                 max_tokens=item["max_tokens"]))
        elif phase == "rules":
            for item in (row for row in l2 if row["family"] in spec.RULES_FAMILIES):
                ep = episodes[item["episode_id"]]
                blocks = prompts.context_blocks("rules", ep) + [
                    {"type": "text", "text": prompts.question_text(item, ep, rules=True)}]
                out.append(_make(ds, phase=phase, condition="rules", family=item["family"], item=item, episode=ep,
                                 blocks=blocks, schema=prompts.schema(item["family"], catalogue_ids),
                                 max_tokens=item["max_tokens"]))
        elif phase == "thinking":
            for item in (row for row in l2 if row["family"] in spec.THINKING_FAMILIES):
                ep = episodes[item["episode_id"]]
                blocks = prompts.context_blocks("vision", ep) + [{"type": "text", "text": prompts.question_text(item, ep)}]
                for sample in range(1, spec.THINKING_SAMPLES + 1):
                    out.append(_make(ds, phase=phase, condition="thinking", family=item["family"], item=item,
                                     episode=ep, blocks=blocks, schema=prompts.schema(item["family"], catalogue_ids),
                                     max_tokens=item["max_tokens"], thinking=True, sample=sample))
        elif phase == "variance":
            for item in (row for row in l2 if _in_variance_subset(row["item_id"])):
                ep = episodes[item["episode_id"]]
                blocks = prompts.context_blocks("variance", ep) + [{"type": "text", "text": prompts.question_text(item, ep)}]
                for sample in range(1, spec.VARIANCE_SAMPLES + 1):
                    out.append(_make(ds, phase=phase, condition="variance", family=item["family"], item=item,
                                     episode=ep, blocks=blocks, schema=prompts.schema(item["family"], catalogue_ids),
                                     max_tokens=item["max_tokens"], temperature=VARIANCE_TEMPERATURE,
                                     sample=sample))
        elif phase == "memory":
            for condition in ("M_blind", "M0", "M_full", "M_oracle_plain", "M_oracle", "M_note"):
                for item in memory:
                    ep = episodes[item["episode_id"]]
                    question = {"type": "text", "text": prompts.question_text(item, ep)}
                    schema = prompts.schema(item["family"], catalogue_ids)
                    if condition in ("M_blind", "M0"):
                        out.append(_make(ds, phase=phase, condition=condition, family=item["family"], item=item,
                                         episode=ep, blocks=prompts.context_blocks(condition, ep) + [question],
                                         schema=schema, max_tokens=item["max_tokens"]))
                        continue
                    for k in item["rounds"]:
                        if condition == "M_full":
                            context = prompts.context_blocks("M_full", ep, k=k)
                        elif condition in ("M_oracle", "M_oracle_plain"):
                            note = prompts.oracle_note(ds["oracle"][ep["episode_id"]], k,
                                                       plain=condition == "M_oracle_plain")
                            context = prompts.context_blocks(condition, ep, k=k, oracle=note)
                        else:
                            if notes is None:
                                continue
                            note = notes.get(ep["episode_id"], {}).get(k - 1) if k > 1 else None
                            if k > 1 and note is None:
                                continue
                            context = prompts.context_blocks("M_note", ep, k=k, note=note)
                        out.append(_make(ds, phase=phase, condition=condition, family=item["family"], item=item,
                                         episode=ep, blocks=context + [question], schema=schema,
                                         max_tokens=item["max_tokens"], k=k))
    return out


def note_rounds_needed(ds, episode_ids):
    """Notes after Images 1..R, where R = (largest memory question round) - 1."""
    needed = {}
    for row in ds["items"]:
        if row["family"] in spec.MEMORY_FAMILIES and row["episode_id"] in episode_ids:
            needed[row["episode_id"]] = max(needed.get(row["episode_id"], 0), max(row["rounds"]) - 1)
    return {eid: r for eid, r in needed.items() if r >= 1}


def note_request(ds, episode, k, previous):
    blocks = prompts.note_blocks(episode, k, previous)
    return _make(ds, phase="memory", condition="note", family="note", item=None, episode=episode,
                 blocks=blocks, schema=None, max_tokens=spec.NOTE_MAX_TOKENS, note_round=k)


# ── cost estimates ────────────────────────────────────────────────────────────
def expected_cost(requests):
    """Expected spend assuming one cache write per prefix group and reads afterwards."""
    seen = set()
    total = 0.0
    for r in requests:
        prefix_tokens = r["n_images"] * 1600 + r["est_text_tokens"] * 0.8
        question_tokens = r["est_text_tokens"] * 0.2 + 300
        rate = RATES["cache_read"] if r["cache_key"] in seen else RATES["cache_write"]
        seen.add(r["cache_key"])
        output = TYPICAL_OUTPUT.get(r["family"], 50) + (THINKING_OUTPUT if r.get("thinking_budget") else 0)
        total += (prefix_tokens * rate + question_tokens * RATES["input"] + output * RATES["output"]) / 1e6
    return total


# ── preview (dry run) ─────────────────────────────────────────────────────────
def write_preview(ds, requests, out):
    from PIL import Image
    preview = out / "preview"
    preview.mkdir(exist_ok=True)
    shown = OrderedDict()
    for r in requests:
        shown.setdefault((r["family"], r["condition"]), r)
    lines = ["# Model-input preview", "", "System prompt (identical for every request):", "", "```",
             requests[0]["system"] if requests else "", "```", ""]
    for (family, condition), r in shown.items():
        lines += [f"## {family} / {condition}" + (f" / round {r['round']}" if r["round"] else ""), "",
                  f"item `{r['item_id']}`, max_tokens {r['max_tokens']}, temperature {r['temperature']}", "", "```"]
        for block in r["blocks"]:
            lines.append(f"[{block['path']}]" if block["type"] == "image" else block["text"])
        lines += ["```", "", "Answer schema: `" + json.dumps(r["schema"])[:600] + "`", ""]
    (preview / "prompts.md").write_text("\n".join(lines) + "\n")
    for eid in sorted({r["episode_id"] for r in requests}):
        frames = ds["episodes"][eid]["frames"]
        sheet = Image.new("RGB", (4 * 480, 3 * 384), "white")
        for i, frame in enumerate(frames):
            with Image.open(ds["root"] / frame["path"]) as im:
                sheet.paste(im.resize((480, 384)), ((i % 4) * 480, (i // 4) * 384))
        sheet.save(preview / f"contact_{eid}.jpg", quality=90)


# ── execution ─────────────────────────────────────────────────────────────────
class Executor:
    def __init__(self, ds, out, *, max_cost, workers, max_attempts, client):
        self.ds, self.out = ds, out
        self.max_cost, self.workers, self.max_attempts = max_cost, workers, max_attempts
        self.client = client
        self.ledger_path = out / "requests.jsonl"
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.stop_reason = None
        self.history = defaultdict(list)
        self.images = {}
        self.catalogue_ids = sorted(spec.material_type_of())
        rows = _read_ledger(self.ledger_path)
        started = {(r["request_id"], r["attempt"]) for r in rows if r["status"] == "started"}
        ended = {(r["request_id"], r["attempt"]) for r in rows if r["status"] != "started"}
        for request_id, attempt in sorted(started - ended):
            # Interrupted mid-call (e.g. Ctrl-C): count its reservation as possibly charged.
            reservation = next(r["reservation_usd"] for r in rows
                               if r["request_id"] == request_id and r["attempt"] == attempt)
            rows.append(self._append({"request_id": request_id, "attempt": attempt, "status": "failed",
                                      "finished_at": _now(), "error_category": "interrupted",
                                      "retryable": True, "cost_usd": 0.0, "uncertain_cost_usd": reservation}))
            print(json.dumps({"event": "reconciled_interrupted_attempt", "request_id": request_id[:12]}), flush=True)
        for row in rows:
            self.history[row["request_id"]].append(row)
        self.spent = sum(r.get("cost_usd", 0.0) for r in rows)
        self.uncertain = sum(r.get("uncertain_cost_usd", 0.0) for r in rows)
        self.active = 0.0
        self.done_count = 0

    def _append(self, row):
        with self.ledger_path.open("a") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return row

    def completed(self, request_id):
        return next((r for r in reversed(self.history[request_id]) if r["status"] == "completed"), None)

    def attempts(self, request_id):
        return sum(r["status"] != "started" for r in self.history[request_id])

    def _image(self, path, digest):
        if path not in self.images:
            data = (self.ds["root"] / path).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Rendered image changed: {path}")
            self.images[path] = base64.b64encode(data).decode()
        return self.images[path]

    def payload(self, req):
        content = []
        for block in req["blocks"]:
            if block["type"] == "text":
                content.append({"type": "text", "text": block["text"]})
            else:
                content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                            "data": self._image(block["path"], block["sha256"])}})
        last_image = max((i for i, b in enumerate(content) if b["type"] == "image"), default=None)
        if last_image is not None:
            content[last_image]["cache_control"] = _cache_control()
        kwargs = {"model": MODEL, "max_tokens": req["max_tokens"],
                  "system": [{"type": "text", "text": req["system"], "cache_control": _cache_control()}],
                  "messages": [{"role": "user", "content": content}]}
        output_config = {}
        budget = req.get("thinking_budget")
        if isinstance(budget, int):
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": budget}
        elif budget:
            kwargs["thinking"] = {"type": "adaptive", "display": "summarized"}
            output_config["effort"] = budget.split(":", 1)[1]
        else:
            kwargs["thinking"] = {"type": "disabled"}
        if req["temperature"] is not None and not budget:
            kwargs["temperature"] = req["temperature"]
        if req["schema"] is not None:
            output_config["format"] = {"type": "json_schema", "schema": req["schema"]}
        if output_config:
            kwargs["output_config"] = output_config
        return kwargs

    def perform(self, req):
        request_id = req["request_id"]
        if self.completed(request_id):
            return self.completed(request_id)
        for attempt in range(self.attempts(request_id) + 1, self.max_attempts + 1):
            with self.lock:
                if self.stop.is_set():
                    return None
                if self.spent + self.uncertain + self.active + req["reservation_usd"] > self.max_cost:
                    self.stop_reason = "cost_cap"
                    self.stop.set()
                    print(json.dumps({"event": "stopped", "reason": "cost_cap", "spent_usd": round(self.spent, 4)}),
                          flush=True)
                    return None
                self.active += req["reservation_usd"]
                started = {"request_id": request_id, "attempt": attempt, "status": "started",
                           "started_at": _now(), "key": req["key"], "reservation_usd": req["reservation_usd"]}
                self.history[request_id].append(self._append(started))
            t0 = time.monotonic()
            retryable = False
            try:
                kwargs = self.payload(req)
                if kwargs["max_tokens"] > STREAM_ABOVE and hasattr(self.client.messages, "stream"):
                    with self.client.messages.stream(**kwargs) as stream:
                        raw = stream.get_final_message().model_dump(mode="json")
                else:
                    raw = self.client.messages.create(**kwargs).model_dump(mode="json")
                usage = raw.get("usage") or {}
                cost = _cost(usage)
                text = "".join(part.get("text", "") for part in raw.get("content", []) if part.get("type") == "text")
                thinking_text = "".join(part.get("thinking", "") for part in raw.get("content", [])
                                        if part.get("type") == "thinking")
                record = {"request_id": request_id, "attempt": attempt, "status": "completed",
                          "finished_at": _now(), "latency_seconds": round(time.monotonic() - t0, 3),
                          "key": req["key"], "response_text": text, "stop_reason": raw.get("stop_reason"),
                          "usage": usage, "response_model": raw.get("model"), "provider_id": raw.get("id"),
                          "cost_usd": cost}
                if thinking_text:
                    record["thinking_text"] = thinking_text
                if req["family"] != "note":
                    record["parsed"] = prompts.parse(req["family"], text, self.catalogue_ids)
            except Exception as exc:                                  # provider/transport failures
                status = getattr(exc, "status_code", None)
                message = str(exc).casefold()
                category = ("billing" if "credit balance" in message or "billing" in message else
                            {401: "authentication", 403: "forbidden", 404: "not_found", 429: "rate_limit",
                             400: "invalid_request"}.get(status, "transport" if status is None else "provider_error"))
                retryable = status in (408, 409, 429, 500, 502, 503, 504, 529) or status is None
                uncertain = req["reservation_usd"] if (status is None or (status or 0) >= 500) else 0.0
                record = {"request_id": request_id, "attempt": attempt, "status": "failed", "finished_at": _now(),
                          "latency_seconds": round(time.monotonic() - t0, 3), "key": req["key"],
                          "error_type": type(exc).__name__, "http_status": status, "error_category": category,
                          "retryable": retryable, "cost_usd": 0.0, "uncertain_cost_usd": uncertain}
            with self.lock:
                self.active -= req["reservation_usd"]
                self.spent += record["cost_usd"]
                self.uncertain += record.get("uncertain_cost_usd", 0.0)
                self.history[request_id].append(self._append(record))
                if record["status"] == "completed":
                    self.done_count += 1
                    if self.done_count % 20 == 0:
                        print(json.dumps({"event": "progress", "completed_this_session": self.done_count,
                                          "spent_usd": round(self.spent, 4)}), flush=True)
                elif not retryable:
                    self.stop_reason = f"fatal_{record['error_category']}"
                    self.stop.set()
                    print(json.dumps({"event": "stopped", "reason": self.stop_reason,
                                      "http_status": record["http_status"]}), flush=True)
            if record["status"] == "completed":
                return record
            if not retryable or self.stop.is_set():
                return None
            self.stop.wait(min(2 ** attempt, 20))
        return None

    # ── batch mode ──────────────────────────────────────────────────────────
    def _completed_record(self, req, raw, attempt, t0, *, discount=1.0, batch_id=None):
        usage = raw.get("usage") or {}
        text = "".join(part.get("text", "") for part in raw.get("content", []) if part.get("type") == "text")
        thinking_text = "".join(part.get("thinking", "") for part in raw.get("content", [])
                                if part.get("type") == "thinking")
        record = {"request_id": req["request_id"], "attempt": attempt, "status": "completed", "finished_at": _now(),
                  "latency_seconds": round(time.monotonic() - t0, 3), "key": req["key"], "response_text": text,
                  "stop_reason": raw.get("stop_reason"), "usage": usage, "response_model": raw.get("model"),
                  "provider_id": raw.get("id"), "cost_usd": _cost(usage, discount)}
        if batch_id:
            record.update(batch_id=batch_id, pricing="batch")
        if thinking_text:
            record["thinking_text"] = thinking_text
        if req["family"] != "note":
            record["parsed"] = prompts.parse(req["family"], text, self.catalogue_ids)
        return record

    def _failed_record(self, req, attempt, t0, status, error, *, retryable, category=None, batch_id=None):
        category = category or ("billing" if "credit balance" in str(error).casefold() or "billing" in str(error).casefold()
                                else {401: "authentication", 403: "forbidden", 404: "not_found", 429: "rate_limit",
                                      400: "invalid_request"}.get(status, "transport" if status is None else "provider_error"))
        record = {"request_id": req["request_id"], "attempt": attempt, "status": "failed", "finished_at": _now(),
                  "latency_seconds": round(time.monotonic() - t0, 3), "key": req["key"], "error_type": "BatchError",
                  "error": str(error)[:400], "http_status": status, "error_category": category, "retryable": retryable,
                  "cost_usd": 0.0, "uncertain_cost_usd": 0.0}
        if batch_id:
            record["batch_id"] = batch_id
        return record

    def _batch_chunks(self, requests):
        pending = list(OrderedDict((r["request_id"], r) for r in requests if not self.completed(r["request_id"])).values())
        pending = [r for r in pending if self.attempts(r["request_id"]) < self.max_attempts]
        chunks, chunk, size = [], [], 0
        for r in pending:
            n = sum(len(self._image(b["path"], b["sha256"])) for b in r["blocks"] if b["type"] == "image") \
                + len(json.dumps(r["schema"] or {})) + len(r["system"]) + 4000
            if chunk and (size + n > BATCH_MAX_BYTES or len(chunk) >= BATCH_MAX_ITEMS):
                chunks.append(chunk)
                chunk, size = [], 0
            chunk.append(r)
            size += n
        if chunk:
            chunks.append(chunk)
        return chunks

    def run_batch(self, requests):
        """One provider batch per chunk of a pass: half the standard rates, results within 24 hours.

        Every request gets a 'started' row before submission and a completed/failed row from the batch
        result, so the ledger reads exactly as for synchronous calls (plus batch_id and pricing)."""
        api = _batch_api(self.client)
        for chunk in self._batch_chunks(requests):
            if self.stop.is_set():
                return
            # a whole batch cannot be stopped midway, and the per-request worst case (the full output cap for
            # every request) would forbid any useful batch; guard with twice the expected cost instead
            reserve = 2.0 * expected_cost(chunk) * BATCH_DISCOUNT
            with self.lock:
                if self.spent + self.uncertain + reserve > self.max_cost:
                    self.stop_reason = "cost_cap"
                    self.stop.set()
                    print(json.dumps({"event": "stopped", "reason": "cost_cap", "spent_usd": round(self.spent, 4),
                                      "batch_reservation_usd": round(reserve, 2)}), flush=True)
                    return
                attempts = {}
                for r in chunk:
                    attempts[r["request_id"]] = self.attempts(r["request_id"]) + 1
                    self.history[r["request_id"]].append(self._append(
                        {"request_id": r["request_id"], "attempt": attempts[r["request_id"]], "status": "started",
                         "started_at": _now(), "key": r["key"], "reservation_usd": r["reservation_usd"] * BATCH_DISCOUNT,
                         "batch": True}))
            t0 = time.monotonic()
            results, batch_id, state, error = {}, None, "failed", None
            try:
                batch_id = api.submit([(r["request_id"], self.payload(r)) for r in chunk])
                print(json.dumps({"event": "batch_submitted", "batch_id": batch_id, "requests": len(chunk)}), flush=True)
                polls = 0
                while True:
                    state, counts = api.status(batch_id)
                    if state != "processing":
                        break
                    if polls % 5 == 0:
                        print(json.dumps({"event": "batch_status", "batch_id": batch_id, "counts": counts,
                                          "minutes": round((time.monotonic() - t0) / 60, 1)}), flush=True)
                    polls += 1
                    time.sleep(BATCH_POLL_SECONDS)
                if state == "ended":
                    for custom_id, raw, err in api.results(batch_id):
                        results[custom_id] = (raw, err)
                else:
                    error = f"batch {state}: {counts}"
            except Exception as exc:                       # submit/poll/download failure: every request retryable
                error = exc
            with self.lock:
                for r in chunk:
                    raw, err = results.get(r["request_id"], (None, None))
                    if raw is not None:
                        record = self._completed_record(r, raw, attempts[r["request_id"]], t0,
                                                        discount=BATCH_DISCOUNT, batch_id=batch_id)
                    else:
                        err = err or {"status_code": getattr(error, "status_code", None), "error": error or "missing result"}
                        status = err.get("status_code") if isinstance(err, dict) else None
                        detail = err.get("error") if isinstance(err, dict) else err
                        record = self._failed_record(r, attempts[r["request_id"]], t0, status, detail,
                                                     retryable=status not in (400, 401, 403, 404), batch_id=batch_id)
                    self.spent += record["cost_usd"]
                    self.history[r["request_id"]].append(self._append(record))
                    if record["status"] == "completed":
                        self.done_count += 1
                    elif not record["retryable"] and record["error_category"] in ("billing", "authentication"):
                        self.stop_reason = f"fatal_{record['error_category']}"
                        self.stop.set()
                n_ok = sum(1 for r in chunk if results.get(r["request_id"], (None, None))[0] is not None)
                print(json.dumps({"event": "batch_done", "batch_id": batch_id, "completed": n_ok,
                                  "failed": len(chunk) - n_ok, "spent_usd": round(self.spent, 4)}), flush=True)

    def run_grouped(self, requests):
        """Warm each shared prefix with one request, then run that group's rest in parallel."""
        if BATCH:
            return self.run_batch(requests)
        groups = OrderedDict()
        for r in requests:
            if not self.completed(r["request_id"]):
                groups.setdefault(r["cache_key"], []).append(r)
        unique = lambda rs: list(OrderedDict((r["request_id"], r) for r in rs).values())
        futures = []
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for group in groups.values():
                group = unique(group)
                if self.stop.is_set():
                    break
                pool.submit(self.perform, group[0]).result()
                futures += [pool.submit(self.perform, r) for r in group[1:]]
            done, _ = wait(futures)
            for future in done:
                future.result()

    def run_note_chains(self, requests_by_episode):
        """Each episode's notes are sequential (note k needs note k-1); episodes run in parallel."""
        notes = {}

        def chain(eid, rounds):
            episode = self.ds["episodes"][eid]
            previous, texts = None, {}
            for k in range(1, rounds + 1):
                req = note_request(self.ds, episode, k, previous)
                requests_by_episode.setdefault(eid, []).append(req)
                record = self.perform(req)
                if record is None or not record.get("response_text", "").strip():
                    break
                previous = record["response_text"].strip()
                texts[k] = previous
            return eid, texts

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for eid, texts in pool.map(lambda kv: chain(*kv), self.note_plan.items()):
                notes[eid] = texts
        return notes


class _AnthropicBatches:
    def __init__(self, client):
        self.client = client

    def submit(self, items):
        return self.client.messages.batches.create(requests=[{"custom_id": cid, "params": kw} for cid, kw in items]).id

    def status(self, batch_id):
        b = self.client.messages.batches.retrieve(batch_id)
        return ("ended" if b.processing_status == "ended" else "processing"), b.request_counts.model_dump()

    def results(self, batch_id):
        for entry in self.client.messages.batches.results(batch_id):
            result = entry.result
            if result.type == "succeeded":
                yield entry.custom_id, result.message.model_dump(mode="json"), None
            else:
                err = getattr(result, "error", None)
                err = err.model_dump() if hasattr(err, "model_dump") else err
                status = 429 if result.type == "expired" else (err or {}).get("error", {}).get("status") if isinstance(err, dict) else None
                yield entry.custom_id, None, {"status_code": status, "error": {"type": result.type, "detail": err}}


class _ProviderBatches:
    """OpenAI-style client exposing batch_submit / batch_status / batch_results."""
    def __init__(self, client):
        self.client = client

    def submit(self, items):
        return self.client.batch_submit(items)

    def status(self, batch_id):
        return self.client.batch_status(batch_id)

    def results(self, batch_id):
        return self.client.batch_results(batch_id)


def _batch_api(client):
    if hasattr(client, "batch_submit"):
        return _ProviderBatches(client)
    if hasattr(getattr(client, "messages", None), "batches"):
        return _AnthropicBatches(client)
    raise ValueError("this client has no batch API")


def run(dataset_dir, out_dir, *, episodes=None, phases=spec.PHASES, workers=6, max_cost=5.0,
        max_attempts=3, dry_run=False, client=None, model=DEFAULT_MODEL, effort=None, think_all=False,
        shared_schema=False, cache_ttl="5m", batch=False):
    global MODEL, RATES, ADAPTIVE_EFFORT, THINK_ALL, SHARED_SCHEMA, CACHE_TTL, BATCH
    if think_all and "variance" in phases:
        raise ValueError("think_all: the variance phase is a temperature-1 repeat of thinking-off answers; drop it")
    if cache_ttl not in ("5m", "1h"):
        raise ValueError("cache_ttl must be '5m' or '1h'")
    THINK_ALL, SHARED_SCHEMA, CACHE_TTL, BATCH = bool(think_all), bool(shared_schema), cache_ttl, bool(batch)
    if effort is not None:
        allowed = MODELS.get(model, {}).get("efforts", ("low", "medium", "high", "xhigh", "max"))
        if MODELS[model]["thinking"] != "adaptive" or effort not in allowed:
            raise ValueError(f"effort {effort!r} needs an adaptive-thinking model and one of {allowed}")
        ADAPTIVE_EFFORT = effort       # recorded in the manifest; part of every request identity
    if model not in MODELS:
        raise ValueError(f"Unknown model {model}; known: {sorted(MODELS)}")
    capabilities = MODELS[model]
    if not capabilities["sampling"] and "variance" in phases:
        raise ValueError(f"{model} does not accept a temperature; drop the variance phase")
    MODEL, RATES = model, _rates(model)
    ds = dataset_mod.load(dataset_dir)
    if "gates" not in ds["manifest"]:
        raise ValueError("Dataset was frozen without the site's readiness gates; re-run prepare")
    all_episodes = list(ds["manifest"]["episodes"])
    selected = all_episodes if not episodes else list(episodes)
    unknown = set(selected) - set(all_episodes)
    if unknown:
        raise ValueError(f"Unknown episodes: {sorted(unknown)}; available: {all_episodes}")
    phases = tuple(p for p in spec.PHASES if p in phases)
    if not phases:
        raise ValueError("No phases selected")
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    lock_file = (out / "execution.lock").open("a+")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise ValueError("Another run is using this output directory") from exc

    code_dir = Path(__file__).resolve().parent
    code_files = ["spec.py", "dataset.py", "render.py", "prompts.py", "runner.py", "scoring.py"]
    frozen = {"runner_version": RUNNER_VERSION, "model": MODEL, "rates_usd_per_million": RATES,
              "dataset_manifest_sha256": dataset_mod.sha256_file(ds["root"] / "manifest.json"),
              "dataset_root": str(ds["root"]), "prompt_version": spec.PROMPT_VERSION,
              "code_sha256": {name: dataset_mod.sha256_file(code_dir / name) for name in code_files},
              "temperature": 0.0 if capabilities["sampling"] else None,
              "thinking": ("on in every phase (think_all)" if THINK_ALL else
                           "disabled except the thinking phase" if capabilities["can_disable"]
                           else f"adaptive at effort {ADAPTIVE_EFFORT} in every phase (cannot be disabled)"),
              "adaptive_max_tokens": ADAPTIVE_MAX_TOKENS if capabilities["thinking"] == "adaptive" else None,
              "provider": capabilities.get("provider", "anthropic"),
              "model_max_output": capabilities.get("max_output"),
              "output_mode": "json_schema_shared" if SHARED_SCHEMA else "json_schema",
              "cost_revision": {"shared_schema": SHARED_SCHEMA, "cache_ttl": CACHE_TTL, "batch": BATCH,
                                "batch_discount": BATCH_DISCOUNT if BATCH else None,
                                "vision_abc_is_thinking_sample_1": THINK_ALL},
              "thinking_phase": {"families": list(spec.THINKING_FAMILIES), "samples": spec.THINKING_SAMPLES,
                                 "mode": capabilities["thinking"],
                                 "budget_tokens": spec.THINKING_BUDGET if capabilities["thinking"] == "budget" else None,
                                 "effort": ADAPTIVE_EFFORT if capabilities["thinking"] == "adaptive" else None},
              "variance": {"samples": spec.VARIANCE_SAMPLES, "fraction": spec.VARIANCE_FRACTION,
                           "temperature": VARIANCE_TEMPERATURE}}
    run_hash = _hash(frozen)
    manifest_path = out / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text())["run_hash"] != run_hash:
            raise ValueError("This output directory belongs to a different dataset/model/code version; "
                             "use a new --out directory")
    else:
        manifest_path.write_text(json.dumps({**frozen, "run_hash": run_hash, "created_at": _now()}, indent=2) + "\n")
        snapshot = out / "source_snapshot"
        snapshot.mkdir(exist_ok=True)
        for name in code_files:
            (snapshot / name).write_bytes((code_dir / name).read_bytes())

    requests = build_requests(ds, set(selected), phases)
    note_plan = note_rounds_needed(ds, set(selected)) if "memory" in phases else {}
    m_note_items = [row for row in ds["items"] if row["family"] in spec.MEMORY_FAMILIES
                    and row["episode_id"] in selected] if "memory" in phases else []
    m_note_count = sum(len(row["rounds"]) for row in m_note_items)
    note_count = sum(note_plan.values())
    approx_note = [{"family": "note", "n_images": 1, "est_text_tokens": 1200, "cache_key": f"n{i}"}
                   for i in range(note_count)]
    approx_mnote = [{"family": "M_recall", "n_images": 1, "est_text_tokens": 1400, "cache_key": f"m{i}"}
                    for i in range(m_note_count)]
    by = Counter((r["phase"], r["condition"], r["family"]) for r in requests)
    plan = {"run_hash": run_hash, "model": MODEL, "episodes": selected, "phases": list(phases),
            "requests_now": len(requests), "note_chain_requests": note_count,
            "m_note_requests_after_chains": m_note_count,
            "by_phase_condition_family": {" / ".join(k): v for k, v in sorted(by.items())},
            "reserved_upper_bound_usd": round(sum(r["reservation_usd"] for r in requests)
                                              + note_count * 0.012 + m_note_count * 0.012, 2),
            "expected_cost_usd": round(expected_cost(requests) + expected_cost(approx_note)
                                       + expected_cost(approx_mnote), 2),
            "max_cost_usd": max_cost, "dry_run": dry_run, "created_at": _now()}
    (out / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    write_preview(ds, requests, out)
    print(json.dumps({"event": "plan", **{k: plan[k] for k in ("episodes", "phases", "requests_now",
                      "note_chain_requests", "m_note_requests_after_chains", "expected_cost_usd",
                      "reserved_upper_bound_usd", "max_cost_usd")}}), flush=True)
    if dry_run:
        return plan

    if client is None:
        if capabilities.get("provider", "anthropic") != "anthropic":
            from blockmind.provider_clients import make_client
            client = make_client(capabilities["provider"], model, capabilities["max_output"])
        else:
            import anthropic
            client = anthropic.Anthropic(api_key=config.anthropic_api_key(), max_retries=0,
                                         timeout=900.0 if BATCH else 180.0)
    ex = Executor(ds, out, max_cost=max_cost, workers=workers, max_attempts=max_attempts, client=client)
    ex.note_plan = note_plan
    all_requests = list(requests)
    notes = {}
    # Episode-major pass: vision, thinking and memory requests of one episode run together, so its cached
    # frame prefix is written once and reused within the cache lifetime (phase events are still logged).
    order = {eid: i for i, eid in enumerate(selected)}
    combined = tuple(p for p in ("vision", "thinking", "memory") if p in phases)
    for phase in phases:
        if ex.stop.is_set():
            break
        print(json.dumps({"event": "phase_start", "phase": phase}), flush=True)
        if phase in combined[1:]:
            pass                                            # ran in the episode-major pass
        elif phase in combined:
            ex.run_grouped(sorted((r for r in requests if r["phase"] in combined),
                                  key=lambda r: (order[r["episode_id"]], combined.index(r["phase"]))))
        else:
            ex.run_grouped([r for r in requests if r["phase"] == phase])
        if phase == "memory" and not ex.stop.is_set():
            note_requests = {}
            notes = ex.run_note_chains(note_requests)
            all_requests += [r for rs in note_requests.values() for r in rs]
            m_note = [r for r in build_requests(ds, set(selected), ("memory",), notes=notes)
                      if r["condition"] == "M_note"]
            all_requests += m_note
            ex.run_grouped(m_note)
        print(json.dumps({"event": "phase_end", "phase": phase, "spent_usd": round(ex.spent, 4)}), flush=True)

    # Predictions: one row per planned request (notes in notes.jsonl).
    predictions, note_rows = [], []
    for r in all_requests:
        record = ex.completed(r["request_id"])
        status = "completed" if record else ("failed" if ex.attempts(r["request_id"]) else "pending")
        if r["family"] == "note":
            note_rows.append({"episode_id": r["episode_id"], "round": r["note_round"], "status": status,
                              "text": record["response_text"] if record else None,
                              "stop_reason": record["stop_reason"] if record else None})
            continue
        parsed = record.get("parsed") if record else None
        predictions.append({"key": r["key"], "request_id": r["request_id"], "phase": r["phase"],
                            "condition": r["condition"], "family": r["family"], "item_id": r["item_id"],
                            "episode_id": r["episode_id"], "split": r["split"], "round": r["round"],
                            "sample": r["sample"], "status": status,
                            "valid": bool(parsed and parsed["valid"]),
                            "answer": parsed["answer"] if parsed else None,
                            "errors": parsed["errors"] if parsed else None,
                            "stop_reason": record["stop_reason"] if record else None})
    with (out / "predictions.jsonl").open("w") as stream:
        for row in predictions:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (out / "notes.jsonl").open("w") as stream:
        for row in sorted(note_rows, key=lambda r: (r["episode_id"], r["round"])):
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    statuses = Counter(row["status"] for row in predictions)
    summary = {"run_hash": run_hash, "finished_at": _now(), "episodes": selected, "phases": list(phases),
               "statuses": dict(statuses), "valid_answers": sum(row["valid"] for row in predictions),
               "invalid_answers": sum(row["status"] == "completed" and not row["valid"] for row in predictions),
               "spent_usd": round(ex.spent, 4), "uncertain_cost_usd": round(ex.uncertain, 4),
               "stop_reason": ex.stop_reason,
               "complete": statuses.get("completed", 0) == len(predictions) and not ex.stop.is_set()}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"event": "finished", **summary}), flush=True)
    from . import scoring
    scoring.score_run(dataset_dir, out)
    return summary
