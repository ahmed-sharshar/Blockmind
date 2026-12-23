"""Run a frozen final_* runner for the closed models (OpenAI, Anthropic, Google) without editing it.

final_s2.py looks a closed model up in blockmind.level2.runner.MODELS before final_backends is imported (which is
where gpt-6.2-astra / gpt-6.2-sol are registered), and final_questions.py has no --effort option (closed models take
final_backends.CLOSED_EFFORT, default medium). This launcher imports final_backends first, sets the GPT-6.2 effort to
the level chosen by the effort rule (high; see the analysis plan's deviations log, 2026-12-11), and then runs the
target script unchanged as __main__.

  $PY -u scripts/final_closed_launch.py final_s2.py run --model gpt-6.2-sol ... --effort high --batch --max-cost N
  $PY -u scripts/final_closed_launch.py final_questions.py run --model gpt-6.2-sol ... --allow-paid
  BM_CLAUDE_IMAGE_SCALE=0.75 BM_CLAUDE_CACHE_PLAN=1 $PY -u scripts/final_closed_launch.py final_s2.py run \
      --model claude-sonnet-5-5 ...

The Claude cost settings (photo scale, cache plan, effort) are described at "Claude (Anthropic) cost settings" below.
"""
import json
import os
import runpy
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path[:0] = [str(SCRIPTS.parent), str(SCRIPTS)]

import final_backends as FB  # noqa: E402

GPT62_EFFORT = os.environ.get("GPT62_EFFORT", "high")    # Stage 2 sets it from its own dev effort check
if GPT62_EFFORT not in ("low", "medium", "high", "xhigh"):
    raise SystemExit(f"GPT62_EFFORT={GPT62_EFFORT!r}")
for _m, _caps in FB.EXTRA_CLOSED_MODELS.items():
    if _caps.get("provider") == "openai":
        FB.CLOSED_EFFORT[_m] = GPT62_EFFORT

# Cache routing (GPT62_CACHE_KEY=1): requests that start with the same system prompt and photographs (one walk) get the
# same prompt_cache_key, so OpenAI routes them to the same cache; GPT62_CACHE_RETENTION (e.g. "24h") asks for longer
# retention. Request metadata only: the model's input is unchanged. Off unless set; checked on dev first.
if os.environ.get("GPT62_CACHE_KEY") == "1":
    import hashlib
    from blockmind import provider_clients as PC

    _orig_body = PC.OpenAIClient._body

    def _body(self, model, max_tokens, kwargs):
        body = _orig_body(self, model, max_tokens, kwargs)
        h = hashlib.sha256(model.encode())
        for m in body["messages"]:
            content = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
            if m["role"] == "system":
                h.update(json_text(content))
                continue
            for part in content:                 # the photographs of the request ("Image k:" labels between them)
                if part["type"] == "image_url":
                    h.update(part["image_url"]["url"][-4096:].encode())
            break
        body["prompt_cache_key"] = "bm-" + h.hexdigest()[:40]
        if os.environ.get("GPT62_CACHE_RETENTION"):
            body["prompt_cache_retention"] = os.environ["GPT62_CACHE_RETENTION"]
        return body

    def json_text(content):
        return "".join(p.get("text", "") for p in content).encode()

    PC.OpenAIClient._body = _body

# Photo scaling (GPT62_IMAGE_SCALE, e.g. 0.75; for the closed Stage 2 runs, to cut input cost):
# every photograph sent to an OpenAI model is resized by this factor (Lanczos, JPEG quality 92) just before sending.
# Request ids and ledgers are unchanged, so a directory must not mix scales: final_closed_s2_driver.py writes and checks
# results/closed_s2_logs/settings_<model>.json (scale, effort, cache key) before every run.
_SCALE = float(os.environ.get("GPT62_IMAGE_SCALE", "1") or 1)
if _SCALE != 1.0:
    import base64
    import hashlib as _hl
    import io
    from PIL import Image
    from blockmind import provider_clients as _PC

    if not 0.3 <= _SCALE < 1.0:
        raise SystemExit(f"GPT62_IMAGE_SCALE={_SCALE}")
    _resized = {}

    def _scale_url(url):
        key = _hl.sha256(url.encode()).hexdigest()
        if key not in _resized:
            head, data = url.split(",", 1)
            im = Image.open(io.BytesIO(base64.b64decode(data)))
            im = im.convert("RGB").resize((round(im.width * _SCALE), round(im.height * _SCALE)), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=92)
            _resized[key] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        return _resized[key]

    _body_before_scale = _PC.OpenAIClient._body

    def _scaled_body(self, model, max_tokens, kwargs):
        body = _body_before_scale(self, model, max_tokens, kwargs)
        for m in body["messages"]:
            if isinstance(m["content"], list):
                for part in m["content"]:
                    if part.get("type") == "image_url":
                        part["image_url"]["url"] = _scale_url(part["image_url"]["url"])
        return body

    _PC.OpenAIClient._body = _scaled_body

