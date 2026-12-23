"""Offline tests for scripts/final_backends.py (stub OpenAI-compatible server, fake provider clients; no GPU, no API)."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_backends as B  # noqa: E402
import final_common as C  # noqa: E402
import open_models_stage1 as L1  # noqa: E402

IMG = NEW / "data/stage1_points/images/hp_0000daa4e8cef7dbc411.png"
IMG_SHA = "d239e0eb35bc1da417ecdba147935f313272c67a58525eee093167c6bf331e67"
SCHEMA = {"type": "object", "properties": {"material": {"type": "string", "enum": ["wood", "glass", "cannot_tell"]}},
          "required": ["material"], "additionalProperties": False}
BLOCKS = [{"type": "text", "text": "question"}, {"type": "image", "path": str(IMG), "sha256": IMG_SHA, "media": "image/png"}]


class Stub(BaseHTTPRequestHandler):
    bodies = []

    def log_message(self, *a):
        pass

    def _send(self, code, value):
        data = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"data": [{"id": self.server.served}]} if self.path == "/v1/models" else {"version": "0.32.0"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stub.bodies.append(body)
        think = (body.get("chat_template_kwargs") or {}).get("enable_thinking")
        msg = {"role": "assistant", "content": '{"material": "wood"}'}
        if think:
            msg["reasoning_content"] = "it looks like wood"
        self._send(200, {"id": "c1", "model": body["model"], "choices": [{"message": msg, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 1500, "completion_tokens": 40}})


def local(tag, stage="s1", free_text=None):
    be = B.make_backend(tag, stage=stage, free_text=free_text)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    server.served = be.served
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if stage == "s1":
        extra, allowance = L1.REGISTRY[tag].get("request_extra", {}), 0
    else:
        extra, allowance = be.cfg["nothink"], 0
    be.client = B._LocalClient(f"http://127.0.0.1:{server.server_address[1]}", be.served, request_extra=extra,
                               reasoning_allowance=allowance, thinking=be.thinking_cfg)
    return be, server


def close(server):
    server.shutdown()
    server.server_close()


class LocalBackendTests(unittest.TestCase):
    def setUp(self):
        Stub.bodies.clear()

    def test_greedy_non_thinking(self):
        be, server = local("glm46v_flash")
        out = be.complete(system="sys", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False,
                          sampling="greedy", request_id="r1")
        close(server)
        body = Stub.bodies[-1]
        self.assertEqual(body["temperature"], 0.0)
        self.assertEqual(body["seed"], 0)
        self.assertEqual(body["max_tokens"], 256)
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(body["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertTrue(body["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))
        self.assertEqual(out["text"], '{"material": "wood"}')
        self.assertEqual(out["stop_reason"], "end_turn")
        self.assertEqual(out["model_version"], "zai-org/GLM-4.6V-Flash")
        self.assertEqual(set(out["usage"]), {"input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens"})
        self.assertEqual(out["usage"]["input_tokens"], 1500)

    def test_sampling_on_uses_card_non_thinking_sampling(self):
        be, server = local("qwen36_27b_fp8")
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False, sampling="default")
        close(server)
        body = Stub.bodies[-1]
        want, _ = B.NONTHINK_SAMPLING["Qwen/Qwen3.6-27B-FP8"]
        for k, v in want.items():
            self.assertEqual(body[k], v)
        self.assertNotIn("seed", body)                       # sampled repeats must differ

    def test_thinking_configuration(self):
        be, server = local("glm46v_flash_think")
        out = be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=True, sampling="greedy")
        close(server)
        body = Stub.bodies[-1]
        self.assertEqual(body["max_tokens"], 256 + C.S1_REASONING_CAP)
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": True})
        self.assertEqual((body["temperature"], body["top_p"], body["top_k"]), (0.8, 0.6, 2))
        self.assertEqual(out["reasoning"], "it looks like wood")
        with self.assertRaises(ValueError):                  # a thinking configuration never answers without thinking
            be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False)

    def test_non_thinking_configuration_refuses_thinking(self):
        be, server = local("glm46v_flash")
        close(server)
        with self.assertRaises(ValueError):
            be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=True)

    def test_free_text_models_send_no_grammar(self):
        be, server = local("kimivl_a3b_instruct")
        self.assertTrue(be.free_text)
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False)
        close(server)
        self.assertNotIn("response_format", Stub.bodies[-1])

    def test_stage2_allowance_is_the_final_cap(self):
        for tag in ("internvl35_14b", "qwen36_27b_fp8", "glm46v_flash", "kimivl_a3b_thinking2506"):
            be = B.make_backend(tag, stage="q")
            self.assertEqual(be.thinking_cfg["allowance"], C.S2_REASONING_CAP, tag)
            self.assertEqual(be.settings_static()["reasoning_cap"], C.S2_REASONING_CAP)
        be, server = local("qwen36_27b_fp8", stage="s2")
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=60, thinking=True)
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=60, thinking=False)
        close(server)
        self.assertEqual(Stub.bodies[-2]["max_tokens"], 60 + C.S2_REASONING_CAP)
        self.assertEqual(Stub.bodies[-1]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(Stub.bodies[-1]["temperature"], 0.0)
        be2 = B.make_backend("kimivl_a3b_thinking2506", stage="s2")      # always thinks
        be2.client = object()
        with self.assertRaises(ValueError):
            be2.complete(system="s", blocks=BLOCKS, answer_tokens=60, thinking=False)

    def test_image_hash_checked(self):
        be, server = local("glm46v_flash")
        close(server)
        bad = [BLOCKS[0], {**BLOCKS[1], "sha256": "0" * 64}]
        with self.assertRaises(B.BackendError):
            be.complete(system="s", blocks=bad, schema=SCHEMA, answer_tokens=256, thinking=False)

    def test_settings_record(self):
        for tag in ("glm46v_flash", "glm46v_flash_think", "molmo2_8b", "kimivl_a3b_thinking2506"):
            s = B.make_backend(tag, stage="s1").settings_static()
            for k in ("provider", "model", "temperature", "sampling", "thinking", "reasoning_cap", "effort",
                      "image_resolution", "answer_format"):
                self.assertIn(k, s, tag)
        self.assertEqual(B.make_backend("glm46v_flash").settings_static()["temperature"]["greedy"], 0.0)
        self.assertEqual(B.make_backend("glm46v_flash_think").settings_static()["reasoning_cap"], C.S1_REASONING_CAP)

    def test_every_final_open_model_has_non_thinking_card_sampling(self):
        tags = [p.name[:-len("_all_aspects_v3")] for p in (NEW / "results/human_benchmark").glob("*_all_aspects_v3")]
        if not tags:
            self.skipTest("needs the earlier all-aspects run folders, not part of the release")
        self.assertGreaterEqual(len(tags), 16)
        for tag in tags:
            if not L1.REGISTRY[tag].get("thinking"):
                self.assertIn(L1.REGISTRY[tag]["model"], B.NONTHINK_SAMPLING, tag)


class GpuRuleTests(unittest.TestCase):
    def test_forbidden_and_allowed(self):
        if "0" not in C.FORBIDDEN_GPUS or not {"1", "3", "4", "5"} <= set(C.ALLOWED_GPUS):
            self.skipTest("the original machine's GPU rules: BM_FORBIDDEN_GPUS=0 BM_GPUS=1,2,3,4,5,6,7")
        with self.assertRaises(ValueError):
            B.check_gpus("0")
        self.assertEqual(B.check_gpus("1,3"), ["1", "3"])
        self.assertEqual(B.check_gpus("4,5"), ["4", "5"])
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d) / "gpu2"
            with mock.patch.object(C, "GPU2_LOCK", lock):
                with self.assertRaises(ValueError):
                    B.check_gpus("2")
                lock.mkdir()
                (lock / "owner").write_text("interactive\n")
                with self.assertRaises(ValueError):            # someone else holds it
                    B.check_gpus("2")
                (lock / "owner").write_text(B.POOL_OWNER + "\n")
                self.assertEqual(B.check_gpus("2"), ["2"])


class PoolRuleTests(unittest.TestCase):
    """scripts/final_pool.py: GPU choice and the shared GPU 2 lock (scratch paths only)."""

    def test_candidates_and_pick(self):
        import final_pool as P
        if sorted(C.ALLOWED_GPUS) != list("1234567"):
            self.skipTest("the original machine's GPU rules: BM_FORBIDDEN_GPUS=0 BM_GPUS=1,2,3,4,5,6,7")
        self.assertEqual(sorted(P.candidate_gpus()), ["1", "2", "3", "4", "5", "6", "7"])
        free = {g: 48000 for g in "01234567"}
        free["1"] = 20000
        job = {"gpus_needed": 2, "min_free_mb": 40000}
        self.assertEqual(P.pick(job, ["1", "2", "3", "6"], free), ["3", "6"])     # GPU 1 too full; GPU 2 last
        self.assertEqual(P.pick(job, ["1", "2", "3"], free), ["3", "2"])
        self.assertIsNone(P.pick(job, ["1", "3"], free))

    def test_gpu2_lock(self):
        import final_pool as P
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d) / "locks" / "gpu2"
            self.assertTrue(P.lock_gpu2("job_a", lock))
            self.assertEqual((lock / "owner").read_text().strip(), B.POOL_OWNER)
            self.assertFalse(P.lock_gpu2("job_b", lock))                  # atomic mkdir: one holder
            self.assertFalse(P.unlock_gpu2("job_b", lock))                # only the holder releases it
            with mock.patch.object(C, "GPU2_LOCK", lock):
                self.assertEqual(B.check_gpus("2"), ["2"])               # the backends accept GPU 2 under the lock
            self.assertTrue(P.unlock_gpu2("job_a", lock))
            self.assertFalse(lock.exists())
            lock.mkdir(parents=True)
            (lock / "owner").write_text("interactive\n")
            (lock / "session").write_text("final_job_a\n")
            self.assertFalse(P.unlock_gpu2("job_a", lock))                # someone else's lock is never removed
            self.assertTrue(lock.exists())


# ── closed models ─────────────────────────────────────────────────────────────
class _Msg:
    def __init__(self, raw):
        self.raw = raw

    def model_dump(self, mode="json"):
        return self.raw


ANTHROPIC_RAW = {"id": "msg_1", "model": "claude-sonnet-5-5-20261101", "stop_reason": "end_turn",
                 "content": [{"type": "thinking", "thinking": "summary"}, {"type": "text", "text": '{"material": "wood"}'}],
                 "usage": {"input_tokens": 100, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 0,
                           "output_tokens": 500}}


class FakeAnthropic:
    def __init__(self):
        self.calls, self.streams = [], []
        self.messages = self
        self.batches = FakeBatches()

    def create(self, **kw):
        self.calls.append(kw)
        return _Msg(ANTHROPIC_RAW)

    def stream(self, **kw):
        self.streams.append(kw)
        outer = self

        class S:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get_final_message(self):
                return _Msg(ANTHROPIC_RAW)
        return S()


class FakeBatches:
    def __init__(self):
        self.created, self.polls = [], 0
        self.fail_ids = set()

    def create(self, requests):
        self.created.append(requests)
        return type("B", (), {"id": f"batch_{len(self.created)}"})()

    def retrieve(self, bid):
        self.polls += 1
        counts = type("C", (), {"model_dump": lambda self: {}})()
        return type("B", (), {"processing_status": "ended" if self.polls % 2 == 0 else "in_progress",
                              "request_counts": counts})()

    def results(self, bid):
        reqs = self.created[int(bid.split("_")[1]) - 1]
        for r in reqs:
            if r["custom_id"] in self.fail_ids:
                res = type("R", (), {"type": "errored", "error": {"type": "overloaded"}})()
            else:
                res = type("R", (), {"type": "succeeded", "message": _Msg(ANTHROPIC_RAW)})()
            yield type("E", (), {"custom_id": r["custom_id"], "result": res})()


class ClosedBackendTests(unittest.TestCase):
    def test_sonnet55_request(self):
        be = B.make_backend("claude-sonnet-5-5", stage="s1")
        be._client = FakeAnthropic()
        out = be.complete(system="sys", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False)
        kw = be._client.streams[-1]                           # 16,640 > 16,000: streamed
        self.assertEqual(kw["max_tokens"], 256 + C.S1_REASONING_CAP)
        self.assertEqual(kw["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertEqual(kw["output_config"]["effort"], "high")
        self.assertEqual(kw["output_config"]["format"]["schema"], SCHEMA)
        self.assertNotIn("temperature", kw)
        self.assertNotIn("cache_control", kw["system"][0])
        self.assertTrue(all("cache_control" not in b for b in kw["messages"][0]["content"]))
        self.assertEqual(out["model_version"], "claude-sonnet-5-5-20261101")
        self.assertEqual(out["reasoning"], "summary")
        self.assertEqual(out["usage"], {"input_tokens": 1100, "cached_input_tokens": 1000, "output_tokens": 500,
                                        "reasoning_tokens": None})
        self.assertAlmostEqual(out["cost_usd"], (100 * 2.0 + 1000 * 0.10 + 500 * 10.0) / 1e6)

    def test_cache_prefix_and_stage2_cap(self):
        be = B.make_backend("claude-opus-5-5", stage="q")
        be._client = FakeAnthropic()
        be.complete(system="sys", blocks=BLOCKS + [{"type": "text", "text": "q2"}], schema=SCHEMA, answer_tokens=60,
                    thinking=True, cache_prefix_blocks=2)
        kw = be._client.streams[-1]
        self.assertEqual(kw["max_tokens"], 60 + C.S2_REASONING_CAP)
        self.assertEqual(kw["system"][0]["cache_control"], {"type": "ephemeral", "ttl": "1h"})
        content = kw["messages"][0]["content"]
        self.assertEqual(content[1]["cache_control"], {"type": "ephemeral", "ttl": "1h"})
        self.assertNotIn("cache_control", content[2])
        self.assertEqual(kw["output_config"]["effort"], "medium")

    def test_budget_model_thinking_off_is_greedy(self):
        be = B.make_backend("claude-sonnet-4-6", stage="s1")
        be._client = FakeAnthropic()
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False)
        kw = be._client.calls[-1]
        self.assertEqual((kw["max_tokens"], kw["temperature"], kw["thinking"]), (256, 0.0, {"type": "disabled"}))
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=False, sampling="default")
        self.assertEqual(be._client.calls[-1]["temperature"], 1.0)
        be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=256, thinking=True)
        kw = be._client.streams[-1]
        self.assertEqual(kw["thinking"], {"type": "enabled", "budget_tokens": C.S1_REASONING_CAP})
        self.assertNotIn("temperature", kw)

    def test_openai_and_gemini_requests(self):
        for model, stage, effort in (("gpt-6-astra", "s1", "medium"), ("gemini-4-argon", "q", "medium")):
            be = B.make_backend(model, stage=stage)
            fake = mock.Mock()
            fake.create.return_value = _Msg({"model": model + "-2026", "stop_reason": "end_turn", "content": [
                {"type": "text", "text": "{}"}], "usage": {"input_tokens": 10, "cache_read_input_tokens": 5,
                                                          "output_tokens": 300, "reasoning_tokens": 250}})
            be._client = fake
            out = be.complete(system="s", blocks=BLOCKS, schema=SCHEMA, answer_tokens=60, thinking=False)
            kw = fake.create.call_args.kwargs
            self.assertEqual(kw["max_tokens"], 60 + (C.S1_REASONING_CAP if stage == "s1" else C.S2_REASONING_CAP))
            self.assertEqual(kw["output_config"], {"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}})
            self.assertNotIn("temperature", kw)
            self.assertEqual(out["usage"], {"input_tokens": 15, "cached_input_tokens": 5, "output_tokens": 300,
                                            "reasoning_tokens": 250})
            s = be.settings()
            self.assertIsNone(s["temperature"]["greedy"])
            self.assertIn("provider fixed", s["sampling"]["greedy"])

    def test_errors(self):
        e = B.BackendError("HTTP 400: Your credit balance is too low", status_code=400)
        self.assertEqual((e.category, e.retryable), ("billing", False))
        e = B.BackendError("HTTP 429: insufficient_quota", status_code=429)
        self.assertEqual((e.category, e.retryable), ("billing", False))
        self.assertTrue(B.BackendError("HTTP 529", status_code=529).retryable)
        self.assertTrue(B.BackendError("transport: timeout").retryable)
        self.assertFalse(B.BackendError("HTTP 400: bad", status_code=400).retryable)
        self.assertEqual(B.BackendError("HTTP 401", status_code=401).category, "authentication")

    def test_anthropic_batch_resumable(self):
        with tempfile.TemporaryDirectory() as d:
            be = B.make_backend("claude-sonnet-5-5", stage="s1", log_dir=d)
            be._client = FakeAnthropic()
            be._client.messages.batches.fail_ids = {"r2"}
            reqs = [{"request_id": rid, "system": "s", "blocks": BLOCKS, "schema": SCHEMA, "answer_tokens": 256,
                     "thinking": True, "sampling": "greedy", "cache_prefix_blocks": None} for rid in ("r1", "r2")]
            with mock.patch.object(B, "BATCH_POLL_SECONDS", 0):
                got = dict(be.run_batch(reqs))
            self.assertEqual(got["r1"]["text"], '{"material": "wood"}')
            self.assertIn("error", got["r2"])
            self.assertAlmostEqual(got["r1"]["cost_usd"], (100 * 2.0 + 1000 * 0.10 + 500 * 10.0) / 1e6 * 0.5)
            state = json.loads((Path(d) / "batches.json").read_text())
            self.assertEqual(state["batches"]["batch_1"]["request_ids"], ["r1", "r2"])
            self.assertEqual(state["failed"], {"r2": ["batch_1"]})
            # resume: r1 is read again from batch_1 (no new submission); r2 failed there and goes into a new batch
            be._client.messages.batches.fail_ids = set()
            with mock.patch.object(B, "BATCH_POLL_SECONDS", 0):
                got = dict(be.run_batch(reqs))
            self.assertEqual(len(be._client.messages.batches.created), 2)
            self.assertEqual([r["custom_id"] for r in be._client.messages.batches.created[1]], ["r2"])
            self.assertNotIn("error", got["r1"])
            self.assertNotIn("error", got["r2"])
            params = be._client.messages.batches.created[0][0]["params"]
            self.assertEqual(params["max_tokens"], 256 + C.S1_REASONING_CAP)

    def test_gemini_batch(self):
        from blockmind import provider_clients as PC
        sent, files = {}, {}

        def upload(self, data, name):
            files["files/in1"] = data.decode()
            return "files/in1"

        def post(url, body, headers, timeout):
            sent[url] = body
            return {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_PENDING"}}

        def get(url, headers, timeout):
            return {"name": "batches/b1", "done": True, "metadata": {"state": "BATCH_STATE_SUCCEEDED",
                    "batchStats": {"requestCount": "2"}, "output": {"responsesFile": "files/out1"}}}

        def get_text(url, headers, timeout):
            self.assertIn("files/out1:download", url)
            ok = {"candidates": [{"content": {"parts": [{"text": "think", "thought": True},
                                                        {"text": '{"material": "wood"}'}]}, "finishReason": "STOP"}],
                  "usageMetadata": {"promptTokenCount": 1000, "cachedContentTokenCount": 200,
                                    "candidatesTokenCount": 20, "thoughtsTokenCount": 300},
                  "modelVersion": "gemini-4-hydrogen"}
            return (json.dumps({"key": "r1", "response": ok}) + "\n"
                    + json.dumps({"key": "r2", "error": {"code": 500, "status": "INTERNAL", "message": "x"}}) + "\n")

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(PC.GeminiClient, "_upload", upload), mock.patch.object(PC, "_post", post), \
                mock.patch.object(PC, "_get", get), mock.patch.object(PC, "_get_text", get_text), \
                mock.patch.object(PC, "SECRETS", Path(d) / "s.json"), mock.patch.object(B, "BATCH_POLL_SECONDS", 0):
            (Path(d) / "s.json").write_text('{"gemini_api_key": "k"}')
            be = B.make_backend("gemini-4-hydrogen", stage="s1", effort="high", log_dir=d)
            reqs = [{"request_id": rid, "system": "s", "blocks": BLOCKS, "schema": SCHEMA, "answer_tokens": 256,
                     "thinking": True, "sampling": "greedy", "cache_prefix_blocks": None} for rid in ("r1", "r2")]
            got = dict(be.run_batch(reqs))
            line = json.loads(files["files/in1"].splitlines()[0])
            self.assertEqual(line["key"], "r1")
            cfg = line["request"]["generationConfig"]
            self.assertEqual((cfg["thinkingConfig"]["thinkingLevel"], cfg["maxOutputTokens"]),
                             ("high", 256 + C.S1_REASONING_CAP))
            self.assertEqual(line["request"]["systemInstruction"], {"parts": [{"text": "s"}]})
            self.assertIn("inlineData", line["request"]["contents"][0]["parts"][1])
            self.assertEqual(sent[next(iter(sent))]["batch"]["input_config"], {"file_name": "files/in1"})
            self.assertEqual(got["r1"]["text"], '{"material": "wood"}')
            self.assertEqual(got["r1"]["usage"], {"input_tokens": 1000, "cached_input_tokens": 200,
                                                  "output_tokens": 320, "reasoning_tokens": 300})
            self.assertAlmostEqual(got["r1"]["cost_usd"], (800 * 1.50 + 200 * 0.075 + 320 * 7.50) / 1e6 * 0.5)
            self.assertIn("error", got["r2"])
            self.assertEqual(json.loads((Path(d) / "batches.json").read_text())["failed"], {"r2": ["batches/b1"]})

    def test_gemini_batch_split_and_queue_wait(self):
        from blockmind import provider_clients as PC
        created, posts = [], {"n": 0}

        def post(url, body, headers, timeout):
            posts["n"] += 1
            if posts["n"] == 1:
                raise PC.ProviderHTTPError(429, "HTTP 429: enqueued tokens")       # queue full once, then accepted
            created.append(body["batch"]["input_config"]["file_name"])
            return {"name": f"batches/b{len(created)}"}

        def get(url, headers, timeout):
            n = url.rsplit("/b", 1)[1]
            return {"metadata": {"state": "BATCH_STATE_SUCCEEDED", "batchStats": {"requestCount": "1"},
                                 "output": {"responsesFile": f"files/out{n}"}, "inputConfig": {"fileName": f"files/in{n}"}}}

        def get_text(url, headers, timeout):
            n = url.split("files/out", 1)[1].split(":", 1)[0]
            return json.dumps({"key": f"r{n}", "response": {"candidates": [{"content": {"parts": [{"text": "{}"}]},
                               "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 10}}}) + "\n"

        files = iter(["files/in1", "files/in2"])
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(PC.GeminiClient, "_upload", lambda self, data, name: next(files)), \
                mock.patch.object(PC.GeminiClient, "_delete_input", lambda self, b: None), \
                mock.patch.object(PC.GeminiClient, "BATCH_TOKENS", 1500), \
                mock.patch.object(PC.GeminiClient, "QUEUE_WAIT_SECONDS", 0), \
                mock.patch.object(PC, "_post", post), mock.patch.object(PC, "_get", get), \
                mock.patch.object(PC, "_get_text", get_text), mock.patch.object(PC, "SECRETS", Path(d) / "s.json"):
            (Path(d) / "s.json").write_text('{"gemini_api_key": "k"}')
            c = PC.GeminiClient("gemini-4-neon", max_output=65536)
            kw = {"model": "gemini-4-neon", "max_tokens": 100, "system": "s", "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AA=="}}]}]}
            bid = c.batch_submit([("r1", kw), ("r2", kw)])      # 1,120 tokens each: one per provider batch
            self.assertEqual((bid, created), ("batches/b1,batches/b2", ["files/in1", "files/in2"]))
            self.assertEqual(c.batch_status(bid)[0], "ended")
            self.assertEqual(sorted(k for k, raw, err in c.batch_results(bid) if raw), ["r1", "r2"])

    def test_reservation_is_worst_case(self):
        be = B.make_backend("gpt-6-astra", stage="s1")
        r = be.reservation(2000, 256, True)
        self.assertAlmostEqual(r, (2000 * 10.0 + (256 + C.S1_REASONING_CAP) * 50.0) / 1e6)
        self.assertAlmostEqual(be.reservation(2000, 256, True, batch=True), r / 2)

    def test_factory(self):
        self.assertIsInstance(B.make_backend("claude-sonnet-5-5"), B.AnthropicBackend)
        self.assertIsInstance(B.make_backend("gemini-4-argon"), B.ProviderBackend)
        self.assertIsInstance(B.make_backend("glm46v_flash"), B.LocalBackend)
        with self.assertRaises(ValueError):
            B.make_backend("glm46v_flash_think", stage="q")          # Stage 2 tags have no _think suffix
        with self.assertRaises(ValueError):
            B.make_backend("claude-sonnet-5-5", free_text=True)


if __name__ == "__main__":
    unittest.main()
