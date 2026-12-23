"""Anthropic-shaped clients for OpenAI and Gemini reasoning models (Level 2 runner, final-runs protocol).

`client.messages.create(**kwargs)` takes exactly what blockmind.level2.runner sends to Anthropic
(system text blocks, user content with base64 images and text, output_config.format JSON schema,
output_config.effort, max_tokens, adaptive thinking) and returns an object whose
`model_dump()` has the Anthropic message shape the runner records: `content` (a `thinking`
block when the provider returns reasoning text, then the answer `text`), `stop_reason`
(end_turn / max_tokens / refusal), `model` (the provider's returned model string) and `usage`:
  input_tokens                uncached prompt tokens
  cache_read_input_tokens     cached prompt tokens (billed at the provider's cached rate)
  output_tokens               answer + reasoning tokens (the provider bills both as output)
  reasoning_tokens            reasoning tokens alone (OpenAI reasoning_tokens, Gemini thoughtsTokenCount)
so the runner's cost accounting and the effort rule ("reasoning tokens above zero") work unchanged.

Effort maps to OpenAI `reasoning_effort` and to Gemini `thinkingConfig.thinkingLevel`; the provider
rejects levels it does not offer (HTTP 400, which stops the run). Requested max_tokens is clamped to
the model's maximum output (recorded in the run manifest). Neither provider takes a temperature here:
the runner sends none for models registered without sampling.
Errors carry `status_code` (None for transport failures) so the runner's retry policy applies.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

SECRETS = Path(__file__).resolve().parents[1] / ".secrets.json"


class ProviderHTTPError(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


class _Message:
    def __init__(self, raw):
        self._raw = raw

    def model_dump(self, mode="json"):
        return self._raw


def _post(url, body, headers, timeout):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:400].decode(errors="replace")
        raise ProviderHTTPError(exc.code, f"HTTP {exc.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ProviderHTTPError(None, f"transport: {type(exc).__name__}") from None


def _get(url, headers, timeout):
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise ProviderHTTPError(exc.code, f"HTTP {exc.code}: {exc.read()[:400].decode(errors='replace')}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ProviderHTTPError(None, f"transport: {type(exc).__name__}") from None


def _get_text(url, headers, timeout):
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode()
    except urllib.error.HTTPError as exc:
        raise ProviderHTTPError(exc.code, f"HTTP {exc.code}: {exc.read()[:400].decode(errors='replace')}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ProviderHTTPError(None, f"transport: {type(exc).__name__}") from None


def _system_text(system):
    if isinstance(system, list):
        return "\n\n".join(b["text"] for b in system if b.get("type") == "text")
    return system or ""


def _blocks(content):
    return [{"type": "text", "text": content}] if isinstance(content, str) else content


class _Base:
    secret = ""

    def __init__(self, model, *, max_output, timeout=1800.0):
        self.key = json.loads(SECRETS.read_text())[self.secret]
        self.model, self.max_output, self.timeout = model, int(max_output), timeout
        self.messages = self

    def _check(self, model, kwargs):
        if model != self.model:
            raise ValueError(f"client serves {self.model}, request asked for {model}")
        extra = set(kwargs) - {"system", "messages", "thinking", "output_config", "temperature"}
        if extra:
            raise TypeError(f"unsupported arguments {sorted(extra)}")
        if kwargs.get("temperature") is not None:
            raise ValueError(f"{model}: temperature is not sent to this provider's reasoning models")


class OpenAIClient(_Base):
    """Chat Completions with reasoning_effort, strict JSON schema, images as data URLs.

    Batches: batch_submit / batch_status / batch_results wrap the Batch API
    (JSONL file upload, /v1/batches, output file); the runner pays 50% of the standard rates for them."""
    secret = "openai_api_key"
    # GPT-5.6 and later write the prompt to the cache automatically, at 1.25x input; "explicit" (no breakpoints marked)
    # writes nothing, for runs whose prompts are not shared (BM_OPENAI_CACHE_MODE=explicit, Stage 1)
    CACHE_MODE = os.environ.get("BM_OPENAI_CACHE_MODE") or None

    def _body(self, model, max_tokens, kwargs):
        self._check(model, kwargs)
        out_cfg = kwargs.get("output_config") or {}
        messages = []
        system = _system_text(kwargs.get("system"))
        if system:
            messages.append({"role": "system", "content": system})
        for m in kwargs["messages"]:
            parts = []
            for b in _blocks(m["content"]):
                if b["type"] == "text":
                    parts.append({"type": "text", "text": b["text"]})
                elif b["type"] == "image":
                    s = b["source"]
                    parts.append({"type": "image_url", "image_url": {"url": f"data:{s['media_type']};base64,{s['data']}"}})
                else:
                    raise ValueError(f"unsupported content block {b['type']}")
            messages.append({"role": m["role"], "content": parts})
        body = {"model": model, "messages": messages, "max_completion_tokens": min(int(max_tokens), self.max_output)}
        if out_cfg.get("effort"):
            body["reasoning_effort"] = out_cfg["effort"]
        if self.CACHE_MODE:
            body["prompt_cache_options"] = {"mode": self.CACHE_MODE}
        if out_cfg.get("format"):
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "answer", "schema": out_cfg["format"]["schema"], "strict": True}}
        return body

    @staticmethod
    def _message(raw, body):
        choice = raw["choices"][0]
        usage = raw.get("usage") or {}
        details = usage.get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens") or 0
        written = details.get("cache_write_tokens") or 0    # GPT-5.6+: billed at the cache-write rate (1.25x input)
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        message = choice.get("message") or {}
        finish = choice.get("finish_reason")
        stop = "refusal" if message.get("refusal") else {"stop": "end_turn", "length": "max_tokens"}.get(finish, finish)
        return _Message({
            "id": raw.get("id"), "type": "message", "role": "assistant", "model": raw.get("model"),
            "content": [{"type": "text", "text": message.get("content") or ""}],
            "stop_reason": stop, "provider": "openai", "system_fingerprint": raw.get("system_fingerprint"),
            "refusal": message.get("refusal"),
            "usage": {"input_tokens": usage.get("prompt_tokens", 0) - cached - written, "cache_read_input_tokens": cached,
                      "cache_creation_input_tokens": written,
                      "output_tokens": usage.get("completion_tokens", 0), "reasoning_tokens": reasoning,
                      "max_completion_tokens_sent": body["max_completion_tokens"]}})

    def create(self, *, model, max_tokens, **kwargs):
        body = self._body(model, max_tokens, kwargs)
        raw = _post("https://api.openai.com/v1/chat/completions", body,
                    {"Authorization": "Bearer " + self.key}, self.timeout)
        return self._message(raw, body)

    # ── Batch API ────────────────────────────────────────────────────────────
    def _auth(self):
        return {"Authorization": "Bearer " + self.key}

    def batch_submit(self, items):
        """items: [(custom_id, create() kwargs incl. model and max_tokens)] -> batch id."""
        import requests
        lines = []
        for custom_id, kw in items:
            kw = dict(kw)
            body = self._body(kw.pop("model"), kw.pop("max_tokens"), kw)
            lines.append(json.dumps({"custom_id": custom_id, "method": "POST", "url": "/v1/chat/completions", "body": body}))
        data = ("\n".join(lines) + "\n").encode()
        r = requests.post("https://api.openai.com/v1/files", headers=self._auth(), data={"purpose": "batch"},
                          files={"file": ("requests.jsonl", data, "application/jsonl")}, timeout=self.timeout)
        if r.status_code >= 400:
            raise ProviderHTTPError(r.status_code, f"HTTP {r.status_code}: {r.text[:400]}")
        file_id = r.json()["id"]
        batch = _post("https://api.openai.com/v1/batches", {"input_file_id": file_id, "endpoint": "/v1/chat/completions",
                                                            "completion_window": "24h"}, self._auth(), self.timeout)
        return batch["id"]

    def batch_status(self, batch_id):
        """-> ("processing" | "ended" | "failed", request counts)"""
        b = _get(f"https://api.openai.com/v1/batches/{batch_id}", self._auth(), self.timeout)
        status = b.get("status")
        state = ("ended" if status == "completed" else "failed" if status in ("failed", "expired", "cancelled", "cancelling")
                 else "processing")
        return state, {**(b.get("request_counts") or {}), "status": status}

    def batch_results(self, batch_id):
        """yields (custom_id, anthropic-shaped message dict or None, error dict or None)"""
        b = _get(f"https://api.openai.com/v1/batches/{batch_id}", self._auth(), self.timeout)
        for key in ("output_file_id", "error_file_id"):
            if not b.get(key):
                continue
            text = _get_text(f"https://api.openai.com/v1/files/{b[key]}/content", self._auth(), self.timeout)
            for line in text.splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                response = row.get("response") or {}
                if row.get("error") or (response.get("status_code") or 500) >= 400:
                    yield row["custom_id"], None, {"status_code": response.get("status_code"),
                                                   "error": row.get("error") or (response.get("body") or {}).get("error")}
                else:
                    body = response["body"]
                    yield row["custom_id"], self._message(body, {"max_completion_tokens": None}).model_dump(), None


class GeminiClient(_Base):
    """generateContent with thinkingConfig (thinkingLevel, includeThoughts) and responseJsonSchema.

    Batches: batch_submit / batch_status / batch_results wrap the Gemini Batch API (JSONL file through the
    Files API resumable upload, models/<model>:batchGenerateContent, responses file); 50% of the standard rates.
    The tokens queued across a model's active batches are capped per account tier (aistudio.google.com/docs/rate-limits,
    2026-12-17; Tier 1: Neon 5M, Hydrogen 3M), so batch_submit splits its items into provider batches of at most
    BATCH_TOKENS estimated prompt tokens (a photo = PHOTO_TOKENS, Gemini's default image resolution) and returns their
    names joined by ","; a create refused with HTTP 429 (queue full) is retried every QUEUE_WAIT_SECONDS for up to
    QUEUE_WAIT_MAX. Each batch's input file is deleted once its results are read (Files API storage is capped)."""
    secret = "gemini_api_key"
    BASE = "https://generativelanguage.googleapis.com"
    BATCH_TOKENS = 1_000_000
    PHOTO_TOKENS = 1120
    QUEUE_WAIT_SECONDS, QUEUE_WAIT_MAX = 60, 6 * 3600

    def _body(self, model, max_tokens, kwargs):
        self._check(model, kwargs)
        out_cfg = kwargs.get("output_config") or {}
        contents = []
        for m in kwargs["messages"]:
            parts = []
            for b in _blocks(m["content"]):
                if b["type"] == "text":
                    parts.append({"text": b["text"]})
                elif b["type"] == "image":
                    parts.append({"inlineData": {"mimeType": b["source"]["media_type"], "data": b["source"]["data"]}})
                else:
                    raise ValueError(f"unsupported content block {b['type']}")
            contents.append({"role": "user" if m["role"] == "user" else "model", "parts": parts})
        config = {"maxOutputTokens": min(int(max_tokens), self.max_output),
                  "thinkingConfig": {"includeThoughts": True}}
        if out_cfg.get("effort"):
            config["thinkingConfig"]["thinkingLevel"] = out_cfg["effort"]
        if out_cfg.get("format"):
            config.update(responseMimeType="application/json", responseJsonSchema=out_cfg["format"]["schema"])
        body = {"contents": contents, "generationConfig": config}
        system = _system_text(kwargs.get("system"))
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        return body

    @staticmethod
    def _message(raw, model, max_output_tokens_sent):
        cand = (raw.get("candidates") or [{}])[0]
        parts = (cand.get("content") or {}).get("parts", [])
        thought = "".join(p.get("text", "") for p in parts if p.get("thought"))
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        meta = raw.get("usageMetadata") or {}
        cached = meta.get("cachedContentTokenCount") or 0
        thoughts = meta.get("thoughtsTokenCount") or 0
        finish = cand.get("finishReason") or (raw.get("promptFeedback") or {}).get("blockReason")
        stop = {"STOP": "end_turn", "MAX_TOKENS": "max_tokens", "SAFETY": "refusal", "PROHIBITED_CONTENT": "refusal",
                "BLOCKLIST": "refusal", "RECITATION": "refusal"}.get(finish, finish)
        content = ([{"type": "thinking", "thinking": thought}] if thought else []) + [{"type": "text", "text": text}]
        return _Message({
            "id": raw.get("responseId"), "type": "message", "role": "assistant", "model": raw.get("modelVersion", model),
            "content": content, "stop_reason": stop, "provider": "gemini",
            "usage": {"input_tokens": meta.get("promptTokenCount", 0) - cached, "cache_read_input_tokens": cached,
                      "output_tokens": meta.get("candidatesTokenCount", 0) + thoughts, "reasoning_tokens": thoughts,
                      "max_output_tokens_sent": max_output_tokens_sent}})

    def create(self, *, model, max_tokens, **kwargs):
        body = self._body(model, max_tokens, kwargs)
        raw = _post(f"{self.BASE}/v1beta/models/{model}:generateContent", body,
                    {"x-goog-api-key": self.key}, self.timeout)
        return self._message(raw, model, body["generationConfig"]["maxOutputTokens"])

    # ── Batch API ────────────────────────────────────────────────────────────
    def _upload(self, data, display_name):
        """Files API resumable upload (start, then upload + finalize) -> file name ("files/...")."""
        start = urllib.request.Request(
            f"{self.BASE}/upload/v1beta/files", data=json.dumps({"file": {"display_name": display_name}}).encode(),
            headers={"x-goog-api-key": self.key, "Content-Type": "application/json",
                     "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                     "X-Goog-Upload-Header-Content-Length": str(len(data)),
                     "X-Goog-Upload-Header-Content-Type": "application/jsonl"})
        try:
            with urllib.request.urlopen(start, timeout=self.timeout) as response:
                url = response.headers.get("X-Goog-Upload-URL")
            if not url:
                raise ProviderHTTPError(None, "Files API: no upload URL returned")
            put = urllib.request.Request(url, data=data, headers={
                "Content-Length": str(len(data)), "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize"})
            with urllib.request.urlopen(put, timeout=self.timeout) as response:
                return json.loads(response.read())["file"]["name"]
        except urllib.error.HTTPError as exc:
            raise ProviderHTTPError(exc.code, f"HTTP {exc.code}: {exc.read()[:400].decode(errors='replace')}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ProviderHTTPError(None, f"transport: {type(exc).__name__}") from None

    @classmethod
    def _tokens(cls, body):
        """Rough prompt size: photos at PHOTO_TOKENS, text at 3 characters per token."""
        n = sum(cls.PHOTO_TOKENS if "inlineData" in part else len(part.get("text", "")) // 3
                for c in body["contents"] for part in c["parts"])
        return n + len(json.dumps(body.get("systemInstruction") or {})) // 3 \
            + len(json.dumps(body["generationConfig"].get("responseJsonSchema") or {})) // 3

    def batch_submit(self, items):
        """items: [(custom_id, create() kwargs incl. model and max_tokens)] -> batch names ("batches/...,...")."""
        groups, lines, size = [], [], 0
        for custom_id, kw in items:
            kw = dict(kw)
            model = kw.pop("model")
            if model != self.model:
                raise ValueError(f"client serves {self.model}, batch item asked for {model}")
            body = self._body(model, kw.pop("max_tokens"), kw)
            n = self._tokens(body)
            if lines and size + n > self.BATCH_TOKENS:
                groups.append(lines)
                lines, size = [], 0
            lines.append(json.dumps({"key": custom_id, "request": body}))
            size += n
        if lines:
            groups.append(lines)
        return ",".join(self._submit_one(g) for g in groups)

    def _submit_one(self, lines):
        data = ("\n".join(lines) + "\n").encode()
        name = f"bm-{self.model}-{len(lines)}"
        file_name = self._upload(data, name)
        waited = 0
        while True:
            try:
                raw = _post(f"{self.BASE}/v1beta/models/{self.model}:batchGenerateContent",
                            {"batch": {"display_name": name, "input_config": {"file_name": file_name}}},
                            {"x-goog-api-key": self.key}, self.timeout)
                return raw.get("name") or (raw.get("metadata") or {}).get("name")
            except ProviderHTTPError as exc:
                if exc.status_code != 429 or "billing" in str(exc) or waited >= self.QUEUE_WAIT_MAX:
                    raise
                print(f"{time.strftime('%F %T')} {self.model}: batch queue full (HTTP 429); retrying in "
                      f"{self.QUEUE_WAIT_SECONDS} s", flush=True)
                time.sleep(self.QUEUE_WAIT_SECONDS)
                waited += self.QUEUE_WAIT_SECONDS

    @staticmethod
    def _batch_fields(b):
        """The batch resource as returned (a Batch, or an operation with it in metadata / response): state, stats,
        responses file."""
        layers = [b, b.get("metadata") or {}, b.get("response") or {}]
        state = next((x["state"] for x in layers if x.get("state")), "")
        stats = next((x["batchStats"] for x in layers if x.get("batchStats")), {})
        out = None
        for x in layers:
            out = out or (x.get("dest") or {}).get("fileName") or (x.get("output") or {}).get("responsesFile") \
                or x.get("responsesFile")
        return state, stats, out

    def _one_status(self, name):
        b = _get(f"{self.BASE}/v1beta/{name}", {"x-goog-api-key": self.key}, self.timeout)
        state, stats, _ = self._batch_fields(b)
        short = state.split("_STATE_")[-1]
        return ("ended" if short == "SUCCEEDED" else "failed" if short in ("FAILED", "CANCELLED", "EXPIRED")
                else "processing"), stats, state

    def batch_status(self, batch_id):
        """-> ("processing" | "ended" | "failed", request counts): processing while any part is, ended when at least
        one part succeeded (the requests of failed parts come back without a result and are retried)."""
        parts = [self._one_status(name) for name in batch_id.split(",")]
        states = [s for s, _, _ in parts]
        status = "processing" if "processing" in states else "ended" if "ended" in states else "failed"
        counts = {}
        for _, stats, _ in parts:
            for k, v in stats.items():
                counts[k] = counts.get(k, 0) + int(v)
        return status, {**counts, "status": ",".join(s for _, _, s in parts)}

    def batch_results(self, batch_id):
        """yields (custom_id, anthropic-shaped message dict or None, error dict or None)"""
        for name in batch_id.split(","):
            b = _get(f"{self.BASE}/v1beta/{name}", {"x-goog-api-key": self.key}, self.timeout)
            _, _, out = self._batch_fields(b)
            if not out:
                continue
            text = _get_text(f"{self.BASE}/download/v1beta/{out}:download?alt=media", {"x-goog-api-key": self.key},
                             self.timeout)
            for line in text.splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("error") or not row.get("response"):
                    err = row.get("error") or row.get("status") or {}
                    yield row.get("key"), None, {"status_code": err.get("code"), "error": {
                        "type": err.get("status", "error"), "message": err.get("message")}}
                else:
                    yield row.get("key"), self._message(row["response"], self.model, None).model_dump(), None
            self._delete_input(b)

    def _delete_input(self, b):
        """Delete a finished batch's input file (best effort; files also expire after 48 hours)."""
        layers = [b, b.get("metadata") or {}]
        f = next((x.get(k, {}).get("fileName") for x in layers for k in ("inputConfig", "input_config")
                  if (x.get(k) or {}).get("fileName")), None)
        if not f:
            return
        try:
            urllib.request.urlopen(urllib.request.Request(f"{self.BASE}/v1beta/{f}", method="DELETE",
                                                          headers={"x-goog-api-key": self.key}), timeout=60).read()
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass


def make_client(provider, model, max_output):
    if provider == "openai":
        return OpenAIClient(model, max_output=max_output)
    if provider == "gemini":
        return GeminiClient(model, max_output=max_output)
    raise ValueError(f"no client for provider {provider!r}")