# ── Claude (Anthropic) cost settings ──────────────────────────────────
# Price only: request ids, ledgers and the model's text input are unchanged. (BM_ prefix: Claude Code exports its own
# CLAUDE_EFFORT to every shell it starts.) final_closed_s2_driver.py /
# final_closed_s1_driver.py record the settings per model (closed_s*_logs/settings_<model>.json) and refuse to mix them.
#
# BM_CLAUDE_EFFORT      effort of the Claude models for runners without --effort (final_questions.py); default
#                       final_backends.CLOSED_EFFORT (the effort rule: Sonnet 5.5 high, Opus 5.5 medium).
# BM_CLAUDE_IMAGE_SCALE e.g. 0.75: every base64 photograph sent through the anthropic SDK (Messages create / stream /
#                       count_tokens, Message Batches create) is resized as for GPT-6.2 (Lanczos, JPEG quality 92), so
#                       Claude sees the same 960x768 pixels. Claude 4.7+ models read images at up to 2,576 px:
#                       ceil(w/28) x ceil(h/28) tokens = 1,702 per 1280x1024 photograph, 980 at 960x768 (-42%).
# BM_CLAUDE_CACHE_PLAN=1 batch runs only. Structured outputs are rendered into the prompt, so a cache entry holds the
#                       system text, the answer schema and the photographs, and only requests with the same three share
#                       it. A 1-hour write costs 2x input and a read 0.05x (Sonnet / Opus 5.5), so:
#                       - a prefix is marked for caching only when at least CACHE_MIN_GROUP requests share it (two would
#                         pay 2.05x for 2x uncached); text-only question requests mark system + their fixed first block;
#                       - requests in one batch run concurrently and would each miss and write, so a batch run is sent
#                         in waves: one request per cached group first (it writes the entry), then the rest of those
#                         groups (they read it);
#                       - the memory note chains (round k needs note k-1) go through the batch API one round at a time
#                         (the frozen runner sends them synchronously at full price).
CLAUDE_MODELS = ("claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2")
# Claude Fable 5.2, registered here rather than in the frozen blockmind/level2/runner.MODELS,
# in its format: rates = input, output, 5-minute cache write, cache read, USD per million tokens (platform pricing page
# 2026-12-16; 1-hour write = 2x input, batch = 50%); thinking always on (adaptive, effort low..max); no sampling
# parameters; max output 128,000 (Models API). Effort per stage from the protocol's rule on dev (analysis plan log).
FB.L2R.MODELS.setdefault("claude-fable-5-2", {"rates": (8.00, 40.00, 10.00, 0.20), "thinking": "adaptive",
                                              "can_disable": False, "sampling": False, "max_output": 128000,
                                              "efforts": ("low", "medium", "high", "xhigh", "max")})
CACHE_MIN_GROUP = 3
WAVE_GROUPS = {"q": 150, "s2": 40}          # cached groups per wave: final_backends runners / the Stage 2 runner

if os.environ.get("BM_CLAUDE_EFFORT"):
    if os.environ["BM_CLAUDE_EFFORT"] not in ("low", "medium", "high", "xhigh", "max"):
        raise SystemExit(f"BM_CLAUDE_EFFORT={os.environ['BM_CLAUDE_EFFORT']!r}")
    for _m in CLAUDE_MODELS:
        FB.CLOSED_EFFORT[_m] = os.environ["BM_CLAUDE_EFFORT"]

