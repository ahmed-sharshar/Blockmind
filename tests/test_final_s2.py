"""Offline tests of scripts/final_s2.py (Stage 2 final protocol): request wording, option orders, memory controls,
oracle notes, and end-to-end runs through the frozen runner with a fake client, then export.

  $PY -m unittest tests.test_final_s2 -v
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import final_common as F  # noqa: E402
import final_robustness as FR  # noqa: E402
import final_s2 as S  # noqa: E402
from blockmind.level2 import dataset as dataset_mod, prompts, runner, spec  # noqa: E402

NS = spec.NOT_SURE
S.KEYS_STRICT = False      # key freshness (keys rebuilt from stage2_frames) is check()'s job, not these tests
OPEN = "minicpmv47_35b_a3b_fp8"
CLOSED = "claude-sonnet-5-5"
EP = "scene_004_1LXtFkjw3qL_O162"      # every family, memory items, painted markers
EP2 = "scene_015_D7N2EKCX4Sj_O628"     # memory items at rounds 1 and 2; a marker that fails the identity gate


def answer_for(schema):
    """A legal answer for an answer schema (first option that is not not_sure / nothing / none)."""
    if "anyOf" in schema:
        return answer_for(schema["anyOf"][0])
    t = schema["type"]
    if t == "object":
        return {k: answer_for(v) for k, v in schema["properties"].items()}
    if t == "array":
        return [next(v for v in schema["items"]["enum"] if v not in (NS, "nothing", "none"))]
    return next(v for v in schema["enum"] if v != NS)


class FakeResponse:
    def __init__(self, raw):
        self._raw = raw

    def model_dump(self, mode="json"):
        return self._raw


class FakeClient:
    """Answers every question with a legal answer of its schema; writes short notes; checks the decoding settings."""

    def __init__(self, closed=False):
        self.messages, self.calls, self.closed = self, [], closed

    def create(self, **kw):
        self.calls.append(kw)
        if self.closed:
            assert kw["thinking"]["type"] == "adaptive" and "temperature" not in kw
            assert kw["max_tokens"] > S.CAP
        else:
            assert kw["thinking"] == {"type": "enabled", "budget_tokens": S.CAP} and "temperature" not in kw
            assert kw["max_tokens"] > S.CAP
        fmt = (kw.get("output_config") or {}).get("format")
        if fmt is None:
            text = "Marker 1: plaster wall, painted, matte, under the roof. OPENING: glass door, open."
        else:
            sch = fmt["schema"]
            if set(sch["properties"]) == set(prompts.SECTIONS.values()):
                last = kw["messages"][0]["content"][-1]["text"]
                section = last.split('"')[1]
                fam = next(f for f, s_ in prompts.SECTIONS.items() if s_ == section)
                text = json.dumps({s_: (answer_for(sch["properties"][s_]) if s_ == section else None)
                                   for s_ in sch["properties"]})
                assert fam
            else:
                text = json.dumps(answer_for(sch))
        return FakeResponse({"id": f"fake-{len(self.calls)}", "model": kw["model"], "stop_reason": "end_turn",
                             "content": [{"type": "thinking", "thinking": "reasoning"}, {"type": "text", "text": text}],
                             "usage": {"input_tokens": 1000, "output_tokens": 50, "cached_input_tokens": 600,
                                       "reasoning_tokens": 40}})


def build(vid, settings_model=OPEN, eids=(EP,), phases=None, notes=None, effort=None, paraphrases=None,
          shared_schema=False):
    settings, _ = S.model_settings(settings_model, effort, shared_schema)
    S.apply_settings(settings)
    v = S.parse_variant(vid)
    ctx = S.make_context(vid, notes=notes, paraphrases=paraphrases)
    with S.applied(vid, ctx, free=settings["free_text"]):
        ds, reqs = S.variant_requests(vid, list(eids), phases or v["phases"], placeholder="(test note)")
        items = {r["item_id"]: r for r in ds["items"]}
        for r in reqs:
            S.assert_request(r, v, settings, items.get(r["item_id"]), ctx)
    return ds, reqs, settings


class WordingTests(unittest.TestCase):
    def test_final_wording_and_enums(self):
        ds, reqs, _ = build("final")
        texts = {r["key"]: S.request_text(r) for r in reqs}
        for r in reqs:
            t = texts[r["key"]]
            self.assertNotIn("paint or thin coating", t)
            self.assertIsNone(S.PAINT_RE.search(t + json.dumps(r["schema"])))
            self.assertIsNone(S.IMAGES_ONE_RE.search(t))     # no "Images 1 to 1", no "Images 7)"
        p = next(r for r in reqs if r["family"] == "P_surface")
        t = texts[p["key"]]
        self.assertIn(F.S2_PAINT_SENTENCE, t)
        self.assertIn(F.S2_REFLECTANCE_QUESTION, t)
        self.assertIn("material underneath. " + F.S2_FINISH_PRECEDENCE + " Options:", t)
        self.assertEqual(p["schema"]["properties"]["reference_entry"]["enum"], list(F.FINAL_ENTRIES) + ["other", NS])
        m = next(r for r in reqs if r["family"] == "M_recall")
        self.assertIn(F.S2_PAINT_SENTENCE_RECALL, texts[m["key"]])
        self.assertNotIn("finish question", texts[m["key"]])
        o = next(r for r in reqs if r["family"] == "P_opening")
        self.assertIn(F.OPENING_NA, o["schema"]["properties"]["width"]["enum"])
        self.assertIn(F.OPENING_NA, o["schema"]["properties"]["see_through"]["enum"])
        self.assertEqual(o["schema"]["properties"]["width"]["enum"][-1], NS)
        self.assertIn("Report the observed state. " + F.DOOR_STATE_SENTENCE + " Options:", texts[o["key"]])
        d = next(r for r in reqs if r["family"] == "D_same_type")
        self.assertIn("Material types: " + F.TYPE_LIST_TEXT + ". Options:", texts[d["key"]])
        note = next(r for r in reqs if r["family"] == "note")
        self.assertIn(F.NOTE_APPEARANCE_FINAL, texts[note["key"]])
        self.assertIn(S.V5.NOTE_SYSTEM_SENTENCE, note["system"])
        self.assertNotIn("paint or thin coating", note["system"])

    def test_memory_headers_image_1(self):
        _, reqs, _ = build("final", eids=(EP2,))
        r2 = [r for r in reqs if r["round"] == 2 and r["condition"] in ("M_note", "M_oracle", "M_oracle_plain")]
        self.assertTrue(r2)
        for r in r2:
            t = S.request_text(r)
            self.assertTrue("written by you after Image 1:" in t or "Accurate notes about Image 1:" in t, t[:400])
        r1 = [r for r in reqs if r["round"] == 1 and r["condition"] == "M_full"]
        self.assertTrue(r1)
        for r in r1:
            self.assertIn("You have walked through Image 1 so far;", S.request_text(r))

    def test_blind_forced_choice(self):
        _, reqs, _ = build("final_blind")
        for r in reqs:
            t = S.request_text(r)
            self.assertNotIn(NS, t + json.dumps(r["schema"]))
            self.assertFalse([b for b in r["blocks"] if b["type"] == "image"])
        p = next(r for r in reqs if r["family"] == "P_surface")
        self.assertIn(F.S2_REFLECTANCE_QUESTION, S.request_text(p))
        self.assertIn('or "other" if none matches. ' + F.S2_PAINT_SENTENCE, S.request_text(p))

    def test_free_notes(self):
        _, reqs, _ = build("final_free")
        notes = [r for r in reqs if r["family"] == "note"]
        self.assertTrue(notes and all(S.V5.FREE_NOTE_REQUEST in S.request_text(r) for r in notes))
        self.assertFalse([r for r in reqs if r["phase"] != "memory"])

    def test_closed_request_settings(self):
        for shared in (False, True):
            _, reqs, settings = build("final", settings_model=CLOSED, effort="high", phases=("vision", "memory"),
                                      shared_schema=shared)
            for r in reqs:
                budget = spec.NOTE_MAX_TOKENS if r["family"] == "note" else spec.MAX_TOKENS[r["family"]]
                self.assertEqual(r["max_tokens"], S.CAP + budget)
                self.assertEqual(r["thinking_budget"], "adaptive:high")
                if r["family"] != "note":
                    self.assertEqual(set(r["schema"]["properties"]) == set(prompts.SECTIONS.values()), shared)
        runner.SHARED_SCHEMA = False

    def test_kimi_format_line(self):
        _, reqs, settings = build("final", settings_model="kimivl_a3b_thinking2506", phases=("vision",))
        self.assertTrue(settings["free_text"])
        for r in reqs:
            line = S.V5.format_line(S.family_schema(r))
            self.assertTrue(S.request_text(r).endswith("\n" + line))


class OrderAndControlTests(unittest.TestCase):
    def test_rotation(self):
        ds = S.load_dataset()
        item = next(i for i in ds["items"] if i["family"] == "P_opening" and i["episode_id"] == EP)
        base, r1 = S.option_orders(item), S.option_orders(item, 1)
        for (canon, p0), (_, p1) in zip(base, r1):
            self.assertEqual(p0[-1] == NS, NS in canon)
            if len(canon) in S.ROTATABLE_SIZES:
                m0 = [x for x in p0 if x != NS]
                self.assertEqual([x for x in p1 if x != NS], m0[1:] + m0[:1])
            else:
                self.assertEqual(p0, p1)            # blocking (8 options) keeps its order
        d = next(i for i in ds["items"] if i["family"] == "D_same_type")
        self.assertTrue(S.rotation_applies(d, 1) and not S.rotation_applies(d, 2))
        _, reqs, _ = build("rotation:2")
        self.assertEqual({r["family"] for r in reqs}, {"P_opening", "C_heating"})

    def test_memory_controls(self):
        _, photo, _ = build("memory:current_photo_only")
        S._check_control("current_photo_only", photo)
        self.assertEqual({r["family"] for r in photo}, {"M_recall", "M_applyA", "M_applyD"})
        for r in photo:
            self.assertEqual(len([b for b in r["blocks"] if b["type"] == "image"]), 1)
            self.assertNotIn("<<<", S.request_text(r))
        notes = {EP: {k: f"note after {k}" for k in range(1, 13)}}
        _, only, _ = build("memory:notes_only", notes=notes)
        S._check_control("notes_only", only)
        self.assertNotIn("M_applyD", {r["family"] for r in only})
        for r in only:
            self.assertFalse([b for b in r["blocks"] if b["type"] == "image"])
            self.assertIn(f"note after {r['round'] - 1}", S.request_text(r))
        _, inv, _ = build("memory:invariance")
        S._check_control("invariance", inv)
        self.assertTrue(inv and min(r["round"] for r in inv) >= 3)

    def test_stability_same_texts_new_ids(self):
        _, main, _ = build("final", phases=("vision", "memory"))
        _, stab, _ = build("stability:2")
        main = {r["key"]: r for r in main}
        self.assertTrue(stab)
        for r in stab:
            self.assertIn(r["family"], S.SINGLE_ANSWER + spec.MEMORY_FAMILIES + ("note",))
            self.assertEqual(r["blocks"], main[r["key"]]["blocks"])
            self.assertNotEqual(r["request_id"], main[r["key"]]["request_id"])

    def test_paraphrase_substitution(self):
        table = FR.paraphrases_json()                      # what agent robustness writes to paraphrases.json
        _, reqs, _ = build("paraphrase:2", phases=("vision",), paraphrases=table)
        for r in reqs:
            tid = FR.s2_template_of(next(i for i in S.load_dataset()["items"] if i["item_id"] == r["item_id"]))
            t = S.request_text(r)
            for sub in table[tid]["paraphrases"][1]["substitutions"]:
                self.assertIn(sub["replacement"], t)
        _, main, _ = build("final", phases=("vision",))
        self.assertEqual(reqs[0]["system"], main[0]["system"])          # system text unchanged (scope: user text)
        _, mem, _ = build("paraphrase_memory:1", paraphrases=table)
        self.assertEqual({r["condition"] for r in mem}, {"M0", "M_note", "note"})
        bad = {tid: {**t, "paraphrases": [{"id": "p1", "substitutions": [{"original": "Nowhere in any request.",
                                                                          "replacement": "x"}]}]}
               for tid, t in table.items()}
        with self.assertRaises(ValueError):
            build("paraphrase:1", phases=("vision",), paraphrases=bad)

    def test_alt_marker_frames(self):
        try:
            S.load_alt_frames(S.ALT_MARKER)
        except (FileNotFoundError, ValueError) as e:
            self.skipTest(f"alternative-marker frames not (re)built from stage2_frames: {e}")
        _, reqs, _ = build("marker:alt", phases=("vision",))
        alt = S.load_alt_frames(S.ALT_MARKER)[EP]
        self.assertIn("Numbered blue markers", reqs[0]["system"])
        for r in reqs:
            imgs = [b for b in r["blocks"] if b["type"] == "image"]
            self.assertEqual([(Path(b["path"]), b["sha256"]) for b in imgs], [alt[k] for k in range(1, 13)])

    def test_facts_in_text(self):
        _, reqs, _ = build("facts_in_text")
        self.assertEqual({r["family"] for r in reqs}, {"A_exposure"})
        self.assertEqual({r["sample"] for r in reqs}, {1, 2, 3})
        t = S.request_text(reqs[0])
        self.assertIn(FR.FACTS_HEADER + "\n<<<\n", t)
        texts = [b["text"] for b in reqs[0]["blocks"] if b["type"] == "text"]
        self.assertTrue(texts[-2].startswith(FR.FACTS_HEADER) and texts[-1].startswith("Scenario definitions"))
        self.assertRegex(t, r"OPENING \(Images? [^)]*\): door; width: ")


class FramesAndConventionTests(unittest.TestCase):
    def test_painted_wall_convention(self):
        for vid in ("final", "final_blind"):
            _, reqs, _ = build(vid, phases=("vision", "memory") if vid == "final" else ("blind",))
            seen = set()
            for r in reqs:
                t = S.request_text(r)
                if r["family"] in S.CONVENTION_AFTER:
                    seen.add(r["family"])
                    self.assertIn(S.CONVENTION_AFTER[r["family"]] + " " + F.PAINTED_WALL_CONVENTION, t)
                    self.assertEqual(t.count(F.PAINTED_WALL_CONVENTION), 1)
                else:
                    self.assertNotIn(F.PAINTED_WALL_CONVENTION, t)
            self.assertEqual(seen, {"D_same_type", "C_heating"} | ({"M_applyD"} if vid == "final" else set()))

    def test_stage2_frames(self):
        self.assertEqual(S.DATASET, F.S2_FRAMES)
        fm = S.load_dataset()["manifest"]["final_frames"]
        dropped = {(c["episode_id"], c["frame"]) for c in fm["changed_frames"]}
        self.assertEqual(dropped, set(S.frame_flags(S.load_dataset(F.S2_RING))))
        _, reqs, _ = build("final", eids=("scene_030_VzqfbhrpDEA_O1301", "scene_002_1LXtFkjw3qL_O107",
                                          "scene_001_1LXtFkjw3qL_O103"), phases=("vision",))
        t = {r["key"]: S.request_text(r) for r in reqs}
        o30 = next(k for k in t if k.startswith("vision|P_opening:scene_030"))
        self.assertIn("opening marked OPENING (shown in Image 1).", t[o30])
        o02 = next(k for k in t if k.startswith("vision|P_opening:scene_002"))
        self.assertIn("opening marked OPENING (shown in Image 12).", t[o02])
        self.assertFalse([k for k in t if "P_opening:scene_001" in k])        # no frame marks its OPENING any more
        a30 = [v for k, v in t.items() if "A_exposure:scene_030" in k]
        self.assertTrue(a30 and all("OPENING in Image 2" not in x and "marked in Image 2" not in x for x in a30))
        self.assertTrue(any("OPENING in Image 1" in x for x in a30) and any("marked in Image 1" in x for x in a30))
        self.assertTrue(all("The arrow marks" not in x for x in a30))
        new_sha = {f["index"]: f["sha256"] for f in S.load_dataset()["episodes"]["scene_030_VzqfbhrpDEA_O1301"]["frames"]}
        old_sha = {f["index"]: f["sha256"] for f in S.load_dataset(F.S2_RING)["episodes"]["scene_030_VzqfbhrpDEA_O1301"]["frames"]}
        self.assertNotEqual(new_sha[2], old_sha[2])
        r = next(r for r in reqs if r["episode_id"] == "scene_030_VzqfbhrpDEA_O1301")
        self.assertEqual([b["sha256"] for b in r["blocks"] if b["type"] == "image"], [new_sha[k] for k in range(1, 13)])
        facts, _ = S.final_facts(S.load_dataset())
        self.assertEqual(facts["scene_002_1LXtFkjw3qL_O107"]["opening"]["frames"], [12])
        self.assertNotIn("OPENING:", S.final_oracle_note(facts["scene_002_1LXtFkjw3qL_O107"], 12))


class FactsTests(unittest.TestCase):
    def test_paint_rule_in_oracle_and_gold(self):
        ds = S.load_dataset()
        facts, _ = S.final_facts(ds)
        m = facts[EP]["markers"]["8"]            # their paint_matte on an outdoor wall
        self.assertEqual(m["annotated_entry"], "paint_matte")
        self.assertEqual((m["entry"], m["type"]), (None, "plaster_gypsum"))
        note = S.final_oracle_note(facts[EP], 12)
        self.assertIn("Marker 8 (Images 10 and 11", note)
        self.assertIn("reference entry gypsum_board or a plaster entry", note)
        self.assertNotIn("paint_matte", note)
        self.assertIn("reference entry gypsum_board or a plaster entry (plaster, gypsum board or render)", note)
        self.assertNotRegex(note, r"\([^()]*\([^()]*\)\)")      # short type names: no nested parentheses
        plain = S.final_oracle_note(facts[EP], 12, plain=True)
        self.assertNotIn("shiny", plain)
        self.assertIn("not reflective", plain)
        gold, _ = S.final_gold(ds)
        if not S.ANSWERS.exists():
            self.assertEqual(sorted(gold[f"P_surface:{EP}:8"]["gold"]["reference_entry"]), sorted(F.PAINTED_WALL_ENTRIES))
        omitted = facts["scene_015_D7N2EKCX4Sj_O628"]["omitted_markers"]
        self.assertIn("2", omitted)
        self.assertNotIn("Marker 2 (", S.final_oracle_note(facts["scene_015_D7N2EKCX4Sj_O628"], 13))

    def test_illegal_values(self):
        sch = prompts.schema("P_opening", sorted(F.FINAL_ENTRIES))
        self.assertEqual(S.illegal_values({"width": "not_applicable"}, sch), [(".width", "not_applicable")])


class LocalClientUsageTests(unittest.TestCase):
    """FinalLocalClient: cached prompt tokens and reasoning tokens are added to the usage the ledger records."""

    def _run(self, parser, responses):
        from blockmind import openai_compat_client as occ
        calls = []

        def fake_call(self_, method, path, body=None):
            calls.append((path, body))
            return responses[path].pop(0)
        saved = occ.LocalVLMClient._call
        occ.LocalVLMClient._call = fake_call
        try:
            thinking = {"sampling": {"temperature": 1.0}, "allowance": S.CAP, "parser": parser,
                        **({"open": "<think>", "close": "</think>"} if parser == "client" else {})}
            client = S.FinalLocalClient("http://x", "m", thinking=thinking)
            out = client.create(model="m", system="sys", messages=[{"role": "user", "content": "q"}],
                                max_tokens=S.CAP + 60, thinking={"type": "enabled", "budget_tokens": S.CAP},
                                output_config={"format": {"type": "json_schema", "schema": {"type": "object"}}})
        finally:
            occ.LocalVLMClient._call = saved
        return out.model_dump(), calls

    def test_server_parser(self):
        raw = {"id": "a", "model": "m", "choices": [{"finish_reason": "stop", "message": {
            "content": '{"answer": "same"}', "reasoning_content": "long reasoning"}}],
            "usage": {"prompt_tokens": 7000, "completion_tokens": 900, "prompt_tokens_details": {"cached_tokens": 6000}}}
        out, calls = self._run("server", {"/v1/chat/completions": [raw], "/tokenize": [{"count": 880}]})
        u = out["usage"]
        self.assertEqual((u["input_tokens"], u["cached_input_tokens"], u["output_tokens"], u["reasoning_tokens"]),
                         (7000, 6000, 900, 880))
        self.assertEqual(calls[0][1]["max_tokens"], S.CAP + 60)          # allowance + answer budget
        self.assertEqual(S.norm_usage(u), {"input_tokens": 7000, "cached_input_tokens": 6000, "output_tokens": 900,
                                           "reasoning_tokens": 880})

    def test_client_two_step(self):
        step1 = {"id": "a", "model": "m", "choices": [{"finish_reason": "stop", "message": {
            "content": "<think>r</think>"}}], "usage": {"prompt_tokens": 7000, "completion_tokens": 500}}
        step2 = {"id": "b", "model": "m", "choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                 "usage": {"prompt_tokens": 7500, "completion_tokens": 5}}
        out, calls = self._run("client", {"/v1/chat/completions": [step1, step2]})
        self.assertEqual(out["usage"]["reasoning_tokens"], 500)
        self.assertEqual(out["usage"]["server_calls"], 2)
        self.assertEqual(calls[0][1]["max_tokens"], S.CAP)


class EndToEndTests(unittest.TestCase):
    """The frozen runner under the final patches, with a fake client, then export."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="final_s2_test_")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_open_model_runs_and_exports(self):
        client = FakeClient()
        variants = ["final", "final_blind", "final_free", "memory:notes_only", "facts_in_text", "rotation:1"]
        problems = S.run(OPEN, variants, lambda v: [EP], out_root=self.tmp, client=client, workers=4)
        self.assertEqual(problems, [])
        model_dir = Path(self.tmp) / OPEN
        for vid in variants:
            summary = S.export_variant(model_dir, vid)
            self.assertEqual(summary["missing"], 0)
            rows = [json.loads(l) for l in (model_dir / S.variant_dir_name(vid) / "predictions.jsonl").open()]
            self.assertEqual(len(rows), summary["rows"])
            for row in rows:
                self.assertEqual(set(row), set(F.PREDICTION_FIELDS))
                self.assertEqual(row["protocol"], F.PROTOCOL)
                self.assertTrue(row["valid"], row)
                self.assertEqual(row["usage"]["cached_input_tokens"], 600)
            run_rec = json.loads((model_dir / S.variant_dir_name(vid) / "run.json").read_text())
            self.assertTrue(set(F.RUN_RECORD_FIELDS) <= set(run_rec))
            if vid == "final":
                exp = {r["experiment"] for r in rows}
                self.assertEqual(exp, {"S2-P", "S2-O", "S2-D", "S2-V", "S2-A", "S2-B", "S2-C", "S2-N", "S2-M"})
                abc = [r for r in rows if r["family"] in spec.THINKING_FAMILIES]
                self.assertEqual({r["condition"] for r in abc}, {"thinking"})
                self.assertEqual({r["sample"] for r in abc}, {0, 1, 2})
                self.assertTrue(any(r["condition"].startswith("M_note:k=") for r in rows))
                self.assertTrue(any(r["condition"].startswith("note:k=") for r in rows))
            if vid == "final_blind":
                self.assertEqual({r["experiment"] for r in rows}, {"S2-X"})
            if vid == "final_free":
                self.assertEqual({r["experiment"] for r in rows}, {"S2-F"})
            if vid == "memory:notes_only":
                self.assertEqual({r["variant"] for r in rows}, {"memory:notes_only"})
                self.assertTrue(all(r["condition"].startswith("M_notes_only:k=") for r in rows))
        # resuming a finished variant sends nothing new
        before = len(client.calls)
        S.run(OPEN, ["final_blind"], lambda v: [EP], out_root=self.tmp, client=client, workers=4)
        self.assertEqual(len(client.calls), before)

    def test_notes_only_on_a_stopped_chain(self):
        """A final-run note that comes back empty stops the chain; M_note then asks no later round, and
        memory:notes_only asks exactly M_note's rounds. An unfinished final run is still refused."""
        empty_at = 2

        class EmptyNoteClient(FakeClient):
            notes = 0

            def create(self, **kw):
                out = super().create(**kw)
                if (kw.get("output_config") or {}).get("format") is None:
                    type(self).notes += 1
                    if type(self).notes == empty_at:
                        raw = out.model_dump()
                        return FakeResponse({**raw, "stop_reason": "max_tokens",
                                             "content": [{"type": "thinking", "thinking": "long"},
                                                         {"type": "text", "text": ""}]})
                return out
        root = Path(self.tmp) / "stopped"
        ds = dataset_mod.load(S.DATASET)
        self.assertGreater(runner.note_rounds_needed(ds, {EP})[EP], empty_at)
        S.run(OPEN, ["final"], lambda v: [EP], phases_only={"memory"}, out_root=root, client=EmptyNoteClient(),
              workers=1)
        model_dir = root / OPEN
        settings, _ = S.model_settings(OPEN, None)
        notes, stopped = S.final_notes_for(model_dir, settings, [EP])
        self.assertEqual(sorted(notes[EP]), list(range(1, empty_at)))
        self.assertEqual(stopped[EP]["empty_note"], empty_at)
        S.run(OPEN, ["memory:notes_only"], lambda v: [EP], out_root=root, client=FakeClient(), workers=4)
        for vid in ("final", "memory:notes_only"):
            S.export_variant(model_dir, vid)
        rows = {vid: [json.loads(l) for l in (model_dir / S.variant_dir_name(vid) / "predictions.jsonl").open()]
                for vid in ("final", "memory:notes_only")}
        m_note = {(r["item_id"], r["condition"].split(":k=")[1]) for r in rows["final"]
                  if r["condition"].startswith("M_note:k=") and r["family"] in S.CONTROL_FAMILIES["notes_only"]
                  and int(r["condition"].split(":k=")[1]) >= S.CONTROL_MIN_ROUND["notes_only"]}
        only = {(r["item_id"], r["condition"].split(":k=")[1]) for r in rows["memory:notes_only"]}
        self.assertTrue(only)
        self.assertEqual(only, m_note)
        self.assertTrue(all(int(k) <= empty_at for _, k in only))
        run_rec = json.loads((model_dir / S.variant_dir_name("memory:notes_only") / "run.json").read_text())
        self.assertEqual(run_rec["notes_only_stopped_chains"]["chains"][EP]["empty_note"], empty_at)
        # a final run that never answered the next note is unfinished, not stopped: refused
        ledger = model_dir / "final" / "runner" / "requests.jsonl"
        kept = [l for l in ledger.read_text().splitlines() if f"note|{EP}|k=None|s=None|note={empty_at}" not in l]
        ledger.write_text("\n".join(kept) + "\n")
        with self.assertRaises(SystemExit):
            S.final_notes_for(model_dir, settings, [EP])

    def test_closed_model_vision_phase(self):
        client = FakeClient(closed=True)
        problems = S.run(CLOSED, ["final"], lambda v: [EP], phases_only={"vision"}, out_root=self.tmp, client=client,
                         effort="high", max_cost=50.0, workers=4)    # fake client: nothing is spent
        self.assertEqual(problems, [])
        summary = S.export_variant(Path(self.tmp) / CLOSED, "final")
        self.assertEqual(summary["missing"], 0)
        rows = [json.loads(l) for l in (Path(self.tmp) / CLOSED / "final" / "predictions.jsonl").open()]
        self.assertTrue(rows and all(r["valid"] for r in rows))
        self.assertEqual({r["condition"] for r in rows}, {"vision"})
        runner.SHARED_SCHEMA = False


if __name__ == "__main__":
    unittest.main()
