"""Offline tests of the final-protocol splits and answer keys (scripts/final_splits.py, scripts/final_keys.py).

Rule tests run on synthetic rows. Invariant tests run on the frozen sources (the frozen rules must reproduce the frozen
Stage 2 key) and, when they exist, on the built outputs: data/benchmark by default, or the directory in
FINAL_KEYS_ROOT (with FINAL_KEYS_SPLITS) for a test build.

  $PY -m unittest tests/test_final_keys.py -v
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import unittest

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_keys as K  # noqa: E402
import final_splits as S  # noqa: E402

ROOT = Path(os.environ.get("FINAL_KEYS_ROOT", C.DATA))
SPLITS = Path(os.environ.get("FINAL_KEYS_SPLITS", C.SPLITS))


def s1_row(sid="l2s_x", obj="wall", material=None, reasons=("coating_without_named_substrate",), eligible=False):
    return {"sample_id": sid, "human_object": obj, "object_name": obj, "material_label": material,
            "exclusion_reasons": list(reasons), "eligible_material": eligible, "eligible_reflectance": True}


def ranges_of(**vhc):
    return {e: {"vhc_range": list(r), "sr_range": [0.2, 0.3], "porosity_final": "porous", "porosity_borderline": False}
            for e, r in vhc.items()}


class Stage1Rules(unittest.TestCase):
    def test_paint_wall_and_ceiling_become_plaster_or_drywall(self):
        for obj in ("wall", "ceiling", "Wall"):
            label, ok, rule, reasons = K.s1_material_key(s1_row(obj=obj), obj)
            self.assertEqual((label, ok, reasons), ("plaster or drywall", True, []))
            self.assertEqual(rule, "paint_rule:painted_wall_or_ceiling_substrate_unseen")

    def test_paint_elsewhere_stays_unscored(self):
        for obj in ("column", "beam", "paint"):
            label, ok, _, reasons = K.s1_material_key(s1_row(obj=obj), obj)
            self.assertIsNone(label)
            self.assertFalse(ok)
            self.assertIn("coating_without_named_substrate", reasons)

    def test_paint_object_must_match_stage2(self):
        with self.assertRaises(ValueError):
            K.s1_material_key(s1_row(obj="wall"), "column")
        with self.assertRaises(ValueError):
            K.s1_material_key(s1_row(sid="hp_x", obj="wall"), "wall")

    def test_merges_and_unchanged_labels(self):
        for old, new in (("drywall", "plaster or drywall"), ("plaster", "plaster or drywall"),
                         ("wallpaper", "paper or wallpaper"), ("paper", "paper or wallpaper"), ("wood", "wood")):
            label, ok, rule, _ = K.s1_material_key(s1_row("hp_x", "wall", old, (), True))
            self.assertEqual((label, ok), (new, True))
            self.assertEqual(rule, None if old == new else "s1_merge")
            self.assertIn(label, C.S1_MATERIALS)

    def test_frozen_option_exclusion_lifted_but_review_kept(self):
        label, ok, rule, _ = K.s1_material_key(s1_row("l2s_x", "floor", "brick", (K.OPTION_REASON,), False))
        self.assertEqual((label, ok, rule), ("brick", True, "frozen_object_options_not_in_final_prompt"))
        pending = "material_outside_frozen_object_options_pending_review_material_only"
        label, ok, _, _ = K.s1_material_key(s1_row("hp_x", "ceiling", "stone or stone composite", (pending,), False))
        self.assertFalse(ok)

    def test_thermal_union_range_and_borderline(self):
        cat = {"a": {"vhc_value_MJm3K": 0.7}, "b": {"vhc_value_MJm3K": 1.2}}
        orig = {"eligible": True, "label": "medium", "reasons": []}
        t, h = K.s1_thermal(orig, ["a", "b"], ranges_of(a=(0.6, 0.8), b=(1.0, 1.4)), cat, eligible=True,
                            original_label="medium")
        self.assertEqual((t["accepted"], t["borderline"], t["label"], t["vhc_range"]), (["low", "medium"], True, None, [0.6, 1.4]))
        self.assertEqual((h["range"], h["catalogue_values"], h["catalogue_range"]), ([0.6, 1.4], [0.7, 1.2], [0.7, 1.2]))
        t, _ = K.s1_thermal(orig, ["b"], ranges_of(b=(1.0, 1.4)), cat, eligible=True, original_label="medium")
        self.assertEqual((t["accepted"], t["label"], t["clear_cut"]), (["medium"], "medium", True))
        t, _ = K.s1_thermal(orig, ["b"], {}, cat, eligible=True, original_label="medium")
        self.assertFalse(t["eligible"])
        self.assertEqual(t["reasons"], ["no_published_range"])
        t, _ = K.s1_thermal({"eligible": False, "label": None, "reasons": ["candidate_labels_disagree"]}, ["b"],
                            ranges_of(b=(1.0, 1.4)), cat, eligible=False, original_label=None)
        self.assertEqual((t["eligible"], t["accepted"], t["reasons"]), (False, [], ["candidate_labels_disagree"]))

    def test_porosity_consensus(self):
        orig = {"eligible": False, "label": None}
        r = ranges_of(a=(1, 2), b=(1, 2))
        p = K.s1_porosity(orig, ["a", "b"], r, blockers=set())
        self.assertEqual((p["eligible"], p["label"], p["borderline"]), (True, "porous", False))
        r["b"]["porosity_final"] = "non-porous"
        self.assertFalse(K.s1_porosity(orig, ["a", "b"], r, blockers=set())["eligible"])
        r["b"]["porosity_final"], r["b"]["porosity_borderline"] = "porous", True
        p = K.s1_porosity(orig, ["a", "b"], r, blockers=set())
        self.assertEqual((p["borderline"], p["clear_cut"]), (True, False))
        self.assertFalse(K.s1_porosity(orig, ["a"], r, blockers={"point_level_exclusion"})["eligible"])
        self.assertFalse(K.s1_porosity(orig, [], r, blockers=set())["eligible"])
        r["water_surface"] = dict(r["a"])
        p = K.s1_porosity(orig, ["water_surface"], r, blockers=set())
        self.assertEqual((p["eligible"], p["reasons"]), (False, ["porosity_not_meaningful"]))

    def merged_inputs(self, label="plaster or drywall", rule="s1_merge", keys=("gypsum_board",), accepted=("low", "medium"),
                      rng=(0.588, 0.924), porosity="porous"):
        a = {"sample_id": "hp_x", "physics": {
            "thermal_mass": {"eligible": True, "label": "medium", "reasons": [], "catalogue_eligible": True},
            "porosity": {"eligible": True, "label": porosity, "reasons": [], "catalogue_eligible": True}}}
        row = {"material_label": label, "material_rule": rule, "physics": {
            "candidate_keys": list(keys), "candidate_rule": None,
            "thermal_mass": {"eligible": True, "accepted": list(accepted), "original_label": "medium"},
            "heat_capacity_estimate": {"eligible": True, "range": list(rng)},
            "porosity": {"eligible": porosity is not None, "label": porosity}}}
        cat = {e: {"vhc_class": "medium", "vhc_value_MJm3K": 1.0} for e in C.PAINTED_WALL_ENTRIES}
        return a, row, cat

    def test_merged_class_union(self):
        # every "plaster or drywall" point is keyed on PAINTED_WALL_ENTRIES, whatever their label
        a, row, cat = self.merged_inputs()
        rng = ranges_of(gypsum_board=(0.588, 0.924), **{e: (1.15, 1.75) for e in C.PAINTED_WALL_ENTRIES[1:]})
        new, rows = K.s1_merged_class_row(a, row, rng, cat)
        ph = new["physics"]
        self.assertEqual(ph["candidate_keys"], list(C.PAINTED_WALL_ENTRIES))
        self.assertEqual(ph["candidate_rule"], "s1_merged_class_union:plaster or drywall")
        self.assertEqual((ph["thermal_mass"]["accepted"], ph["thermal_mass"]["borderline"], ph["thermal_mass"]["clear_cut"]),
                         (["low", "medium"], True, False))
        self.assertEqual(ph["heat_capacity_estimate"]["range"], [0.588, 1.75])
        self.assertEqual((ph["porosity"]["eligible"], ph["porosity"]["label"]), (True, "porous"))     # members agree
        self.assertEqual({r["field"] for r in rows}, {"physics.candidate_keys", "physics.heat_capacity_estimate.range"})
        self.assertTrue(all(r["date"] == "2026-12-10" and r["rule"] == "s1_merged_class_union:plaster or drywall"
                            for r in rows))
        self.assertEqual(next(r for r in rows if r["field"].endswith(".range"))["old"], [0.588, 0.924])
        # a plaster-labelled point gets the same key; members whose porosity disagrees leave porosity unscored
        rng["plaster_cement"]["porosity_final"] = "semi-porous"
        a, row, cat = self.merged_inputs(keys=("plaster_cement",), accepted=("medium",), rng=(1.15, 1.75),
                                         porosity="semi-porous")
        new2, rows2 = K.s1_merged_class_row(a, row, rng, cat)
        self.assertEqual(new2["physics"]["thermal_mass"]["accepted"], ["low", "medium"])
        self.assertEqual((new2["physics"]["porosity"]["eligible"], new2["physics"]["porosity"]["reasons"]),
                         (False, ["porosity_final_disagree"]))
        self.assertEqual({r["field"]: (r["old"], r["new"]) for r in rows2 if r["field"] != "physics.candidate_keys"},
                         {"physics.thermal_mass.accepted": (["medium"], ["low", "medium"]),
                          "physics.heat_capacity_estimate.range": ([1.15, 1.75], [0.588, 1.75]),
                          "physics.porosity.eligible": (True, False)})
        # paper or wallpaper has no member entries; other options are untouched
        for label in ("paper or wallpaper", "wood"):
            a, row, cat = self.merged_inputs(label=label, keys=(), porosity=None)
            self.assertEqual(K.s1_merged_class_row(a, row, rng, cat), (row, []))
        # the members' catalogue classes must agree
        a, row, cat = self.merged_inputs()
        cat["gypsum_board"]["vhc_class"] = "low"
        with self.assertRaises(SystemExit):
            K.s1_merged_class_row(a, row, rng, cat)

    def test_paint_group_is_stage1_drywall_plus_plaster(self):
        answers = K.rows(C.S1_RING / "answers.jsonl")
        g = K.s1_paint_group(answers)
        self.assertEqual(g["keys"][0], "gypsum_board")
        self.assertEqual(set(g["keys"]), {"gypsum_board", "plaster_cement", "plaster_lime", "gypsum_plaster_juss",
                                          "lime_surkhi_plaster", "mud_plaster_earthen", "tadelakt"})
        self.assertTrue(g["thermal_eligible"])
        self.assertFalse(set(g["keys"]) & (C.PAINT_ENTRIES | {"eifs_stucco"}))


def ctx_one(entries, reach=None, state="open", objects=None, substrate=None):
    """A minimal Stage 2 context: one episode, markers 1..n (odd indoor, even exterior)."""
    eid = "scene_900_TESTbuildng_O1"
    reach = reach or {}
    ms, surfaces = {}, {}
    for n, entry in enumerate(entries, start=1):
        obj = (objects or {}).get(n, "wall")
        sub = (substrate or {}).get(n)
        r = {d: {c: {"sun": "yes", "rain": "no"} for c in ("open", "sealed")} for d in ("d1", "d2")}
        for (d, c, ch), v in reach.get(n, {}).items():
            r[d][c][ch] = v
        s = {"object_name": obj, "hierarchy_id": entry, "reflectance": "non_reflective", "finish": "painted",
             "shelter": "overhead", "substrate_known": "yes" if sub else "no", "substrate_hierarchy_id": sub, "reachable": r}
        mid = f"I{n}" if n % 2 else f"E{n}"
        surfaces[mid] = s
        ref = C.paint_rule(entry, s["substrate_known"], sub, obj)
        frozen = {"entry": entry, "type": K.spec.material_type_of().get(entry), "reflectance": "non_reflective",
                  "finish": "painted", "shelter": "overhead"}
        ms[n] = {"id": mid, "side": "indoor" if n % 2 else "exterior", "frames": [n], "surface": s, "frozen": frozen,
                 "ref": ref, "anchor_frame": n, "memory_target": bool(n % 2)}
    rec = {"answers": {"surfaces": surfaces, "boundary": {"kind": "door", "pane_transparency": "clear", "glazing": "present",
                                                          "observed_state": state}},
           "checks": {"boundary": {"width_class": "single_door", "blockage": "none"}, "indoor_visibility": {},
                      "opening_passage": {}}}
    cat = {e: {"vhc_class": "medium", "vhc_class_contested": False} for e in entries if e}
    return eid, {"export": {eid: rec}, "markers": {eid: ms}, "failed_markers": set(), "catalogue": cat}


class Stage2Rules(unittest.TestCase):
    def test_paint_reference_and_accepted_list(self):
        eid, ctx = ctx_one(["paint_matte", "paint_matte", "paint_matte"], objects={2: "column", 3: "ceiling"},
                           substrate={3: "engineered_wood"})
        g, e, t = K.derive({"family": "P_surface", "episode_id": eid, "marker": 1}, ctx, "final")
        self.assertEqual((g["reference_entry"], g["reference_type"], e["reference_entry"]),
                         (list(C.PAINTED_WALL_ENTRIES), "plaster_gypsum", True))
        self.assertEqual(t["accepted"], {"reference_entry": list(C.PAINTED_WALL_ENTRIES)})
        g, e, t = K.derive({"family": "P_surface", "episode_id": eid, "marker": 2}, ctx, "final")
        self.assertEqual((g["reference_entry"], e["reference_entry"], e["reference_type"]), (None, False, False))
        self.assertEqual(t["accepted"], {"reference_entry": []})
        g, e, t = K.derive({"family": "P_surface", "episode_id": eid, "marker": 3}, ctx, "final")
        self.assertEqual((g["reference_entry"], g["reference_type"]), ("engineered_wood", "wood_bamboo"))
        self.assertEqual(t["accepted"], {"reference_entry": ["engineered_wood"]})
        g, _, _ = K.derive({"family": "P_surface", "episode_id": eid, "marker": 1}, ctx, "frozen")
        self.assertEqual(g["reference_entry"], "paint_matte")
        self.assertFalse(K.legal("P_surface", *K.derive({"family": "P_surface", "episode_id": eid, "marker": 1}, ctx, "final")[:2]))

    def test_c_heating_range_relation(self):
        eid, ctx = ctx_one(["gypsum_board", "stone_granite", "hardwood_oak"])
        rng = ranges_of(gypsum_board=(0.6, 0.9), stone_granite=(2.0, 2.4), hardwood_oak=(0.8, 1.2))
        item = {"family": "C_heating", "episode_id": eid, "marker_a": 1, "marker_b": 2, "ask": "more"}
        self.assertEqual(K.derive(item, ctx, "final", ranges=rng)[0]["answer"], "first")      # lower vhc rises more
        self.assertEqual(K.derive({**item, "ask": "less"}, ctx, "final", ranges=rng)[0]["answer"], "second")
        swapped = {**item, "marker_a": 2, "marker_b": 1}
        self.assertEqual(K.derive(swapped, ctx, "final", ranges=rng)[0]["answer"], "second")
        g, e, t = K.derive({**item, "marker_b": 3}, ctx, "final", ranges=rng)
        self.assertEqual((g["answer"], e["answer"], t["near_tie"]), ("about_the_same", True, True))
        g, e, _ = K.derive(item, ctx, "final", ranges={})
        self.assertFalse(e["answer"])

    def test_c_heating_paint_marker_scored_again(self):
        eid, ctx = ctx_one(["paint_matte", "stone_granite"])
        rng = ranges_of(stone_granite=(2.0, 2.4), **{e: (0.6, 1.5) for e in C.PLASTER_GROUP})
        item = {"family": "C_heating", "episode_id": eid, "marker_a": 1, "marker_b": 2, "ask": "more"}
        self.assertFalse(K.derive(item, ctx, "frozen")[1]["answer"])
        g, e, t = K.derive(item, ctx, "final", ranges=rng)
        self.assertEqual((g["answer"], e["answer"], t["vhc_range_first"]), ("first", True, [0.6, 1.5]))

    def test_d_same_type(self):
        eid, ctx = ctx_one(["paint_matte", "gypsum_board", "shoji_screen_washi", "paint_matte"], objects={4: "column"})
        d = lambda a, b: K.derive({"family": "D_same_type", "episode_id": eid, "marker_a": a, "marker_b": b}, ctx, "final")
        self.assertEqual(d(1, 2)[:2], ({"answer": "same"}, {"answer": True}))
        self.assertFalse(d(1, 3)[1]["answer"])          # 'other' stays excluded
        self.assertFalse(d(2, 4)[1]["answer"])          # paint with no type
        frozen = K.derive({"family": "D_same_type", "episode_id": eid, "marker_a": 1, "marker_b": 2}, ctx, "frozen")
        self.assertFalse(frozen[1]["answer"])

    def test_exposure_undecidable(self):
        eid, ctx = ctx_one(["gypsum_board"] * 8, reach={2: {("d1", "open", "rain"): "not_determinable"}})
        item = {"family": "A_exposure", "episode_id": eid, "direction": "d1", "condition": "open"}
        g, e, t = K.derive(item, ctx, "final")
        self.assertEqual((g["marker_2"]["rain"], e["marker_2"]["rain"], t["undecidable"]), ("not_sure", False, ["marker_2.rain"]))
        g0, e0, _ = K.derive(item, ctx, "frozen")
        self.assertEqual((g0["marker_2"]["rain"], e0["marker_2"]["rain"]), (None, False))
        self.assertFalse(K.legal("A_exposure", g, e))

    def test_opening_state_and_scenario_tags(self):
        eid, ctx = ctx_one(["gypsum_board"], state="closed")
        door = {eid: {"changes": True, "states": {"f01": "closed", "f02": "open"}}}
        g, e, t = K.derive({"family": "P_opening", "episode_id": eid}, ctx, "final", door=door)
        self.assertEqual((g["state"], t["accepted"]), (["closed", "open"], {"state": ["closed", "open"]}))
        g, _, t = K.derive({"family": "P_opening", "episode_id": eid}, ctx, "final", door={})
        self.assertEqual((g["state"], t["accepted"]), ("closed", {"state": ["closed"]}))
        self.assertTrue(K.scenario_tag("sealed", "open", None)["contradicts"])
        self.assertTrue(K.scenario_tag("sealed", "ajar", None)["contradicts"])
        self.assertTrue(K.scenario_tag("open", "closed", None)["contradicts"])
        self.assertFalse(K.scenario_tag("open", "ajar", None)["contradicts"])
        self.assertEqual(K.scenario_tag("open", "closed", door[eid])["contradicts"], "mixed")

    def test_change_log_rows(self):
        orig = {"item_id": "P_surface:x:1", "family": "P_surface", "tags": {},
                "gold": {"reference_entry": "paint_matte", "reference_type": "paint_coating", "reflectance": "reflective",
                         "finish": "painted", "shelter": "none"},
                "eligible": {"reference_entry": True, "reference_type": True, "reflectance": True, "finish": True,
                             "shelter": True}}
        new = copy.deepcopy(orig)
        new["gold"].update(reference_entry=["gypsum_board"], reference_type="plaster_gypsum")
        new["tags"]["paint_rule"] = "painted_wall_or_ceiling_substrate_unseen"
        rows = K.item_changes(orig, new, "annotator")
        self.assertEqual({r["field"] for r in rows}, {"gold.reference_entry", "gold.reference_type"})
        self.assertTrue(all(r["rule"] == "paint_rule:painted_wall_or_ceiling_substrate_unseen" for r in rows))
        same = copy.deepcopy(orig)
        same["gold"]["reference_entry"] = ["paint_matte"]           # a list of one = the same key value
        self.assertEqual(K.item_changes(orig, same, "annotator"), [])

    def test_qc_cells_and_door_states(self):
        qc = {"stage2_cells": {"P_surface:scene_049_vyrNrziPKCB_O1342:4": {"reflectance": "contradiction"},
                               "P_surface:scene_001_1LXtFkjw3qL_O103:1": {"shelter": "contradiction"}}}
        ctx = None
        cells, prop = K.resolve_qc_cells(qc, ctx)
        self.assertEqual(cells["P_surface:scene_049_vyrNrziPKCB_O1342:4"], {"reflectance": "contradiction"})
        # an indoor memory target's P_surface reflectance also unscores its M_recall reflectance
        recall = [r for r in K.rows(C.S2_RING / "answers.jsonl") if r["family"] == "M_recall"][0]
        eid, n = recall["episode_id"], recall["item_id"].rsplit(":", 1)[1]
        cells, prop = K.resolve_qc_cells({"stage2_cells": {f"P_surface:{eid}:{n}": {"reflectance": "x"}}}, ctx)
        self.assertEqual(prop, [f"{recall['item_id']}:reflectance"])
        self.assertTrue(cells[recall["item_id"]]["reflectance"].startswith("x (the same marker"))
        with self.assertRaises(SystemExit):
            K.resolve_qc_cells({"stage2_cells": {"P_surface:scene_001_1LXtFkjw3qL_O103:1": {"colour": "x"}}}, ctx)
        e = {"marker_1": {"sun": True, "rain": True}, "reflectance": True}
        K.unscore_cell(e, "marker_1.rain")
        K.unscore_cell(e, "reflectance")
        self.assertEqual(e, {"marker_1": {"sun": True, "rain": False}, "reflectance": False})
        flag = {"changes": True, "states": {"1": "closed", "4": "uncertain", "9": "open", "8": "not_visible"}}
        self.assertEqual(K.door_states(flag), {"closed", "open"})
        self.assertEqual(K.scenario_tag("open", "closed", flag)["contradicts"], "mixed")

    def test_cell_removal_is_logged(self):
        orig = {"item_id": "P_surface:x:1", "family": "P_surface", "tags": {},
                "gold": {"reference_entry": "aluminum", "reference_type": "metal", "reflectance": "reflective",
                         "finish": "untreated", "shelter": "none"},
                "eligible": {"reference_entry": True, "reference_type": True, "reflectance": True, "finish": True,
                             "shelter": True}}
        new = copy.deepcopy(orig)
        new["eligible"]["shelter"] = False
        new["tags"] = {"paint_rule": None, "qc_unscored_cells": {"shelter": "two walks disagree"}}
        rows = K.item_changes(orig, new, "annotator")
        self.assertEqual([(r["field"], r["rule"], r["note"]) for r in rows],
                         [("eligible.shelter", "qc_removal", "qc: two walks disagree")])

    def test_legal_rejects_paint(self):
        g = {"answer": "same"}
        self.assertFalse(K.legal("D_same_type", g, {"answer": True}))
        bad = {"reference_entry": ["paint_matte"], "reference_type": "paint_coating", "reflectance": "reflective",
               "finish": "painted", "shelter": "none"}
        ok = {k: True for k in bad}
        self.assertTrue(K.legal("P_surface", bad, ok))


class Splits(unittest.TestCase):
    def test_largest_remainder(self):
        sizes = {"a": 683, "b": 1, "c": 13, "d": 230, "e": 8}
        alloc = S.largest_remainder(200, sizes, 2)
        self.assertEqual(sum(alloc.values()), 200)
        self.assertTrue(all(alloc[k] >= min(2, s) and alloc[k] <= s for k, s in sizes.items()))
        self.assertEqual(S.largest_remainder(3, {"x": 10, "y": 1}, 1), {"x": 2, "y": 1})

    @unittest.skipUnless(SPLITS.exists(), "splits.json not built")
    def test_built_splits(self):
        s = json.loads(SPLITS.read_text())
        self.assertTrue(S.check_splits(s))
        dev = {b for b, v in s["buildings"].items() if v == "dev"}
        test = {b for b, v in s["buildings"].items() if v == "test"}
        self.assertFalse(dev & test)
        self.assertEqual(len(s["dev"]["episodes"]), 6)


class FrozenReproduction(unittest.TestCase):
    def test_frozen_rules_reproduce_the_frozen_stage2_key(self):
        ctx = K.stage2_context()
        original = {r["item_id"]: r for r in K.rows(C.S2_RING / "answers.jsonl")}
        for item in K.rows(C.S2_RING / "items.jsonl"):
            g, e, _ = K.derive(item, ctx, "frozen")
            o = original[item["item_id"]]
            if "dropped_after_regold" in o["tags"]:
                self.assertFalse(K.any_true(e), item["item_id"])
            else:
                self.assertEqual((g, e), (o["gold"], o["eligible"]), item["item_id"])

    def test_opening_frames_follow_the_final_frames(self):
        frozen = {e["episode_id"]: e for e in json.loads((C.S2_RING / "episodes.json").read_text())}
        oracle = json.loads((C.S2_RING / "oracle_facts.json").read_text())
        frames = K.final_opening_frames(frozen, oracle)
        final = {e["episode_id"]: e["opening_frames"] for e in json.loads((C.S2_FRAMES / "episodes.json").read_text())}
        self.assertEqual(frames, final)
        changed = {e: f for e, f in frames.items() if f != oracle[e]["opening"]["frames"]}
        self.assertTrue(all(set(f) < set(oracle[e]["opening"]["frames"]) for e, f in changed.items()))
        ep = {"markers": {}, "opening": {"frames": [], "kind": "door", "see_through": "clear", "glazing": "present",
                                         "state": "open"}}
        self.assertNotIn("OPENING", K.oracle_note(ep, 12, plain=False))     # no opening frame left: no OPENING line
        ep["opening"]["frames"] = [5]
        self.assertNotIn("OPENING", K.oracle_note(ep, 5, plain=True))
        self.assertIn("OPENING", K.oracle_note(ep, 6, plain=True))

    def test_every_opening_is_a_door_with_a_closure(self):
        export = json.loads(C.ANN_S2.read_text())["episodes"]
        states = [K.opening_frozen(e) for e in export]
        self.assertEqual({s["kind"] for s in states}, {"door"})
        self.assertNotIn("no_closure", {s["state"] for s in states})


@unittest.skipUnless((ROOT / "stage2/answers.jsonl").exists() and (ROOT / "stage1/answers.jsonl").exists(),
                     "final keys not built")
class BuiltKeys(unittest.TestCase):
    def test_check(self):
        msgs = K.check(ROOT, SPLITS)
        self.assertTrue(any(m.startswith("stage1 ok") for m in msgs))
        self.assertTrue(any(m.startswith("stage2 ok") for m in msgs))

    def test_no_paint_anywhere(self):
        texts = {"stage2 facts / refs / notes": K.paint_check_text(ROOT / "stage2")}   # QC reasons may quote their labels
        for name in ("stage2/answers.jsonl", "stage2/answers_geokey.jsonl"):     # tags may quote the frozen history
            texts[name] = "".join(json.dumps(r["gold"]) for r in K.rows(ROOT / name))
        for name, text in texts.items():
            for p in list(C.PAINT_ENTRIES) + ["paint_coating", "paint or thin coating"]:
                self.assertNotIn(p, text, name)
        for r in K.rows(ROOT / "stage1/answers.jsonl"):
            self.assertFalse(set(r["physics"]["candidate_keys"]) & C.PAINT_ENTRIES)
            if r["material_label"] is not None:
                self.assertIn(r["material_label"], C.S1_MATERIALS)

    def test_merged_class_keys_do_not_depend_on_her_label(self):
        """Every plaster or drywall point has one physics key (the PAINTED_WALL_ENTRIES union),
        whether they labelled it plaster, drywall or it came in by the paint rule; its change rows are dated 2026-12-10
        and follow every 2026-12-09 row."""
        rng = C.load_ranges()
        union = C.union_range(C.PAINTED_WALL_ENTRIES, "vhc_range", rng)
        keys, labels = set(), set()
        for r in K.rows(ROOT / "stage1/answers.jsonl"):
            if r["material_label"] != "plaster or drywall":
                continue
            ph = r["physics"]
            self.assertEqual(ph["candidate_keys"], list(C.PAINTED_WALL_ENTRIES), r["sample_id"])
            keys.add(json.dumps([ph["thermal_mass"]["accepted"], ph["thermal_mass"]["clear_cut"],
                                 ph["heat_capacity_estimate"]["range"], ph["porosity"]["eligible"], ph["porosity"]["label"]]))
            labels.add(r["material_label_original"] or r["material_rule"])
        self.assertEqual(len(keys), 1, keys)
        self.assertEqual(json.loads(keys.pop())[:3], [C.bands_touched(*union), False, union])
        self.assertTrue({"plaster", "drywall"} < labels)
        log = K.rows(ROOT / "stage1/key_changes.jsonl")
        dates = [r["date"] for r in log]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual({r["date"] for r in log if r["rule"].startswith(K.MERGED_RULE)}, {K.DATE_MERGED})

    def test_ids_unchanged(self):
        s2 = [r["item_id"] for r in K.rows(ROOT / "stage2/answers.jsonl")]
        self.assertEqual(s2, [r["item_id"] for r in K.rows(C.S2_RING / "items.jsonl")])
        s1 = {r["sample_id"] for r in K.rows(ROOT / "stage1/items.jsonl")}
        removed = {r["item_id"] for r in K.rows(ROOT / "stage1/key_changes.jsonl") if r["field"] == "point"}
        self.assertEqual(s1 | removed, {r["sample_id"] for r in K.rows(C.S1_RING / "items.jsonl")})
        self.assertFalse(s1 & removed)

    def test_facts_use_the_final_opening_frames(self):
        facts = json.loads((ROOT / "stage2/facts.json").read_text())
        final = {e["episode_id"]: e["opening_frames"] for e in json.loads((C.S2_FRAMES / "episodes.json").read_text())}
        self.assertEqual({e: f["opening"]["frames"] for e, f in facts.items()}, final)

    def test_marker_refs_match_paint_rule(self):
        refs = json.loads((ROOT / "stage2/marker_refs.json").read_text())
        export = {e["episode_id"]: e for e in json.loads(C.ANN_S2.read_text())["episodes"]}
        episodes = {e["episode_id"]: e for e in json.loads((C.S2_RING / "episodes.json").read_text())}
        cat = json.loads(C.HIERARCHY.read_text())["materials"]
        layout = {e["episode_id"]: {m["id"]: int(m["anchor_frame"][1:]) for m in e["markers"]}
                  for e in json.loads(K.SITE_TASKS.read_text())["layout"]["episodes"]}
        for eid, ms in refs.items():
            for mid, m in episodes[eid]["markers"].items():
                self.assertEqual(ms[str(m["number"])]["anchor_frame"], layout[eid][mid])
                s = export[eid]["answers"]["surfaces"][mid]
                entry = s["hierarchy_id"] if s["hierarchy_id"] in cat else None
                r = C.paint_rule(entry, s["substrate_known"], s["substrate_hierarchy_id"], s["object_name"])
                got = ms[str(m["number"])]
                self.assertEqual({k: got[k] for k in r}, r, (eid, mid))
                self.assertEqual(set(got), set(K.MARKER_REF_FIELDS))
                painted = s["finish"] == "painted" or (entry or "") in C.PAINT_ENTRIES or (r["entry"] or "").startswith("painted_")
                self.assertEqual(got["sr_range"] is None and got["sr_note"] is not None, painted, (eid, mid))
                if painted or not r["accepted"]:
                    continue
                self.assertIsNotNone(got["sr_range"])


if __name__ == "__main__":
    unittest.main()