_CSCALE = float(os.environ.get("BM_CLAUDE_IMAGE_SCALE", "1") or 1)
if _CSCALE != 1.0:
    import base64
    import hashlib as _hl
    import io
    from PIL import Image
    from anthropic.resources.messages import batches as _AB, messages as _AM

    if not 0.3 <= _CSCALE < 1.0:
        raise SystemExit(f"BM_CLAUDE_IMAGE_SCALE={_CSCALE}")
    _c_resized = {}

    def _scale_b64(data):
        key = _hl.sha256(data.encode()).hexdigest()
        if key not in _c_resized:
            im = Image.open(io.BytesIO(base64.b64decode(data)))
            im = im.convert("RGB").resize((round(im.width * _CSCALE), round(im.height * _CSCALE)), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=92)
            _c_resized[key] = base64.b64encode(buf.getvalue()).decode()
        return _c_resized[key]

    def _scaled_messages(messages):
        out = []
        for m in messages:
            if isinstance(m.get("content"), list):
                parts = []
                for p in m["content"]:
                    if p.get("type") == "image" and (p.get("source") or {}).get("type") == "base64":
                        p = {**p, "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": _scale_b64(p["source"]["data"])}}
                    parts.append(p)
                m = {**m, "content": parts}
            out.append(m)
        return out

    def _scaling(method):
        def wrapped(self, *args, **kwargs):
            if "messages" in kwargs:
                kwargs["messages"] = _scaled_messages(kwargs["messages"])
            return method(self, *args, **kwargs)
        return wrapped

    for _name in ("create", "stream", "count_tokens"):
        setattr(_AM.Messages, _name, _scaling(getattr(_AM.Messages, _name)))
    _batches_create = _AB.Batches.create

    def _scaled_batches_create(self, *args, **kwargs):
        kwargs["requests"] = [{**r, "params": {**r["params"], "messages": _scaled_messages(r["params"]["messages"])}}
                              for r in kwargs["requests"]]
        return _batches_create(self, *args, **kwargs)

    _AB.Batches.create = _scaled_batches_create

