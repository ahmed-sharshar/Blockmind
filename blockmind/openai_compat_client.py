"""Anthropic-shaped client for a local OpenAI-compatible server (vLLM), for open models.

The Level 1 and Level 2 runners call ``client.messages.create(...)`` with Anthropic
arguments and read ``response.model_dump(mode="json")``. This adapter translates
exactly those arguments, so the frozen runners, prompts, schemas and scorers run
unchanged on an open model:

  system (str or text blocks)          -> one system message
  user content: image base64 blocks    -> image_url data URLs, same order as given
  output_config.format json_schema     -> response_format json_schema (server-side
                                          constrained decoding, like the provider's)
  temperature, max_tokens              -> same values; seed 0 on greedy requests only
  thinking {"type": "disabled"}        -> nothing (non-thinking checkpoint)

Anything else (thinking on, unknown arguments, another model name) is refused
rather than silently dropped. Errors carry ``status_code`` (None for transport
failures) so the runners' retry/stop rules apply unchanged. Stdlib only.

Two per-model settings, both recorded in the run's engine config:
  request_extra        server-side template switches, e.g. {"chat_template_kwargs":
                       {"enable_thinking": false}} for checkpoints that otherwise reason
  reasoning_allowance  only for checkpoints that always reason (GLM-4.1V-Thinking): the
                       server gets max_tokens + allowance, a reasoning parser keeps the
                       reasoning out of the answer, and the JSON grammar applies after it.
                       usage.output_tokens is capped at the answer budget (the runners'
                       cost guard assumes it); usage.total_completion_tokens is the true
                       count including reasoning, and reasoning_text is kept in the ledger.
  thinking             the model's own thinking mode, used when a runner sends thinking on
                       (Level 2 thinking phase). Keys: request_extra (template switch, e.g.
                       enable_thinking true), sampling (the checkpoint's recommended values;
                       thinking requests carry no temperature), allowance (reasoning tokens
                       added to the runner's answer budget, which replaces its budget_tokens),
                       system_prefix (a thinking system prompt placed before ours), and parser:
                       "server" (vLLM reasoning parser; the JSON grammar applies after the
                       reasoning) or "client" (no server parser exists for this model): step 1
                       generates the reasoning and stops at `close`; step 2 resends the request with
                       that reasoning prefilled as the assistant turn and the JSON grammar on, so the
                       answer is constrained after the reasoning exactly as with a server parser.
                       The reasoning is returned as a thinking block, as the provider does.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

FINISH_TO_STOP = {"stop": "end_turn", "length": "max_tokens"}


SAMPLING_KEYS = {"temperature", "top_p", "top_k", "min_p", "presence_penalty", "repetition_penalty"}


def extract_json_object(text):
    """For unconstrained answers: strip code fences; else the span from the first { to the last }."""
    stripped = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", stripped, flags=re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    if stripped.startswith("{"):
        return stripped
    start, end = stripped.find("{"), stripped.rfind("}")
    return stripped[start:end + 1] if 0 <= start < end else stripped


class ProviderError(Exception):
    """Local server error; the message never contains the request body."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class _Response:
    def __init__(self, raw):
        self._raw = raw

    def model_dump(self, mode="json"):
        return json.loads(json.dumps(self._raw))


def _text_of(system):
    if isinstance(system, str):
        return system
    if all(isinstance(b, dict) and b.get("type") == "text" for b in system):
        return "".join(b["text"] for b in system)
    raise ValueError("system must be a string or text blocks")


def to_openai_messages(system, messages):
    """Anthropic system + messages -> OpenAI chat messages (block order preserved)."""
    out = [{"role": "system", "content": _text_of(system)}] if system else []
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            out.append({"role": message["role"], "content": content})
            continue
        parts = []
        for block in content:
            if block["type"] == "text":
                parts.append({"type": "text", "text": block["text"]})
            elif block["type"] == "image" and block["source"]["type"] == "base64":
                source = block["source"]
                parts.append({"type": "image_url",
                              "image_url": {"url": f"data:{source['media_type']};base64,{source['data']}"}})
            else:
                raise ValueError(f"unsupported content block {block['type']}")
        out.append({"role": message["role"], "content": parts})
    return out


