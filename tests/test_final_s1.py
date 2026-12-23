"""Offline tests for scripts/final_s1.py (fake backend; no GPU, no API)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_backends as B  # noqa: E402
import final_common as C  # noqa: E402
import final_s1 as S  # noqa: E402

DATA = S.Data()
TWO = next(it for it in DATA.items if DATA.second_view(it["sample_id"]))
ONE = DATA.items[0]


class OptionsAndPrompts(unittest.TestCase):
    def test_options_stable_and_cannot_tell_last(self):
        for sid in ("hp_a", "l2s_b", ONE["sample_id"]):
            for fam in ("A", "P"):
                o1, o2 = S.options(sid, fam), S.options(sid, fam)
                self.assertEqual(o1, o2)
                for f, vals in o1.items():
                    self.assertEqual(vals[-1], C.CT)
                    self.assertEqual(vals.count(C.CT), 1)
        self.assertEqual(sorted(S.options("x", "A")["material"][:-1]), sorted(C.S1_MATERIALS))
        self.assertEqual(len(S.options("x", "A")["material"]), 16)
        # the seed string is the decided one, and orders vary across points
        import random
        rng = random.Random("final-s1|x|material")
        m = list(C.S1_MATERIALS)
        rng.shuffle(m)
        self.assertEqual(S.options("x", "A")["material"], m + [C.CT])
        self.assertGreater(len({tuple(S.options(f"p{i}", "A")["material"]) for i in range(20)}), 15)

    def test_decided_wording(self):
        opts = S.options(ONE["sample_id"], "A")
        system, user, second = S.render("A", opts, False)
        self.assertEqual(system, C.S1_SYSTEM_A)
        self.assertEqual(user.split("\n"), [
            C.S1_RING_SENTENCE.format(s=""), C.S1_CATEGORY_DEFINITIONS,
            C.S1_MATERIAL_LINE.format(options=", ".join(opts["material"])),
            C.S1_REFLECTANCE_LINE.format(options=", ".join(opts["reflectance"])), C.S1_CANNOT_LINE,
            *S.JSON_LINE_A.split("\n")])
        self.assertIsNone(second)
        _, user2, second2 = S.render("A", opts, True, 4)
        self.assertIn("judge everything from the photographs.", user2)
        self.assertEqual(second2, C.S1_SECOND_PHOTO.format(n=4))
        popts = S.options(ONE["sample_id"], "P")
        system, user, _ = S.render("P", popts, False)
        self.assertEqual(system, C.S1_SYSTEM_P)
        self.assertEqual(user, C.S1_P_TEXT.format(ring=C.S1_RING_SENTENCE.format(s=""),
                                                  tm_options=", ".join(popts["thermal_mass"]),
                                                  po_options=", ".join(popts["porosity"])))
        for s in ("below 0.72", "0.72 to 1.90", "above 1.90", "about 4.2",
                  "Give your best estimate even if you are unsure.", '{"heat_capacity_estimate": <number>, '):
            self.assertIn(s, user)
        self.assertNotIn("null", user)

    def test_schemas(self):
        import jsonschema
        a = S.schema_for("A", S.options("x", "A"))
        p = S.schema_for("P", S.options("x", "P"))
        self.assertEqual(list(a["properties"]), ["material", "reflectance"])
        self.assertEqual(list(p["properties"]), ["heat_capacity_estimate", "thermal_mass", "porosity"])
        self.assertEqual(p["required"], list(p["properties"]))
        self.assertEqual(p["properties"]["heat_capacity_estimate"], {"type": "number"})     # required number
        self.assertFalse(jsonschema.Draft202012Validator(p).is_valid(
            {"heat_capacity_estimate": None, "thermal_mass": "low", "porosity": "porous"}))
        for sch in (a, p):
            jsonschema.Draft202012Validator.check_schema(sch)
            self.assertIs(sch["additionalProperties"], False)

    def test_substitutions(self):
        opts = S.options("x", "A")
        sub_text = [{"original": C.S1_CANNOT_LINE, "replacement": "If the photo does not show it, say cannot_tell."}]
        _, user, _ = S.render("A", opts, False, subs=sub_text)
        self.assertIn("If the photo does not show it, say cannot_tell.", user)
        self.assertNotIn(C.S1_CANNOT_LINE, user)
        tmpl = [{"original": "Options: {options}.", "replacement": "Choose one of: {options}."}]
        with self.assertRaises(ValueError):          # occurs twice in the A templates (material and reflectance)
            S.render("A", opts, False, subs=tmpl)
        tmpl = [{"original": "the surface inside the ring. Options: {options}.",
                 "replacement": "the ringed surface. Choose one of: {options}."}]
        _, user, _ = S.render("A", opts, False, subs=tmpl)
        self.assertIn("the ringed surface. Choose one of: " + ", ".join(opts["material"]) + ".", user)
        with self.assertRaises(ValueError):          # placeholder dropped
            S.render("A", opts, False, subs=[{"original": "Options: {options}. ", "replacement": "x"}])
        with self.assertRaises(ValueError):          # not found
            S.render("A", opts, False, subs=[{"original": "no such sentence", "replacement": "x"}])
        # rendered-form original with the ring sentence: found in the one-photo text
        sub = [{"original": "judge everything from the photograph.", "replacement": "judge from the photograph only."}]
        _, user, _ = S.render("P", S.options("x", "P"), False, subs=sub)
        self.assertIn("judge from the photograph only.", user)


class Parser(unittest.TestCase):
    P = S.schema_for("P", S.options("x", "P"))
    A = S.schema_for("A", S.options("x", "A"))

    def parse(self, text, sch=None, **kw):
        return S.parse_answer(text, sch or self.P, **kw)

    def test_numbers_and_null(self):
        ok = lambda v: '{"heat_capacity_estimate": %s, "thermal_mass": "medium", "porosity": "porous"}' % v
        for v, want in (("1.4", 1.4), ("2", 2), ("0", 0), ("1e0", 1.0), ("0.72", 0.72)):
            a, valid = self.parse(ok(v))
            self.assertTrue(valid, v)
            self.assertEqual(a["heat_capacity_estimate"], want)
        for v in ("null", "-0.5", "true", '"1.4"', "1e999", "[1]"):   # a bad value (null included): that field is invalid
            a, valid = self.parse(ok(v))
            self.assertFalse(valid, v)
            self.assertIsNone(a["heat_capacity_estimate"], v)
            self.assertEqual(a["thermal_mass"], "medium")             # other fields still parsed
        for v in ("NaN", "Infinity", "-Infinity"):                    # not JSON at all: the whole answer is invalid
            a, valid = self.parse(ok(v))
            self.assertFalse(valid, v)
            self.assertEqual(set(a.values()), {None})

    def test_keys_strict(self):
        bad = ['{"thermal_mass": "medium", "porosity": "porous"}',
               '{"heat_capacity_estimate": 1, "thermal_mass": "medium", "porosity": "porous", "x": 1}',
               '{"heat_capacity_estimate": 1, "heat_capacity_estimate": 2, "thermal_mass": "medium", "porosity": "porous"}',
               '[1, 2]', "", "medium", '```json\n{"heat_capacity_estimate": 1, "thermal_mass": "medium", "porosity": "porous"}\n```']
        for text in bad:
            a, valid = self.parse(text)
            self.assertFalse(valid, text)
            self.assertEqual(a, {"heat_capacity_estimate": None, "thermal_mass": None, "porosity": None})
        a, valid = self.parse('{"heat_capacity_estimate": 1, "thermal_mass": "Medium", "porosity": "porous"}')
        self.assertEqual((a["thermal_mass"], valid), (None, False))
        a, valid = self.parse('{"material": "plaster", "reflectance": "reflective"}', self.A)
        self.assertEqual((a["material"], valid), (None, False))   # the merged label is "plaster or drywall"
        a, valid = self.parse('{"material": "plaster or drywall", "reflectance": "reflective"}', self.A)
        self.assertTrue(valid)

    def test_free_text_and_lines(self):
        fenced = '```json\n{"heat_capacity_estimate": 1, "thermal_mass": "medium", "porosity": "porous"}\n```'
        self.assertTrue(self.parse(fenced, free=True)[1])
        self.assertTrue(self.parse('Answer: {"heat_capacity_estimate": 0.9, "thermal_mass": "cannot_tell", '
                                   '"porosity": "porous"} done', free=True)[1])
        self.assertFalse(self.parse('Answer: {"heat_capacity_estimate": null, "thermal_mass": "cannot_tell", '
                                    '"porosity": "porous"} done', free=True)[1])
        a, valid = self.parse("1.5\nmedium\nporous", mode="lines")
        self.assertEqual((a, valid), ({"heat_capacity_estimate": 1.5, "thermal_mass": "medium", "porosity": "porous"}, True))
        self.assertFalse(self.parse("1.5\nmedium", mode="lines")[1])
        self.assertFalse(self.parse("1.5\nmedium\nporous.", mode="lines")[1])
        a, valid = self.parse("porosity: porous\nheat_capacity_estimate: 0.5\nthermal_mass: cannot_tell",
                              mode="keyed_lines")
        self.assertTrue(valid)
        self.assertEqual(a["heat_capacity_estimate"], 0.5)
        self.assertFalse(self.parse("porosity: porous\nheat_capacity_estimate: null\nthermal_mass: low",
                                    mode="keyed_lines")[1])
        self.assertFalse(self.parse("porosity: porous\nporosity: porous\nthermal_mass: low", mode="keyed_lines")[1])

    def test_stray_fence_after_object(self):
        """Free text keeps an object followed by a stray fence (final_common.json_from_text);
        under a grammar the text must still be the object alone."""
        obj = '{"heat_capacity_estimate": 1.2, "thermal_mass": "medium", "porosity": "porous"}'
        for text in (obj + "\n```", "```json\n" + obj + "\n```\n```", "Answer:\n" + obj + "\n```"):
            a, valid = self.parse(text, free=True)
            self.assertTrue(valid, text)
            self.assertEqual(a["porosity"], "porous")
        self.assertFalse(self.parse(obj + "\n```")[1])
        self.assertFalse(self.parse(obj + '\n{"x": 1}', free=True)[1])         # two objects: still invalid

    def test_spaced_hyphens_joined_only(self):
        """Spaces around a hyphen between letters are removed in every mode; nothing else."""
        obj = '{"heat_capacity_estimate": 1.2, "thermal_mass": "medium", "porosity": "%s"}'
        for raw, want in (("non - porous", "non-porous"), ("semi -porous", "semi-porous"), ("non-  porous", "non-porous"),
                          ("non\t-\tporous", "non-porous"), ("non-porous", "non-porous")):
            for free in (False, True):
                a, valid = self.parse(json.dumps({"heat_capacity_estimate": 1.2, "thermal_mass": "medium",
                                                  "porosity": raw}), free=free)
                self.assertEqual((a["porosity"], valid), (want, True), raw)
        for raw in ("non porous", "Non-porous", "non-porous ", " porous", "nonporous", "non -- porous", "non_porous"):
            a, valid = self.parse(obj % raw, free=True)
            self.assertEqual((a["porosity"], valid), (None, False), raw)
        self.assertEqual(self.parse("1.5\nmedium\nsemi - porous", mode="lines")[0]["porosity"], "semi-porous")
        self.assertEqual(self.parse("porosity: non - porous\nheat_capacity_estimate: 1\nthermal_mass: low",
                                    mode="keyed_lines")[0]["porosity"], "non-porous")
        self.assertEqual(S.join_hyphens("- porosity: non - porous\n- thermal_mass: low"),
                         "- porosity: non-porous\n- thermal_mass: low")                 # list markers and lines kept
        self.assertEqual(S.join_hyphens("1.2 - 1.5, 1e-3, x -\ny"), "1.2 - 1.5, 1e-3, x -\ny")   # numbers, line breaks
        # the format ablation's free / choice modes (final_robustness.parse_answer on the joined text)
        a, valid = self.parse("heat_capacity_estimate: 1.5\nthermal_mass: medium\nporosity: non - porous", mode="free")
        self.assertEqual((a["porosity"], valid), ("non-porous", True))
        a, valid = self.parse("1.5\nmedium\nsemi - porous", mode="choice")
        self.assertEqual((a["porosity"], valid), ("semi-porous", True))
        self.assertFalse(self.parse("1.5\nmedium\nsemi porous", mode="choice")[1])


@unittest.skipUnless(S.ROBUSTNESS["paraphrase"].exists() and S.ROBUSTNESS["format"].exists(),
                     "robustness files not built")
class RobustnessVariants(unittest.TestCase):
    def test_paraphrase_changes_user_text_only(self):
        main, para = S.Variant("main", False), S.Variant("paraphrase:3", False)
        for item, cond in ((ONE, "A"), (ONE, "P"), (TWO, "A2"), (TWO, "P2")):
            a = S.build_request(DATA, item, cond, main, {"model": "m"}, "m")
            b = S.build_request(DATA, item, cond, para, {"model": "m"}, "m")
            self.assertEqual(a["system"], b["system"])
            self.assertNotEqual(a["blocks"][0]["text"], b["blocks"][0]["text"])
            self.assertEqual(a["schema"], b["schema"])                      # options and their order unchanged
            for f, prop in b["schema"]["properties"].items():
                if "enum" in prop:
                    self.assertIn(", ".join(prop["enum"]), b["blocks"][0]["text"])
            self.assertNotEqual(a["request_id"], b["request_id"])

    def test_format_cells(self):
        for fmt, tokens, grammar in (("free", 1024, False), ("json", 256, True), ("choice", 256, False)):
            v = S.Variant(f"format:{fmt}", True)
            self.assertEqual(v.label, f"format:on:{fmt}")
            r = S.build_request(DATA, ONE, "P", v, {"model": "m"}, "m")
            self.assertEqual(r["answer_tokens"], tokens)
            self.assertEqual(r["send_schema"] is not None, grammar)
            if fmt == "json":
                m = S.build_request(DATA, ONE, "P", S.Variant("main", True), {"model": "m"}, "m")
                self.assertEqual((r["system"], r["blocks"]), (m["system"], m["blocks"]))
        sch = S.schema_for("P", S.options("x", "P"))
        free = "The block looks like brick.\nheat_capacity_estimate: 1.5\nthermal_mass: medium\nporosity: porous"
        self.assertEqual(S.parse_answer(free, sch, "free"),
                         ({"heat_capacity_estimate": 1.5, "thermal_mass": "medium", "porosity": "porous"}, True))
        a, ok = S.parse_answer("0.8\ncannot_tell\nporous", sch, "choice")
        self.assertTrue(ok)
        self.assertEqual(a["heat_capacity_estimate"], 0.8)
        self.assertFalse(S.parse_answer("null\ncannot_tell\nporous", sch, "choice")[1])     # the estimate is required
        self.assertFalse(S.parse_answer("heat_capacity_estimate: null\nthermal_mass: low\nporosity: porous", sch,
                                        "free")[1])
        self.assertFalse(S.parse_answer("-1.5\nmedium\nporous", sch, "choice")[1])   # the number rule of the main run
        self.assertFalse(S.parse_answer("1.5\nmedium", sch, "choice")[1])
        self.assertFalse(S.parse_answer("1.5\nmedium\nspongy", sch, "choice")[1])


class Rotation(unittest.TestCase):
    """S1-P / S1-P2 CircularEval arm."""

    def test_rotated_lists_and_identical_rest(self):
        main = S.Variant("main", False)
        for item, cond in ((ONE, "P"), (TWO, "P2")):
            m = S.build_request(DATA, item, cond, main, {"model": "m"}, "m")
            seen = {f: [m["schema"]["properties"][f]["enum"][:-1]] for f in S.ROTATED_FIELDS}
            for r in (1, 2):
                v = S.Variant(f"rotation:{r}", False)
                self.assertEqual((v.label, v.dirname, v.sampling), (f"rotation:{r}", f"rotation_{r}", "greedy"))
                q = S.build_request(DATA, item, cond, v, {"model": "m"}, "m")
                self.assertEqual((q["experiment"], q["condition"], q["sample_id"]), (m["experiment"], cond, item["sample_id"]))
                self.assertEqual(q["system"], m["system"])
                self.assertEqual(S.canonical(q), S.canonical(m))           # same text once the option lists are masked
                self.assertEqual([b.get("sha256") for b in q["blocks"]], [b.get("sha256") for b in m["blocks"]])
                self.assertNotEqual(q["request_id"], m["request_id"])
                for f in S.ROTATED_FIELDS:
                    mv, got = m["schema"]["properties"][f]["enum"][:-1], q["schema"]["properties"][f]["enum"]
                    self.assertEqual(got, mv[r:] + mv[:r] + [C.CT])
                    self.assertIn("Options: " + ", ".join(got) + ".", q["blocks"][0]["text"])
                    seen[f].append(got[:-1])
            for f, lists in seen.items():                                  # every option in every position once
                self.assertTrue(all(len({l[i] for l in lists}) == 3 for i in range(3)), (f, lists))
            self.assertIsNone(S.build_request(DATA, item, cond, S.Variant("rotation:3", False), {"model": "m"}, "m"))
        self.assertIsNone(S.build_request(DATA, ONE, "A", S.Variant("rotation:1", False), {"model": "m"}, "m"))
        self.assertNotIn("rotation", main.record())                        # other variants' protocol hashes unchanged
        self.assertEqual(S.DEFAULTS["rotation"], (("P", "P2"), "robustness"))
        with self.assertRaises(SystemExit):
            S.parse_variant("rotation:4")

    def test_rotation_run_rows(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(answer_for)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d, variants="rotation:1,rotation:3"))
                with self.assertRaises(SystemExit):
                    S.run(args(d, variants="rotation:2", conditions="A"))
            out = Path(d) / "glm46v_flash"
            self.assertEqual(sorted(p.name for p in out.iterdir() if p.is_dir()), ["rotation_1"])   # rotation:3: nothing
            preds = S.rows(out / "rotation_1" / "predictions.jsonl")
            self.assertEqual(sorted((p["experiment"], p["condition"]) for p in preds),
                             [("S1-P", "P"), ("S1-P", "P"), ("S1-P2", "P2")])
            self.assertEqual({p["variant"] for p in preds}, {"rotation:1"})
            self.assertEqual({p["item_id"] for p in preds}, {ONE["sample_id"], TWO["sample_id"]})
            rec = json.loads((out / "rotation_1" / "run.json").read_text())
            self.assertEqual(rec["variant"]["rotation"], 1)


class Reparse(unittest.TestCase):
    def test_reparse_rebuilds_from_the_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            spaced = lambda sch: (json.dumps({"heat_capacity_estimate": 0.9, "thermal_mass": "low", "porosity": "non - porous"})
                                  if "porosity" in sch["properties"] else answer_for(sch))
            fake = FakeBackend(spaced)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d))
                out = Path(d) / "glm46v_flash" / "main"
                current = (out / "predictions.jsonl").read_text()
                # predictions written by an older parser: the spaced porosity was invalid
                old = [dict(p, answer={**p["answer"], "porosity": None}, valid=False) if p["family"] == "P" else p
                       for p in S.rows(out / "predictions.jsonl")]
                (out / "predictions.jsonl").write_text("".join(json.dumps(p) + "\n" for p in old))
                s = S.reparse_dir(out, DATA, dry_run=True)
                self.assertEqual((s["rows_changed"], s["fields_changed"]), (3, {"S1-P.porosity": 2, "S1-P2.porosity": 1}))
                self.assertFalse((out / S.REPARSE_BACKUP).exists())
                S.reparse_dir(out, DATA)
                self.assertEqual((out / "predictions.jsonl").read_text(), current)
                self.assertEqual(S.rows(out / S.REPARSE_BACKUP), old)
                self.assertEqual(json.loads((out / "run.json").read_text())["reparses"][0]["rows_changed"], 3)
                with self.assertRaises(SystemExit):                       # the backup exists
                    S.reparse_dir(out, DATA)
                (out / S.REPARSE_BACKUP).unlink()
                # a ledger request the current code would build differently is refused, nothing written
                lines = (out / "requests.jsonl").read_text().splitlines()
                row = json.loads(lines[0])
                lines[0] = json.dumps({**row, "condition": "A" if row["condition"] != "A" else "P"})
                (out / "requests.jsonl").write_text("\n".join(lines) + "\n")
                with self.assertRaises(SystemExit):
                    S.reparse_dir(out, DATA)
                self.assertFalse((out / S.REPARSE_BACKUP).exists())


class Requests(unittest.TestCase):
    def test_identity(self):
        v = S.Variant("main", False)
        r1 = S.build_request(DATA, ONE, "A", v, {"model": "m"}, "m")
        r2 = S.build_request(DATA, ONE, "A", v, {"model": "m"}, "m")
        self.assertEqual(r1["request_id"], r2["request_id"])
        self.assertNotEqual(r1["request_id"], S.build_request(DATA, ONE, "A", S.Variant("anchor:start", False),
                                                              {"model": "m"}, "m")["request_id"])
        self.assertNotEqual(r1["request_id"], S.build_request(DATA, ONE, "A", v, {"model": "n"}, "m")["request_id"])
        s1 = S.build_request(DATA, ONE, "A", S.Variant("stability:1", False), {"model": "m"}, "m")
        s2 = S.build_request(DATA, ONE, "A", S.Variant("stability:2", False), {"model": "m"}, "m")
        self.assertNotEqual(s1["request_id"], s2["request_id"])
        self.assertEqual(s1["sampling"], "default")
        self.assertEqual(r1["sampling"], "greedy")
        self.assertIsNone(S.build_request(DATA, ONE, "A2", v, {"model": "m"}, "m") if not DATA.second_view(
            ONE["sample_id"]) else None)

    def test_two_photo_request(self):
        v = S.Variant("main", False)
        r = S.build_request(DATA, TWO, "P2", v, {"model": "m"}, "m")
        sv = DATA.second_view(TWO["sample_id"])
        self.assertEqual([b["type"] for b in r["blocks"]], ["text", "image", "text", "image"])
        self.assertEqual(r["blocks"][3]["sha256"], sv["sha256"])
        self.assertEqual(r["blocks"][3]["media"], "image/jpeg")
        self.assertEqual(r["blocks"][2]["text"], C.S1_SECOND_PHOTO.format(n=sv["number"]))
        self.assertEqual(r["experiment"], "S1-P2")

    def test_no_object_name_and_same_text_everywhere(self):
        v = S.Variant("main", False)
        reqs = S.build_requests(DATA, DATA.items[:300], ("A", "P"), v, {"model": "m"}, "m")
        for cond in ("A", "P"):
            self.assertEqual(len({S.canonical(r) for r in reqs if r["condition"] == cond}), 1)
        names = {it["object_name"] for it in DATA.items[:300]}
        for r in reqs:
            text = r["system"] + r["blocks"][0]["text"]
            for n in names:
                self.assertNotIn(f'"{n}"', text)


class ExploratoryArms(unittest.TestCase):
    """object:named and material:<r> (exploratory arms added after the freeze)."""

    def test_object_named_swaps_one_sentence(self):
        main = S.build_request(DATA, ONE, "A", S.Variant("main", True), {"model": "m"}, "m")
        named = S.build_request(DATA, ONE, "A", S.Variant("object:named", True), {"model": "m"}, "m")
        old, new = main["blocks"][0]["text"], named["blocks"][0]["text"]
        self.assertEqual(new, old.replace(S.OBJECT_NOT_NAMED.format(s=""),
                                          S.OBJECT_NAMED.format(name=ONE["object_name"], s="")))
        self.assertNotEqual(old, new)
        self.assertEqual(main["system"], named["system"])
        self.assertIsNone(S.build_request(DATA, ONE, "P", S.Variant("object:named", True), {"model": "m"}, "m"))

    def test_material_given_text_only_one_request_per_label(self):
        items = DATA.items[:300]
        reqs = S.build_requests(DATA, items, tuple(S.CONDITIONS), S.Variant("material:1", True), {"model": "m"}, "m")
        labels = S.material_items(items)
        self.assertEqual(len(reqs), len(labels))
        self.assertEqual(sorted(p for r in reqs for p in r["points"]),
                         sorted(p for it in labels for p in it["points"]))
        for r in reqs:
            self.assertEqual([b["type"] for b in r["blocks"]], ["text"])
            self.assertEqual(r["experiment"], "S1-P")
            text = r["system"] + r["blocks"][0]["text"]
            self.assertNotIn("photograph does not", text)
            self.assertIn(f'named "{r["sample_id"][4:]}"', text)
        r2 = S.build_requests(DATA, items, ("P",), S.Variant("material:2", True), {"model": "m"}, "m")
        self.assertFalse({r["request_id"] for r in reqs} & {r["request_id"] for r in r2})

    def test_material_rows_expand_to_points(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(answer_for)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d, variants="material:2", ids=None, split="test", limit=40))
                out = Path(d) / "glm46v_flash" / "material_2"
                preds = S.rows(out / "predictions.jsonl")
                sent = len(fake.calls)
                self.assertLess(sent, 40)
                self.assertGreaterEqual(len(preds), 40)
                self.assertEqual({(p["variant"], p["sample"], p["experiment"]) for p in preds},
                                 {("material:given", 1, "S1-P")})
                self.assertTrue(all(not p["item_id"].startswith("mat:") for p in preds))


class FakeBackend(B.LocalBackend):
    """A LocalBackend without a server: answers from a script of texts."""

    def __init__(self, answers):
        B.Backend.__init__(self, "glm46v_flash", "s1", False, None, 4)
        self.cfg = dict(B.L1.REGISTRY["glm46v_flash"])
        self.served, self.thinking_cfg, self.always_thinks, self.can_disable = self.cfg["model"], None, False, True
        self.engine_kind, self.provider, self.gpus, self.port = "vllm", "local-vllm", [], None
        self.server, self.client, self._engine = None, None, {k: "x" for k in B.S1_ENGINE_KEYS}
        self.answers, self.calls = answers, []

    def start(self):
        return self

    def stop(self):
        return None

    def complete(self, *, system, blocks, schema=None, answer_tokens, thinking, sampling="greedy",
                 cache_prefix_blocks=None, request_id=None):
        self.calls.append((request_id, schema is not None, sampling, thinking))
        text = self.answers(schema)
        if isinstance(text, Exception):
            raise text
        return {"text": text, "reasoning": None, "stop_reason": "end_turn", "model_version": "fake/1",
                "usage": {"input_tokens": 10, "cached_input_tokens": None, "output_tokens": 5, "reasoning_tokens": None},
                "raw": {"id": "x", "model": "fake/1"}, "cost_usd": None}


def answer_for(schema):
    props = schema["properties"]
    if "material" in props:
        return json.dumps({"material": "wood", "reflectance": "non_reflective"})
    return json.dumps({"heat_capacity_estimate": 0.9, "thermal_mass": "cannot_tell", "porosity": "porous"})


def args(out, **kw):
    base = dict(model="glm46v_flash", variants="main", out_root=out, answer="auto", thinking=None, effort=None,
                max_attempts=3, split="all", subset=None, ids=",".join([ONE["sample_id"], TWO["sample_id"]]),
                ids_file=None, limit=None, conditions=None, gpus=None, port=None, workers=2, max_cost=None, batch=False)
    base.update(kw)
    return argparse.Namespace(**base)


class EndToEnd(unittest.TestCase):
    def test_run_writes_complete_predictions_and_resumes(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(answer_for)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                self.assertEqual(S.run(args(d)), [])
                out = Path(d) / "glm46v_flash" / "main"
                preds = S.rows(out / "predictions.jsonl")
                self.assertEqual(len(preds), 6)              # A, P for both points; A2, P2 for the two-photo point
                for p in preds:
                    self.assertEqual(set(p), set(C.PREDICTION_FIELDS))
                    self.assertTrue(p["valid"])
                    self.assertEqual((p["stage"], p["variant"], p["sample"], p["protocol"]), ("s1", "main", 0, C.PROTOCOL))
                    self.assertEqual(p["model"], "glm46v_flash")
                    self.assertEqual(p["model_version"], "fake/1")
                p_rows = [p for p in preds if p["condition"] == "P"]
                self.assertEqual(p_rows[0]["answer"]["heat_capacity_estimate"], 0.9)
                self.assertEqual({p["experiment"] for p in preds}, {"S1-A", "S1-P", "S1-A2", "S1-P2"})
                rec = json.loads((out / "run.json").read_text())
                for k in C.RUN_RECORD_FIELDS:
                    self.assertIn(k, rec)
                self.assertEqual(rec["model_version"], "fake/1")
                ledger = S.rows(out / "requests.jsonl")
                self.assertEqual([r["status"] for r in ledger].count("started"), 6)
                self.assertEqual([r["status"] for r in ledger].count("completed"), 6)
                # resume: nothing is sent again
                n = len(fake.calls)
                S.run(args(d))
                self.assertEqual(len(fake.calls), n)
                self.assertEqual(len(json.loads((out / "run.json").read_text())["invocations"]), 2)
                # predictions keep every earlier invocation's rows (a later, smaller selection)
                S.run(args(d, ids=ONE["sample_id"]))
                self.assertEqual(len(S.rows(out / "predictions.jsonl")), 6)

    def test_failures_and_permanent_failures(self):
        with tempfile.TemporaryDirectory() as d:
            calls = {"n": 0}

            def flaky(schema):
                calls["n"] += 1
                return B.BackendError("HTTP 400: prompt too long", status_code=400)
            fake = FakeBackend(flaky)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d, ids=ONE["sample_id"]))
            out = Path(d) / "glm46v_flash" / "main"
            preds = S.rows(out / "predictions.jsonl")
            self.assertEqual(len(preds), 2)                   # invalid request: final, scored invalid
            self.assertTrue(all(not p["valid"] and p["stop_reason"] == "request_failed:invalid_request" for p in preds))
            self.assertEqual(calls["n"], 2)                   # not retried

    def test_fatal_error_stops_and_is_not_a_prediction(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(lambda s: B.BackendError("HTTP 400: Your credit balance is too low", status_code=400))
            fake.workers = 1
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                stops = S.run(args(d))
            self.assertTrue(stops and "billing" in stops[0])
            preds = S.rows(Path(d) / "glm46v_flash" / "main" / "predictions.jsonl")
            self.assertEqual(preds, [])                       # billing failures are resent later, never scored

    def test_resume_refused_when_prompts_change(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(answer_for)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d, ids=ONE["sample_id"]))
                with mock.patch.object(S, "JSON_LINE_A", S.JSON_LINE_A + " "):
                    with self.assertRaises(SystemExit):
                        S.run(args(d, ids=ONE["sample_id"]))

    def test_stability_variant_samples(self):
        with tempfile.TemporaryDirectory() as d:
            fake = FakeBackend(answer_for)
            with mock.patch.object(B, "make_backend", lambda *a, **k: fake):
                S.run(args(d, variants="stability:1", ids=ONE["sample_id"], conditions="A"))
            self.assertEqual({c[2] for c in fake.calls}, {"default"})
            preds = S.rows(Path(d) / "glm46v_flash" / "stability_1" / "predictions.jsonl")
            self.assertEqual([p["variant"] for p in preds], ["stability:1"])

    def test_closed_cost_cap(self):
        with tempfile.TemporaryDirectory() as d:
            be = B.make_backend("gpt-6-astra", stage="s1")
            fake = mock.Mock()
            fake.create.return_value = type("M", (), {"model_dump": lambda self, mode="json": {
                "model": "gpt-6-astra-x", "stop_reason": "end_turn",
                "content": [{"type": "text", "text": '{"material": "wood", "reflectance": "reflective"}'}],
                "usage": {"input_tokens": 2000, "cache_read_input_tokens": 0, "output_tokens": 3000,
                          "reasoning_tokens": 2900}}})()
            be._client = fake
            with mock.patch.object(B, "make_backend", lambda *a, **k: be):
                stops = S.run(args(d, model="gpt-6-astra", conditions="A", max_cost=1.0, workers=1))
            # worst case per request 0.85 USD: the first fits, the second does not once 0.17 is spent
            self.assertEqual(fake.create.call_count, 1)
            self.assertTrue(stops and "cost cap" in stops[0])
            preds = S.rows(Path(d) / "gpt-6-astra" / "main" / "predictions.jsonl")
            self.assertEqual(len(preds), 1)
            self.assertEqual(preds[0]["usage"]["reasoning_tokens"], 2900)


if __name__ == "__main__":
    unittest.main()