if os.environ.get("BM_CLAUDE_CACHE_PLAN") == "1":
    import hashlib as _hl2
    from collections import OrderedDict
    from blockmind.level2 import runner as _R

    def _waves(groups, size):
        """[(first, rest)]: per wave of `size` cached groups (CACHE_MIN_GROUP requests or more), each group's first
        request and then the others; the requests of uncached groups last, in one pass (nothing waits on them)."""
        cached = [rs for rs in groups.values() if len(rs) >= CACHE_MIN_GROUP]
        for i in range(0, len(cached), size):
            wave = cached[i:i + size]
            yield [rs[0] for rs in wave], [r for rs in wave for r in rs[1:]]
        loose = [r for rs in groups.values() if len(rs) < CACHE_MIN_GROUP for r in rs]
        if loose:
            yield loose, []

    # final_backends (Stage 1, question sets): AnthropicBackend.run_batch
    _fb_run_batch = FB.ClosedBackend.run_batch

    def _prefix_key(r, n):
        return _hl2.sha256(json.dumps([r["system"], [b.get("text", b.get("sha256")) for b in r["blocks"][:n]],
                                       r.get("schema"), r["thinking"], r.get("sampling", "greedy")],
                                      sort_keys=True).encode()).hexdigest()

    def _primed_run_batch(self, requests):
        if self.provider != "anthropic":
            yield from _fb_run_batch(self, requests)
            return
        groups = OrderedDict()
        for r in requests:
            r = dict(r)
            n = r.get("cache_prefix_blocks")
            if not n and len(r["blocks"]) > 1 and r["blocks"][0]["type"] == "text" \
                    and not any(b["type"] == "image" for b in r["blocks"]):
                n = 1                                     # text only: system + the fixed first block
            r["cache_prefix_blocks"] = n
            groups.setdefault(_prefix_key(r, n) if n else r["request_id"], []).append(r)
        for rs in groups.values():
            if len(rs) < CACHE_MIN_GROUP:
                for r in rs:
                    r["cache_prefix_blocks"] = None
        for first, rest in _waves(groups, WAVE_GROUPS["q"]):
            yield from _fb_run_batch(self, first)
            if rest:
                yield from _fb_run_batch(self, rest)

    FB.ClosedBackend.run_batch = _primed_run_batch

    # Stage 2 runner (blockmind/level2/runner.Executor), Anthropic clients in batch mode
    _CACHE_OK = set()
    _run_grouped, _payload, _note_chains = _R.Executor.run_grouped, _R.Executor.payload, _R.Executor.run_note_chains

    def _anthropic(client):
        return hasattr(getattr(client, "messages", None), "batches") and not hasattr(client, "batch_submit")

    def _primed_run_grouped(self, requests):
        if not (_R.BATCH and _anthropic(self.client)):
            return _run_grouped(self, requests)
        groups = OrderedDict()
        for r in OrderedDict((r["request_id"], r) for r in requests).values():
            if not self.completed(r["request_id"]):
                groups.setdefault(r["cache_key"], []).append(r)
        _CACHE_OK.update(k for k, rs in groups.items() if len(rs) >= CACHE_MIN_GROUP)
        for first, rest in _waves(groups, WAVE_GROUPS["s2"]):
            if self.stop.is_set():
                return
            self.run_batch(first)
            if rest and not self.stop.is_set():
                self.run_batch(rest)

    def _plan_payload(self, req):
        kw = _payload(self, req)
        if _R.BATCH and _anthropic(self.client) and req["cache_key"] not in _CACHE_OK:
            kw["system"] = [{k: v for k, v in b.items() if k != "cache_control"} for b in kw["system"]]
            for m in kw["messages"]:
                m["content"] = [{k: v for k, v in b.items() if k != "cache_control"} for b in m["content"]]
        return kw

    def _batched_note_chains(self, requests_by_episode):
        """As runner.Executor.run_note_chains (note k needs note k-1; a chain stops at a failed or empty note), with
        round k of every walk in one provider batch; failed notes are re-sent up to max_attempts."""
        if not (_R.BATCH and _anthropic(self.client)):
            return _note_chains(self, requests_by_episode)
        state = OrderedDict((eid, {"previous": None, "texts": {}, "alive": True}) for eid in self.note_plan)
        for k in range(1, max(self.note_plan.values(), default=0) + 1):
            this = []
            for eid, rounds in self.note_plan.items():
                if state[eid]["alive"] and k <= rounds:
                    req = _R.note_request(self.ds, self.ds["episodes"][eid], k, state[eid]["previous"])
                    requests_by_episode.setdefault(eid, []).append(req)
                    this.append((eid, req))
            for _ in range(self.max_attempts):
                todo = [r for _, r in this if not self.completed(r["request_id"])
                        and self.attempts(r["request_id"]) < self.max_attempts]
                if not todo or self.stop.is_set():
                    break
                self.run_batch(todo)
            for eid, req in this:
                record = self.completed(req["request_id"])
                if record is None or not record.get("response_text", "").strip():
                    state[eid]["alive"] = False
                    continue
                state[eid]["previous"] = record["response_text"].strip()
                state[eid]["texts"][k] = state[eid]["previous"]
        return {eid: s["texts"] for eid, s in state.items()}

    _R.Executor.run_grouped = _primed_run_grouped
    _R.Executor.payload = _plan_payload
    _R.Executor.run_note_chains = _batched_note_chains