class LocalVLMClient:
    """``client.messages.create`` for one model served by a vLLM OpenAI-compatible server."""

    EXTRA_KEYS = {"chat_template_kwargs"}

    def __init__(self, base_url, model, *, seed=0, timeout=600.0, request_extra=None, reasoning_allowance=0,
                 thinking=None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.seed = seed
        self.timeout = timeout
        self.request_extra = dict(request_extra or {})
        if set(self.request_extra) - self.EXTRA_KEYS:
            raise ValueError(f"unsupported request_extra keys {sorted(set(self.request_extra) - self.EXTRA_KEYS)}")
        self.reasoning_allowance = int(reasoning_allowance)
        self.thinking = dict(thinking) if thinking else None
        if self.thinking:
            bad = set(self.thinking.get("request_extra", {})) - self.EXTRA_KEYS
            bad |= set(self.thinking.get("sampling", {})) - SAMPLING_KEYS
            if bad or self.thinking.get("parser") not in ("server", "client") or int(self.thinking.get("allowance", 0)) <= 0:
                raise ValueError(f"invalid thinking config (unsupported keys {sorted(bad)}, parser, or allowance)")
        self.messages = self

    def _call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base_url + path, data=data, method=method,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"server returned HTTP {exc.code}", exc.code) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ProviderError(f"transport failure: {type(exc).__name__}", None) from None

    def served_models(self):
        return [m["id"] for m in self._call("GET", "/v1/models")["data"]]

    def server_version(self):
        return self._call("GET", "/version").get("version")

    def create(self, *, model, system, messages, max_tokens, temperature=None, thinking=None,
               output_config=None, **unsupported):
        if unsupported:
            raise TypeError(f"unsupported arguments for the local client: {sorted(unsupported)}")
        if model != self.model:
            raise ValueError(f"client serves {self.model}, request asked for {model}")
        think_on = thinking is not None and thinking.get("type") != "disabled"
        if think_on and not self.thinking:
            raise ValueError("thinking requests need a thinking mode configured for this model")
        if think_on:
            if thinking.get("type") != "enabled" or temperature is not None:
                raise ValueError("thinking requests are expected as a fixed budget without temperature")
            answer_budget = max_tokens - int(thinking["budget_tokens"])
            cfg = self.thinking
            if cfg.get("system_prefix"):
                system = cfg["system_prefix"] + "\n\n" + _text_of(system)
            body = {"model": model, "messages": to_openai_messages(system, messages),
                    "max_tokens": answer_budget + int(cfg["allowance"]), "seed": self.seed,
                    **cfg.get("request_extra", {}), **cfg.get("sampling", {})}
        else:
            body = {"model": model, "messages": to_openai_messages(system, messages),
                    "max_tokens": max_tokens + self.reasoning_allowance, "seed": self.seed, **self.request_extra}
            if temperature is not None:
                body["temperature"] = temperature
        if body.get("temperature", 0) != 0:
            # sampled requests (repeats, thinking samples) must differ from each other, as with
            # the provider; a fixed seed would make every repeat identical
            body.pop("seed", None)
        client_split = think_on and self.thinking["parser"] == "client"
        fmt = (output_config or {}).get("format")
        if fmt is not None:
            if fmt.get("type") != "json_schema":
                raise ValueError("only json_schema output formats are supported")
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "answer", "schema": fmt["schema"], "strict": True}}
        if set(output_config or {}) - {"format"}:
            raise ValueError(f"unsupported output_config keys: {sorted(set(output_config) - {'format'})}")
        if client_split:
            return self._two_step(body, answer_budget)
        raw = self._call("POST", "/v1/chat/completions", body)
        choice = raw["choices"][0]
        usage = raw.get("usage") or {}
        completion = usage.get("completion_tokens", 0)
        message = choice["message"]
        reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
        if think_on:
            answer = message.get("content") or ""
            if choice.get("finish_reason") == "length" and not reasoning:
                # cut off before the reasoning closed: some parsers return it as content
                reasoning, answer = answer, ""
            repaired = False
            if not answer.strip() and reasoning and choice.get("finish_reason") == "stop" and fmt is not None:
                # The model stopped inside its reasoning (wrote the answer there, never closed the
                # think block), so the grammar never started. Close the reasoning and ask for the
                # answer under the grammar, as the two-step path does.
                open_, close = self.thinking.get("open", "<think>"), self.thinking.get("close", "</think>")
                second = dict(body)
                second["messages"] = body["messages"] + [{"role": "assistant",
                                                          "content": f"{open_}\n{reasoning}\n{close}\n\n"}]
                second.update(max_tokens=answer_budget, add_generation_prompt=False, continue_final_message=True)
                # thinking off for the continuation: with it on, the server's reasoning parser starts
                # in its reasoning state (it does not see the prefilled close tag) and files the
                # answer under reasoning, leaving content empty
                if "chat_template_kwargs" in second:
                    second["chat_template_kwargs"] = {**second["chat_template_kwargs"], "enable_thinking": False}
                raw2 = self._call("POST", "/v1/chat/completions", second)
                choice = raw2["choices"][0]
                answer = (choice["message"].get("content") or choice["message"].get("reasoning_content")
                          or choice["message"].get("reasoning") or "")
                completion += (raw2.get("usage") or {}).get("completion_tokens", 0)
                repaired = True
            content = ([{"type": "thinking", "thinking": reasoning}] if reasoning else []) \
                + [{"type": "text", "text": answer}]
            return _Response({
                "id": raw["id"], "type": "message", "role": "assistant", "model": raw["model"], "content": content,
                "stop_reason": FINISH_TO_STOP.get(choice.get("finish_reason"), choice.get("finish_reason")),
                "usage": {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": completion,
                          **({"answer_after_unclosed_reasoning": True} if repaired else {})},
                "provider": "openai-compatible-local", "thinking_mode": self.thinking["parser"]})
        result = {
            "id": raw["id"], "type": "message", "role": "assistant", "model": raw["model"],
            "content": [{"type": "text", "text": choice["message"].get("content") or ""}],
            "stop_reason": FINISH_TO_STOP.get(choice.get("finish_reason"), choice.get("finish_reason")),
            "usage": {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": completion},
            "provider": "openai-compatible-local"}
        if self.reasoning_allowance:
            # completion_tokens includes the reasoning; the answer itself is short JSON
            result["usage"] = {"input_tokens": usage.get("prompt_tokens", 0),
                               "output_tokens": min(completion, max_tokens),
                               "total_completion_tokens": completion}
            result["reasoning_text"] = reasoning
        return _Response(result)

    def _two_step(self, body, answer_budget):
        """Reasoning unconstrained up to the close tag, then the answer under the JSON grammar."""
        cfg = self.thinking
        close, open_ = cfg.get("close", "</think>"), cfg.get("open", "<think>")
        first = {k: v for k, v in body.items() if k != "response_format"}
        first.update(max_tokens=body["max_tokens"] - answer_budget, stop=[close], include_stop_str_in_output=True)
        raw1 = self._call("POST", "/v1/chat/completions", first)
        c1 = raw1["choices"][0]
        text1 = c1["message"].get("content") or ""
        usage1 = raw1.get("usage") or {}
        reasoning = text1.replace(open_, "", 1).replace(close, "").strip()
        result = {"type": "message", "role": "assistant", "model": raw1["model"], "provider": "openai-compatible-local",
                  "thinking_mode": "client-two-step", "id": raw1["id"]}
        if close not in text1:
            # reasoning hit the allowance (or ended without the tag): no constrained answer was produced
            answer = "" if c1.get("finish_reason") == "length" else extract_json_object(text1)
            result.update(content=([{"type": "thinking", "thinking": reasoning}] if reasoning else [])
                          + [{"type": "text", "text": answer}],
                          stop_reason=FINISH_TO_STOP.get(c1.get("finish_reason"), c1.get("finish_reason")),
                          usage={"input_tokens": usage1.get("prompt_tokens", 0),
                                 "output_tokens": usage1.get("completion_tokens", 0)})
            return _Response(result)
        second = dict(body)
        second["messages"] = body["messages"] + [{"role": "assistant", "content": text1 + "\n"}]
        second.update(max_tokens=answer_budget, add_generation_prompt=False, continue_final_message=True)
        raw2 = self._call("POST", "/v1/chat/completions", second)
        c2 = raw2["choices"][0]
        usage2 = raw2.get("usage") or {}
        result.update(id=raw2["id"], content=[{"type": "thinking", "thinking": reasoning},
                                              {"type": "text", "text": c2["message"].get("content") or ""}],
                      stop_reason=FINISH_TO_STOP.get(c2.get("finish_reason"), c2.get("finish_reason")),
                      usage={"input_tokens": usage1.get("prompt_tokens", 0),
                             "output_tokens": usage1.get("completion_tokens", 0) + usage2.get("completion_tokens", 0)},
                      first_id=raw1["id"])
        return _Response(result)