# ── Gemini 4 (Google) cost settings ──────────────────────────────
# Price only, as for Claude: request ids, ledgers and the model's text input are unchanged; final_closed_s2_driver.py
# records the settings per model (closed_s2_logs/settings_<model>.json) and refuses to mix them.
#
# BM_GEMINI_EFFORT        thinkingLevel of the Gemini models for runners without --effort (final_questions.py).
# BM_GEMINI_IMAGE_SCALE   e.g. 0.75: every photograph sent to a Gemini model is resized as for GPT-6.2 and Claude
#                         (Lanczos, JPEG quality 92), so every closed model sees the same 960x768 pixels. Gemini bills a
#                         photograph at a fixed 1,120 tokens (default media resolution): this sets the pixels, not the price.
# BM_GEMINI_BATCH_TOKENS  prompt tokens per provider batch (GeminiClient.BATCH_TOKENS): the batch queue is capped per model
#                         and account tier, and the driver's parallel jobs share it.
# BM_GEMINI_CACHE_PLAN=1  batch runs only: as for Claude, a batch run is sent in waves, one request per shared prefix
#                         (system text, schema, photographs) first, then the rest of those groups (groups of two
#                         already; question requests without photographs in one pass), for Gemini 4's implicit cache
#                         (prompts of 4,096+ tokens, cached input at 5%). Off in the runs: no request was served from
#                         the cache on 2026-12-17 (dev walk in waves, and repeated identical prompts sent one by one,
#                         both models), so the waves would only add batch round trips.
# GPT62_CACHE_PLAN=1       the same waves for the OpenAI models (2026-12-17, GPT-6.3 Astra), whose prompt cache works in
#                         batch mode (GPT-6.2: 21-64% of input cached without waves); question requests without
#                         photographs share system text + their first block, as for Claude.
# Always, Gemini and OpenAI clients in batch mode: the memory note chains go through the batch API one round at a time
# (the frozen runner sends them synchronously at full price), as in the Claude cache plan.
GEMINI_MODELS = tuple(m for m, c in FB.EXTRA_CLOSED_MODELS.items() if c.get("provider") == "gemini")
if os.environ.get("BM_GEMINI_EFFORT"):
    if os.environ["BM_GEMINI_EFFORT"] not in ("low", "medium", "high", "xhigh"):
        raise SystemExit(f"BM_GEMINI_EFFORT={os.environ['BM_GEMINI_EFFORT']!r}")
    for _m in GEMINI_MODELS:
        FB.CLOSED_EFFORT[_m] = os.environ["BM_GEMINI_EFFORT"]

if os.environ.get("BM_GEMINI_BATCH_TOKENS"):
    from blockmind import provider_clients as _GPC
    _GPC.GeminiClient.BATCH_TOKENS = int(os.environ["BM_GEMINI_BATCH_TOKENS"])

_GSCALE = float(os.environ.get("BM_GEMINI_IMAGE_SCALE", "1") or 1)
if _GSCALE != 1.0:
    import base64
    import hashlib as _hl4
    import io
    from PIL import Image
    from blockmind import provider_clients as _GPC

    if not 0.3 <= _GSCALE < 1.0:
        raise SystemExit(f"BM_GEMINI_IMAGE_SCALE={_GSCALE}")
    _g_resized = {}

    def _g_scale_b64(data):
        key = _hl4.sha256(data.encode()).hexdigest()
        if key not in _g_resized:
            im = Image.open(io.BytesIO(base64.b64decode(data)))
            im = im.convert("RGB").resize((round(im.width * _GSCALE), round(im.height * _GSCALE)), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=92)
            _g_resized[key] = base64.b64encode(buf.getvalue()).decode()
        return _g_resized[key]

    _g_body = _GPC.GeminiClient._body

    def _g_scaled_body(self, model, max_tokens, kwargs):
        body = _g_body(self, model, max_tokens, kwargs)
        for c in body["contents"]:
            for part in c["parts"]:
                if "inlineData" in part:
                    part["inlineData"] = {"mimeType": "image/jpeg", "data": _g_scale_b64(part["inlineData"]["data"])}
        return body

    _GPC.GeminiClient._body = _g_scaled_body

_PLANNED = {p for p, v in (("gemini", "BM_GEMINI_CACHE_PLAN"), ("openai", "GPT62_CACHE_PLAN")) if os.environ.get(v) == "1"}
if _PLANNED:
    import hashlib as _hl5
    from collections import OrderedDict as _OD
    from blockmind import provider_clients as _GPC
    from blockmind.level2 import runner as _GR

    def _g_waves(groups, size):
        """As _waves (Claude), with every group of two or more requests primed."""
        primed = [rs for rs in groups.values() if len(rs) >= 2]
        for i in range(0, len(primed), size):
            wave = primed[i:i + size]
            yield [rs[0] for rs in wave], [r for rs in wave for r in rs[1:]]
        loose = [r for rs in groups.values() if len(rs) < 2 for r in rs]
        if loose:
            yield loose, []

    # final_backends (question sets): ProviderBackend.run_batch for the planned providers
    _g_fb_run_batch = FB.ClosedBackend.run_batch

    def _g_primed_run_batch(self, requests):
        if self.provider not in _PLANNED:
            yield from _g_fb_run_batch(self, requests)
            return
        groups = _OD()
        for r in requests:
            photos = [i for i, b in enumerate(r["blocks"]) if b["type"] == "image"]
            if not photos and not (self.provider == "openai" and len(r["blocks"]) > 1):
                groups.setdefault(r["request_id"], []).append(r)
                continue
            n = r.get("cache_prefix_blocks") or (photos[-1] + 1 if photos else 1)
            key = _hl5.sha256(json.dumps([r["system"], [b.get("text", b.get("sha256")) for b in r["blocks"][:n]],
                                          r.get("schema")], sort_keys=True).encode()).hexdigest()
            groups.setdefault(key, []).append(r)
        for first, rest in _g_waves(groups, WAVE_GROUPS["q"]):
            yield from _g_fb_run_batch(self, first)
            if rest:
                yield from _g_fb_run_batch(self, rest)

    FB.ClosedBackend.run_batch = _g_primed_run_batch

    # Stage 2 runner (blockmind/level2/runner.Executor), planned providers' clients in batch mode
    _g_run_grouped = _GR.Executor.run_grouped

    def _g_primed_run_grouped(self, requests):
        if not (_GR.BATCH and _provider(self.client) in _PLANNED):
            return _g_run_grouped(self, requests)
        groups = _OD()
        for r in _OD((r["request_id"], r) for r in requests).values():
            if not self.completed(r["request_id"]):
                groups.setdefault(r["cache_key"], []).append(r)
        for first, rest in _g_waves(groups, WAVE_GROUPS["s2"]):
            if self.stop.is_set():
                return
            self.run_batch(first)
            if rest and not self.stop.is_set():
                self.run_batch(rest)

    _GR.Executor.run_grouped = _g_primed_run_grouped

# Gemini and OpenAI clients in batch mode (always; a no-op for other clients): note chains one round per provider batch
from collections import OrderedDict as _ODict  # noqa: E402
from blockmind import provider_clients as _GPC  # noqa: E402
from blockmind.level2 import runner as _GR  # noqa: E402

_g_note_chains = _GR.Executor.run_note_chains


def _provider(client):
    return "gemini" if isinstance(client, _GPC.GeminiClient) else "openai" if isinstance(client, _GPC.OpenAIClient) else None


def _g_batched_note_chains(self, requests_by_episode):
    """As the Claude cache plan's note chains: round k of every walk in one provider batch."""
    if not (_GR.BATCH and _provider(self.client)):
        return _g_note_chains(self, requests_by_episode)
    state = _ODict((eid, {"previous": None, "texts": {}, "alive": True}) for eid in self.note_plan)
    for k in range(1, max(self.note_plan.values(), default=0) + 1):
        this = []
        for eid, rounds in self.note_plan.items():
            if state[eid]["alive"] and k <= rounds:
                req = _GR.note_request(self.ds, self.ds["episodes"][eid], k, state[eid]["previous"])
                requests_by_episode.setdefault(eid, []).append(req)
                this.append((eid, req))
        for _ in range(self.max_attempts):
            todo = [r for _, r in this if not self.completed(r["request_id"])
                    and self.attempts(r["request_id"]) < self.max_attempts]
            if not todo or self.stop.is_set():
                break
            self.run_batch(todo)
        for eid, req in this:
            record = self.completed(req["request_id"])
            if record is None or not record.get("response_text", "").strip():
                state[eid]["alive"] = False
                continue
            state[eid]["previous"] = record["response_text"].strip()
            state[eid]["texts"][k] = state[eid]["previous"]
    return {eid: s["texts"] for eid, s in state.items()}


_GR.Executor.run_note_chains = _g_batched_note_chains

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("final_s2.py", "final_questions.py", "final_s1.py"):
        raise SystemExit("usage: final_closed_launch.py {final_s2.py|final_questions.py|final_s1.py} ARGS...")
    target = SCRIPTS / sys.argv[1]
    sys.argv = [str(target), *sys.argv[2:]]
    runpy.run_path(str(target), run_name="__main__")
