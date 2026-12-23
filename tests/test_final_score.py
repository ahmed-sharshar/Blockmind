"""Tests of the final scorer, statistics and note coder (scripts/final_score.py, scripts/final_stats.py) on synthetic
predictions with known answers, one block per metric family.

  .venv_stats/bin/python -m unittest tests/test_final_score.py -v
  (runs in the main environment too; the TsT audit and the mixed model are then skipped by the scorer)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_score as F  # noqa: E402
import final_stats as S  # noqa: E402

F.BOOT_CHECK = False          # the bootstrap check is tested separately (speed)
NS, CT = C.NS, C.CT
E = "scene_004_1LXtFkjw3qL_O162"          # a real walk: items and marker frames come from the frozen dataset
B = "1LXtFkjw3qL"


def jl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def pred(model, stage, exp, fam, item, cond, answer, sample=0, variant="main", stop="end_turn", valid=True):
    return C.prediction_row(stage=stage, experiment=exp, family=fam, item_id=item, condition=cond, variant=variant,
                            sample=sample, answer=answer, valid=valid, stop_reason=stop, model=model, model_version="v",
                            request_id="r", usage=None)


def s1_point(sid, scene, mat, refl, tm_acc, po, eyes_off=False, rng=None, cat=None, source="stage1", obj="wall", level2=None):
    return {"sample_id": sid, "scene_id": scene, "split": "test", "source": source, "eyes_off": eyes_off, "object_name": obj,
            "level2": level2,
            "material_label": mat, "material_label_original": {"plaster or drywall": "drywall"}.get(mat, mat),
            "material_label_laminate_plastic": C.S1_LAMINATE_PLASTIC if mat in ("laminate", "plastic") else mat,
            "eligible_material": mat is not None, "reflectance": refl, "eligible_reflectance": True,
            "physics": {"thermal_mass": {"eligible": bool(tm_acc), "accepted": tm_acc or [],
                                         "label": tm_acc[0] if tm_acc and len(tm_acc) == 1 else None,
                                         "borderline": bool(tm_acc) and len(tm_acc) > 1, "clear_cut": bool(tm_acc) and len(tm_acc) == 1,
                                         "vhc_range": rng},
                        "heat_capacity_estimate": {"eligible": rng is not None, "range": rng, "catalogue_values": [cat] if cat else []},
                        "porosity": {"eligible": po is not None, "label": po, "borderline": False, "clear_cut": po is not None}}}


class Fixture:
    """A temporary data root (splits, Stage 1 / Stage 2 / question keys) and run directories."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data = self.root / "data"
        self.runs = self.root / "runs"
        (self.data).mkdir()
        (self.data / "splits.json").write_text(json.dumps({"buildings": {"B1": "test", "B2": "test", "B3": "test", "BD": "dev", B: "test"},
                                                           "tags": {}}))
        # Stage 1: 8 test points in 3 buildings + 1 dev point
        s1 = [s1_point("p1", "B1", "wood", "non_reflective", ["medium"], "porous", rng=[0.8, 1.2], cat=1.0),
              s1_point("p2", "B1", "glass", "reflective", ["high"], "non-porous", rng=[2.0, 2.2], cat=2.1),
              s1_point("p3", "B2", "plaster or drywall", "non_reflective", ["medium"], "porous", eyes_off=True, rng=[0.9, 1.1], cat=1.0),
              s1_point("p4", "B2", "laminate", "reflective", ["low", "medium"], "non-porous", eyes_off=True, rng=[0.6, 0.9], cat=0.7),
              # p5, p6: Level 2 points with a second view (markers E2 frames 10-12, E4 frames 8-10); p7: its marker (I1) is
              # drawn in its anchor frame only, so it is not a two-photo point
              s1_point("p5", "B3", "metal", "reflective", ["high"], "non-porous", rng=[3.0, 3.9], cat=3.5,
                       level2={"episode_id": E, "marker_id": "E2", "anchor_frame": "f10"}),
              s1_point("p6", "B3", "brick", "non_reflective", ["medium"], "porous", rng=[1.3, 1.7], cat=1.5,
                       level2={"episode_id": E, "marker_id": "E4", "anchor_frame": "f08"}),
              s1_point("p7", "B3", "plastic", "non_reflective", None, None,
                       level2={"episode_id": E, "marker_id": "I1", "anchor_frame": "f01"}),
              s1_point("p8", "B1", None, "non_reflective", None, None),
              s1_point("p9", "BD", "wood", "non_reflective", ["medium"], "porous", rng=[0.8, 1.2], cat=1.0)]
        jl(self.data / "stage1/answers.jsonl", s1)
        jl(self.data / "stage1/answers_original.jsonl",
           [{"sample_id": r["sample_id"], "material_label": r["material_label_original"], "eligible_material": r["eligible_material"],
             "physics": {"thermal_mass": {"eligible": r["physics"]["thermal_mass"]["eligible"],
                                          "label": (r["physics"]["thermal_mass"]["accepted"] or [None])[0]},
                         "porosity": {"eligible": r["physics"]["porosity"]["eligible"], "label": r["physics"]["porosity"]["label"]}}}
            for r in s1])
        # Stage 2: real items of one walk with a synthetic key
        a_gold = {"marker_1": {"sun": "not_hit", "rain": "not_hit"},     # indoor, side rule right
                  "marker_3": {"sun": "hit", "rain": "hit"},             # indoor, side rule wrong
                  "marker_2": {"sun": "hit", "rain": NS},                # exterior; rain undecidable
                  "marker_4": {"sun": "not_hit", "rain": "not_hit"}}     # exterior, side rule wrong
        a_elig = {"marker_1": {"sun": True, "rain": True}, "marker_3": {"sun": True, "rain": True},
                  "marker_2": {"sun": True, "rain": False}, "marker_4": {"sun": True, "rain": True}}
        geo = {"marker_1": {"sun": "agree", "rain": "agree"}, "marker_3": {"sun": "agree", "rain": "disagree"},
               "marker_2": {"sun": "agree", "rain": "annotator_undecidable"}, "marker_4": {"sun": "disagree", "rain": "agree"}}
        side = {"marker_1": "indoor", "marker_3": "indoor", "marker_2": "exterior", "marker_4": "exterior"}
        sealed_gold = {**a_gold, "marker_3": {"sun": "not_hit", "rain": "not_hit"}}
        s2 = [{"item_id": f"A_exposure:{E}:d2:open", "family": "A_exposure", "episode_id": E, "gold": a_gold, "eligible": a_elig,
               "tags": {"side": side, "geokey_agreement": geo, "undecidable": ["marker_2.rain"],
                        "scenario_vs_photo": {"scenario": "FULLY OPEN", "observed_state": "open", "contradicts": False}}},
              {"item_id": f"A_exposure:{E}:d2:sealed", "family": "A_exposure", "episode_id": E, "gold": sealed_gold, "eligible": a_elig,
               "tags": {"side": side, "geokey_agreement": geo, "undecidable": ["marker_2.rain"],
                        "scenario_vs_photo": {"scenario": "SEALED", "observed_state": "open", "contradicts": True}}}]
        for n, (entry, typ, refl, fin, shel, sd) in {
                1: ("glass_curtain_wall", "glass", "reflective", "untreated", "overhead", "indoor"),
                3: (["gypsum_board", "plaster_cement", "plaster_lime"], "plaster_gypsum", "non_reflective", "painted", "overhead", "indoor"),
                2: ("concrete_pavement", "concrete_cement", "non_reflective", "untreated", "none", "exterior"),
                4: ("aluminum", "metal", "reflective", "painted", "slats_lattice", "exterior")}.items():
            s2.append({"item_id": f"P_surface:{E}:{n}", "family": "P_surface", "episode_id": E,
                       "gold": {"reference_entry": entry, "reference_type": typ, "reflectance": refl, "finish": fin, "shelter": shel},
                       "eligible": {k: True for k in ("reference_entry", "reference_type", "reflectance", "finish", "shelter")},
                       "accepted": {"reference_entry": entry if isinstance(entry, list) else [entry]}, "tags": {"side": sd}})
        c_rows = {"3-4:more": "first", "3-4:less": "second", "4-3:more": "second", "4-3:less": "first",
                  "4-1:more": "about_the_same", "4-1:less": "about_the_same", "1-4:more": "about_the_same", "1-4:less": "about_the_same"}
        for k, g in c_rows.items():
            s2.append({"item_id": f"C_heating:{E}:{k}", "family": "C_heating", "episode_id": E, "gold": {"answer": g},
                       "eligible": {"answer": True},
                       "tags": {"order": "original" if k.split(":")[0] in ("3-4", "4-1") else "swapped", "near_tie": g == "about_the_same",
                                "relation": "overlap" if g == "about_the_same" else "a_lower"}})
        for n, imgs in ((1, ["10"]), (3, ["7", "8", "9"]), (6, ["none"])):
            s2.append({"item_id": f"V_reseen:{E}:{n}", "family": "V_reseen", "episode_id": E, "gold": {"images": imgs},
                       "eligible": {"images": True}, "tags": {}})
        for cnd, ps in (("open", ["air", "rain", "sunlight", "visible_light"]), ("sealed", ["sunlight", "visible_light"])):
            s2.append({"item_id": f"B_passage:{E}:d2:{cnd}", "family": "B_passage", "episode_id": E, "gold": {"passes": ps},
                       "eligible": {"passes": True}, "tags": {}})
        for k, g in (("7-2", "different"), ("6-5", "same")):
            s2.append({"item_id": f"D_same_type:{E}:{k}", "family": "D_same_type", "episode_id": E, "gold": {"answer": g},
                       "eligible": {"answer": True}, "tags": {}})
        s2.append({"item_id": f"M_recall:{E}:6", "family": "M_recall", "episode_id": E,
                   "gold": {"reference_entry": "timber_decking", "reference_type": "wood_bamboo", "reflectance": "non_reflective"},
                   "eligible": {"reference_entry": True, "reference_type": True, "reflectance": True}, "tags": {}})
        jl(self.data / "stage2/answers.jsonl", s2)
        jl(self.data / "stage2/answers_original.jsonl", s2)
        geo_rows = json.loads(json.dumps(s2))
        geo_rows[0]["gold"]["marker_3"]["rain"] = "not_hit"          # the two disagreeing cells take the ray label
        geo_rows[0]["gold"]["marker_4"]["sun"] = "hit"
        jl(self.data / "stage2/answers_geokey.jsonl", geo_rows)
        (self.data / "stage2/marker_refs.json").write_text(json.dumps(
            {E: {"6": {"type": "wood_bamboo", "reflectance": "non_reflective", "entry": "timber_decking", "accepted": ["timber_decking"]}}}))
        # question sets
        qi, qk = [], []

        def q(fam, iid, gold, tags, markers, fields=("answer",)):
            qi.append({"item_id": iid, "family": fam, "experiment": C.Q_FAMILIES[fam][0], "episode_id": E, "markers": markers,
                       "fields": list(fields), "text": f"question {iid}"})
            qk.append({"item_id": iid, "family": fam, "experiment": C.Q_FAMILIES[fam][0], "episode_id": E, "gold": gold,
                       "unscored": {}, "tags": tags})
        q("heating_sameside", f"heating_sameside:{E}:indoor:3-1", {"answer": "first"},
          {"order": "original", "pair_key": "hs:3-1", "kind": "clear"}, [3, 1])
        q("heating_sameside", f"heating_sameside:{E}:indoor:1-3", {"answer": "second"},
          {"order": "swapped", "pair_key": "hs:3-1", "kind": "clear"}, [1, 3])
        for k, (g, grade) in enumerate((("yes", "positive"), ("no", "easy"), ("no", "hard"), ("no", "boundary"))):
            q("reseen_ring", f"reseen_ring:{E}:{k}", {"answer": g}, {"grade": grade}, [3])
        for k, g in enumerate(("stays_on_surface", "partly", "soaks_in", "stays_on_surface")):
            q("spill", f"spill:{E}:{k}", {"answer": g}, {}, [k + 1])
        q("glass_door", f"glass_door:{E}:3", {"sun": "hit", "rain": "not_hit"}, {"diverge": True}, [3], ("sun", "rain"))
        # no tag (an older build): divergence from the gold values -- marker 6 diverges, marker 7 does not
        q("glass_door", f"glass_door:{E}:6", {"sun": "hit", "rain": "not_hit"}, {}, [6], ("sun", "rain"))
        q("glass_door", f"glass_door:{E}:7", {"sun": "not_hit", "rain": "not_hit"}, {}, [7], ("sun", "rain"))
        q("door_state", f"door_state:{E}:12", {"answer": "open"}, {"frame": 12}, [])
        q("door_state", f"door_state:{E}:6", {"answer": "closed"}, {"frame": 6}, [])
        jl(self.data / "questions/items.jsonl", qi)
        jl(self.data / "questions/answers.jsonl", qk)

    def write_run(self, stage, model, variant, rows_):
        jl(self.runs / stage / model / variant / "predictions.jsonl", rows_)

    def score(self, reference=None, stages=("s1", "s2", "q")):
        keys = F.Keys(self.data, "test")
        preds = F.Predictions(F.discover([self.runs]))
        return F.Scorer(keys, preds, reference).run(stages)


class EngineTests(unittest.TestCase):
    def cell(self, gold, abstain_ok=False):
        return F.Cell("i", "f", "b", "w", gold, [gold], abstain_ok)

    def test_judge(self):
        c = self.cell("x")
        self.assertEqual(F.judge("x", c, {"stop_reason": "end_turn"}), ("answered", True))
        self.assertEqual(F.judge("y", c, {"stop_reason": "end_turn"}), ("answered", False))
        self.assertEqual(F.judge(NS, c, {"stop_reason": "end_turn"}), ("abstain", False))
        self.assertEqual(F.judge(CT, c, {}), ("abstain", False))
        self.assertEqual(F.judge(None, c, {}), ("invalid", False))
        self.assertEqual(F.judge("x", c, None), ("missing", False))
        self.assertEqual(F.judge("x", c, {"stop_reason": "max_tokens"}), ("cutoff", False))   # a cut-off answer is wrong
        self.assertEqual(F.judge("x", c, {"stop_reason": "length"}), ("cutoff", False))
        u = self.cell(NS, abstain_ok=True)                                                      # undecidable / SEALED no closure
        self.assertEqual(F.judge(NS, u, {}), ("answered", True))
        self.assertEqual(F.judge("hit", u, {}), ("answered", False))

    def test_vote(self):
        self.assertEqual(F.vote(["a", "a", "b"]), "a")
        self.assertEqual(F.vote(["a", "b", "c"]), NS)                 # three-way split abstains
        self.assertEqual(F.vote([F.FAIL, F.FAIL, "a"]), F.FAIL)       # two failures = invalid
        self.assertEqual(F.vote([F.FAIL, "a", "b"]), NS)

    def test_score_cells_three_samples(self):
        c = F.Cell("i", "answer", "b", "w", "first", ["first"])
        preds = {("i", None): {0: {"answer": {"answer": "first"}}, 1: {"answer": {"answer": "second"}},
                               2: {"answer": {"answer": "first"}, "stop_reason": "end_turn"}}}
        s = F.score_cells([c], preds, 3)[c.cid]
        self.assertAlmostEqual(s["mean"], 2 / 3)
        self.assertEqual(s["majority"], 1.0)
        self.assertEqual(s["pass_all"], 0.0)
        self.assertEqual(s["agree"], 0.0)
        self.assertEqual(s["answered"], 1.0)
        preds = {("i", None): {0: {"answer": {"answer": "first"}}}}       # samples 1 and 2 missing: wrong, counted
        s = F.score_cells([c], preds, 3)[c.cid]
        self.assertAlmostEqual(s["mean"], 1 / 3)
        self.assertAlmostEqual(s["missing"], 2 / 3)

    def test_kappa(self):
        g = ["low", "medium", "high", "medium"]
        self.assertAlmostEqual(F.kappa_qw(g, g, F.THERMAL), 1.0)
        self.assertAlmostEqual(F.kappa_qw(g, ["medium"] * 4, F.THERMAL), 0.0)        # a constant answer scores 0
        k_abst = F.kappa_qw(g, ["low", "medium", "high", NS], F.THERMAL)
        k_off = F.kappa_qw(g, ["low", "medium", "high", "low"], F.THERMAL)
        self.assertLess(k_abst, 1.0)
        self.assertLessEqual(k_abst, k_off + 1e-9)       # an abstention is never better than an off-by-one answer

    def test_balanced_and_baselines(self):
        cells = [F.Cell(f"i{k}", "f", f"b{k % 3}", None, g, [g]) for k, g in enumerate(["a"] * 6 + ["b"] * 2)]
        sc = {c.cid: {"mean": float(c.gold == "a")} for c in cells}           # always "a"
        self.assertAlmostEqual(F.balanced(cells, sc, boot=False)["value"], 0.5)
        self.assertAlmostEqual(F.majority_baseline(cells)["acc"], 0.75)
        fr = F.chance_frequency(cells)
        self.assertAlmostEqual(fr["acc"], 0.75 ** 2 + 0.25 ** 2, delta=0.02)
        self.assertAlmostEqual(fr["balanced"], 0.5, delta=0.02)


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fx = cls.fx = Fixture()
        # Stage 1 ----------------------------------------------------------
        a_ans = {"p1": ("wood", "non_reflective"), "p2": ("glass", "non_reflective"), "p3": (CT, "non_reflective"),
                 "p4": ("plastic", "reflective"), "p5": ("metal", "reflective"), "p6": ("brick", "cannot_tell"),
                 "p7": ("laminate", "non_reflective"), "p8": ("wood", "non_reflective"), "p9": ("wood", "non_reflective")}
        rows_ = [pred("mA", "s1", "S1-A", "A", s, "A", {"material": m, "reflectance": r}) for s, (m, r) in a_ans.items()]
        p_ans = {"p1": (1.0, "medium", "porous"), "p2": (2.1, "high", "non-porous"), "p3": ("null", CT, "porous"),
                 "p4": (0.5, "low", "porous"), "p5": (8.0, "medium", "non-porous"), "p6": (1.5, "high", "porous"),
                 "p9": (1.0, "medium", "porous")}
        rows_ += [pred("mA", "s1", "S1-P", "P", s, "P", {"heat_capacity_estimate": h, "thermal_mass": t, "porosity": p})
                  for s, (h, t, p) in p_ans.items()]
        # two-photo: p5 answered (right), p6 left missing (a dropped request): scored wrong, not left out
        rows_.append(pred("mA", "s1", "S1-A2", "A", "p5", "A2", {"material": "metal", "reflectance": "reflective"}))
        fx.write_run("stage1", "mA", "main", rows_)
        rows_ = [pred("mB", "s1", "S1-A", "A", s, "A", {"material": "wood", "reflectance": "non_reflective"}) for s in a_ans]
        right = {"p1": (1.0, "medium", "porous"), "p2": (2.1, "high", "non-porous"), "p5": (3.5, "high", "non-porous"),
                 "p6": (1.5, "medium", "porous")}
        rows_ += [pred("mB", "s1", "S1-P", "P", s, "P", {"heat_capacity_estimate": h, "thermal_mass": t, "porosity": p})
                  for s, (h, t, p) in right.items()]
        fx.write_run("stage1", "mB", "main", rows_)
        # S1-P CircularEval (rotation arms, one sample): mB right everywhere; rotation 2 asks p1, p2, p5 only (p6's
        # rotations are complete). mA: rotation 1 p2 porosity wrong; rotation 2 p1 porosity wrong and p2 missing.
        def prow(m, v, s, t, p):
            return pred(m, "s1", "S1-P", "P", s, "P", {"heat_capacity_estimate": 1.0, "thermal_mass": t, "porosity": p}, variant=v)
        fx.write_run("stage1", "mB", "rotation_1", [prow("mB", "rotation:1", s, t, p) for s, (_, t, p) in right.items()])
        fx.write_run("stage1", "mB", "rotation_2", [prow("mB", "rotation:2", s, t, p) for s, (_, t, p) in right.items() if s != "p6"])
        fx.write_run("stage1", "mA", "rotation_1", [prow("mA", "rotation:1", "p1", "medium", "porous"),
                                                    prow("mA", "rotation:1", "p2", "high", "porous"),
                                                    prow("mA", "rotation:1", "p5", "high", "non-porous"),
                                                    prow("mA", "rotation:1", "p6", "medium", "porous")])
        fx.write_run("stage1", "mA", "rotation_2", [prow("mA", "rotation:2", "p1", "medium", "semi-porous"),
                                                    prow("mA", "rotation:2", "p5", "high", "non-porous")])
        # Stage 2 A (3 samples) --------------------------------------------
        def tab(vals):
            return {k: {"sun": v[0], "rain": v[1]} for k, v in vals.items()}
        open_s = [tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("hit", "hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")}),
                  tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("not_hit", "not_hit"), "marker_2": ("hit", "hit"), "marker_4": ("hit", "hit")}),
                  tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("hit", "hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")})]
        # sealed (contradicts the open door in the photos): the model answers marker 3 as if open in sample 0
        sealed_s = [tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("hit", "hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")}),
                    tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("not_hit", "not_hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")}),
                    tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("not_hit", "not_hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")})]
        rows_ = [pred("mA", "s2", "S2-A", "A_exposure", f"A_exposure:{E}:d2:open", "thinking", a, s) for s, a in enumerate(open_s)]
        rows_ += [pred("mA", "s2", "S2-A", "A_exposure", f"A_exposure:{E}:d2:sealed", "thinking", a, s) for s, a in enumerate(sealed_s)]
        # S2-P
        p_rows = {1: {"reference_entry": "glass_clear_float", "reflectance": "reflective", "finish": "untreated", "shelter": "overhead"},
                  3: {"reference_entry": "plaster_lime", "reflectance": "non_reflective", "finish": "coated_sealed", "shelter": "overhead"},
                  2: {"reference_entry": "concrete_pavement", "reflectance": "reflective", "finish": "untreated", "shelter": "overhead"},
                  4: {"reference_entry": "stainless_steel", "reflectance": NS, "finish": "painted", "shelter": "slats_lattice"}}
        rows_ += [pred("mA", "s2", "S2-P", "P_surface", f"P_surface:{E}:{n}", "vision", a) for n, a in p_rows.items()]
        # S2-C: pair 3-4 all right in sample 0; sample 1: the swapped "more" says first (order inconsistent)
        c0 = {"3-4:more": "first", "3-4:less": "second", "4-3:more": "second", "4-3:less": "first",
              "4-1:more": "first", "4-1:less": "first", "1-4:more": "about_the_same", "1-4:less": "about_the_same"}
        c1 = {**c0, "4-3:more": "first"}
        for s, cc in enumerate((c0, c1, c0)):
            rows_ += [pred("mA", "s2", "S2-C", "C_heating", f"C_heating:{E}:{k}", "thinking", {"answer": v}, s) for k, v in cc.items()]
        # S2-V
        rows_ += [pred("mA", "s2", "S2-V", "V_reseen", f"V_reseen:{E}:1", "vision", {"images": ["10", "11"]}),
                  pred("mA", "s2", "S2-V", "V_reseen", f"V_reseen:{E}:3", "vision", {"images": ["7", "8", "9"]}),
                  pred("mA", "s2", "S2-V", "V_reseen", f"V_reseen:{E}:6", "vision", {"images": ["12"]})]
        # S2-B (one sample each)
        rows_ += [pred("mA", "s2", "S2-B", "B_passage", f"B_passage:{E}:d2:open", "thinking", {"passes": ["air", "sunlight", "visible_light"]}),
                  pred("mA", "s2", "S2-B", "B_passage", f"B_passage:{E}:d2:sealed", "thinking", {"passes": ["sunlight", "visible_light"]})]
        rows_ += [pred("mA", "s2", "S2-D", "D_same_type", f"D_same_type:{E}:7-2", "vision", {"answer": "different"}),
                  pred("mA", "s2", "S2-D", "D_same_type", f"D_same_type:{E}:6-5", "vision", {"answer": "different"})]
        # memory: M_oracle right at rounds 4 and 12, M_note right only at round 4
        for k in (4, 12):
            rows_.append(pred("mA", "s2", "S2-M", "M_recall", f"M_recall:{E}:6", f"M_oracle:k={k}",
                              {"reference_entry": "timber_decking", "reflectance": "non_reflective"}))
            rows_.append(pred("mA", "s2", "S2-M", "M_recall", f"M_recall:{E}:6", f"M_note:k={k}",
                              {"reference_entry": "timber_decking" if k == 4 else "aluminum", "reflectance": "non_reflective"}))
        rows_.append(pred("mA", "s2", "S2-N", "note", E, "note:k=3",
                          {"note": "Marker 6: wooden door frame, matte finish, indoor. Marker 7: glossy tile floor."}))
        fx.write_run("stage2", "mA", "main", rows_)
        # a frozen-runner ledger directory that must be ignored
        jl(fx.runs / "stage2" / "mA" / "main" / "runner" / "predictions.jsonl", [{"item_id": "x", "condition": "vision"}])
        # question sets (3 samples) ----------------------------------------
        q = []
        qa = {f"heating_sameside:{E}:indoor:3-1": ["first", "first", "second"], f"heating_sameside:{E}:indoor:1-3": ["second", "second", "second"],
              f"reseen_ring:{E}:0": ["yes"] * 3, f"reseen_ring:{E}:1": ["no"] * 3, f"reseen_ring:{E}:2": ["yes"] * 3,
              f"reseen_ring:{E}:3": ["yes", "no", "no"],
              f"spill:{E}:0": ["stays_on_surface"] * 3, f"spill:{E}:1": ["soaks_in"] * 3, f"spill:{E}:2": ["soaks_in"] * 3,
              f"spill:{E}:3": ["partly"] * 3}
        for iid, vals in qa.items():
            fam = iid.split(":")[0]
            q += [pred("mA", "q", C.Q_FAMILIES[fam][0], fam, iid, "photos", {"answer": v}, s) for s, v in enumerate(vals)]
        q += [pred("mA", "q", "Q-GD", "glass_door", f"glass_door:{E}:3", "photos", {"sun": "hit", "rain": r}, s)
              for s, r in enumerate(("not_hit", "hit", "not_hit"))]
        q += [pred("mA", "q", "Q-GD", "glass_door", f"glass_door:{E}:{n}", "photos", {"sun": sun, "rain": "not_hit"}, s)
              for n, sun in ((6, "hit"), (7, "not_hit")) for s in range(3)]
        # door state: the open door answered ajar (not closed: right; exact: wrong); the closed one closed, open, closed
        q += [pred("mA", "q", "Q-DS", "door_state", f"door_state:{E}:12", "photos", {"answer": "ajar"}, s) for s in range(3)]
        q += [pred("mA", "q", "Q-DS", "door_state", f"door_state:{E}:6", "photos", {"answer": v}, s)
              for s, v in enumerate(("closed", "open", "closed"))]
        fx.write_run("questions", "mA", "main", q)
        # text-only arm of the question sets (variant text_only, condition text): only the spill items, always "stays"
        fx.write_run("questions", "mA", "text_only",
                     [pred("mA", "q", "Q-SP", "spill", f"spill:{E}:{k}", "text", {"answer": "stays_on_surface"}, s, variant="text_only")
                      for k in range(4) for s in range(3)])
        # robustness variants of S1-A for two models: paraphrase, stability, anchor
        for m, mats in (("mA", {"p1": "wood", "p2": "glass"}), ("mB", {"p1": "glass", "p2": "glass"})):
            for v in ("paraphrase:1", "stability:1", "anchor:start", "anchor:end"):
                rows_ = [pred(m, "s1", "S1-A", "A", s, "A", {"material": mm, "reflectance": "non_reflective"}, variant=v)
                         for s, mm in mats.items()]
                fx.write_run("stage1", m, v.replace(":", "_"), rows_)
        cls.res = fx.score(reference="mB")

    @classmethod
    def tearDownClass(cls):
        cls.fx.tmp.cleanup()

    def ex(self, *path):
        d = self.res["experiments"]
        for p in path:
            d = d[p]
        return d

    # Stage 1
    def test_s1_material(self):
        m = self.ex("S1-A", "configs", "mA", "material")
        # scored test points with a material: p1..p7 (p8 none, p9 dev); right: p1, p2, p5, p6 -> 4/7
        self.assertEqual(m["cells"], 7)
        self.assertAlmostEqual(m["overall"]["value"], 4 / 7)
        self.assertAlmostEqual(m["coverage"], 6 / 7)                 # p3 cannot_tell
        self.assertAlmostEqual(m["answered_acc"]["value"], 4 / 6)
        self.assertAlmostEqual(m["abstain_rate"], 1 / 7)
        # laminate / plastic merged: p4 (laminate, answered plastic) and p7 (plastic, answered laminate) become right
        self.assertAlmostEqual(self.ex("S1-A", "configs", "mA", "material_laminate_plastic_merged", "overall", "value"), 6 / 7)
        # eyes-off subset: p3 (cannot_tell) and p4 (wrong) -> 0
        self.assertAlmostEqual(self.ex("S1-A", "configs", "mA", "material_eyes_off_True", "overall", "value"), 0.0)
        # original key: p3's original label drywall merges to the same option; same score
        self.assertAlmostEqual(self.ex("S1-A", "configs", "mA", "material_original_key", "overall", "value"), 4 / 7)

    def test_s1_reflectance(self):
        r = self.ex("S1-A", "configs", "mA", "reflectance")
        # p1..p8 (8 cells): reflective p2, p4, p5 -> recalled p4, p5 (2/3); non-reflective p1, p3, p6, p7, p8 -> p6 cannot_tell (4/5)
        self.assertEqual(r["cells"], 8)
        self.assertAlmostEqual(r["balanced"]["value"], (2 / 3 + 4 / 5) / 2)
        self.assertAlmostEqual(self.ex("S1-A", "configs", "mA", "reflective_recall", "value"), 2 / 3)

    def test_s1_physics(self):
        t = self.ex("S1-P", "configs", "mA")
        # clear-cut thermal: p1 med (ok), p2 high (ok), p3 med (CT), p5 high (answered medium), p6 med (answered high)
        self.assertAlmostEqual(t["thermal_clear_cut"]["overall"]["value"], 2 / 5)
        # all items incl. borderline p4 [low, medium] answered low (accepted)
        self.assertAlmostEqual(t["thermal_all"]["overall"]["value"], 3 / 6)
        self.assertAlmostEqual(t["thermal_borderline"]["overall"]["value"], 1.0)
        k = t["thermal_clear_cut_kappa"]
        self.assertAlmostEqual(k["off_by_one"], 2 / 4)              # p5 and p6 among 4 answered
        h = t["heat_capacity_estimate"]
        # numbers: p1 1.0 in [0.8,1.2]; p2 2.1 in; p4 0.5 vs [0.6,0.9]; p5 8.0 vs [3.0,3.9]; p6 1.5 in; p3 null
        self.assertAlmostEqual(h["numeric_share"], 5 / 6)
        errs = sorted([0, 0, 0, math.log10(0.6 / 0.5), math.log10(8.0 / 3.9)])
        self.assertAlmostEqual(h["log10_error_median"], errs[2])
        self.assertAlmostEqual(h["inside_range"]["value"], 3 / 5)
        # band vs own number: p1 medium/1.0 ok; p2 high/2.1 ok; p4 low/0.5 ok; p5 medium/8.0 no; p6 high/1.5 no
        self.assertAlmostEqual(h["band_matches_own_number"], 3 / 5)
        self.assertAlmostEqual(t["thermal_brick"]["overall"]["value"], 0.0)
        self.assertEqual(t["thermal_brick"]["answers"], {"high": 1})

    def test_s1_perception_vs_knowledge(self):
        pk = self.ex("S1 perception vs knowledge", "mA", "thermal_mass")
        # clear-cut with material scored: p1 (m ok, t ok), p2 (ok, ok), p3 (m CT, t CT), p5 (m ok, t wrong), p6 (m ok, t wrong)
        self.assertEqual(pk["n"], 5)
        self.assertEqual(pk["knowledge_errors"], 2)
        self.assertEqual(pk["perception_errors"], 1)
        self.assertAlmostEqual(pk["property_acc_given_material_right"], 2 / 4)

    def test_dev_excluded(self):
        self.assertNotIn("p9", {c.item_id for c in F.s1_cells(F.Keys(self.fx.data, "test"), "S1-A")})
        self.assertEqual({c.item_id for c in F.s1_cells(F.Keys(self.fx.data, "dev"), "S1-A")}, {"p9"})

    # Stage 2
    def test_s2_exposure(self):
        a = self.ex("S2-A", "configs", "mA")
        ak = a["annotator_key"]
        # decidable cells: 7 per table (marker_2.rain undecidable), 2 tables = 14
        self.assertEqual(ak["cells"], 14)
        # open: sample 0 and 2 all 7 right; sample 1 wrong on m3.sun, m3.rain, m4.sun, m4.rain -> mean = (7+3+7)/21
        # sealed: m3 gold not_hit: sample 0 wrong on m3 sun+rain; samples 1, 2 all right -> (5+7+7)/21
        self.assertAlmostEqual(ak["overall"]["value"], ((7 + 3 + 7) + (5 + 7 + 7)) / 42)
        self.assertAlmostEqual(ak["pass_all"]["value"], (3 + 5) / 14)
        # agreement subset: cells tagged agree (m1 sun, m1 rain, m3 sun, m4 rain, m2 sun) x 2 tables
        self.assertEqual(a["agreement_subset"]["cells"], 10)
        # undecidable marker_2.rain: not_sure is right; open samples NS, hit, NS -> 2/3; sealed NS x3 -> 1
        self.assertEqual(a["undecidable"]["cells"], 2)
        self.assertAlmostEqual(a["undecidable"]["not_sure_correct"]["value"], (2 / 3 + 1) / 2)
        # minimal pairs open vs sealed: the key changes for m3 sun and m3 rain
        mp = a["minimal_pairs_open_sealed"]
        self.assertEqual(mp["pairs_key_changes"], 2)
        self.assertAlmostEqual(mp["both_right_where_key_changes"]["value"], (1 / 3 + 1 / 3) / 2)   # samples (0,0),(1,1),(2,2): only s2
        # observed-state bias: sealed cells contradict the open door; where keys differ (m3 sun, m3 rain), answers that
        # equal the open key ("hit"): sample 0 only -> 1/3 each
        ob = a["observed_state_bias"]
        self.assertEqual(ob["cells"], 2)
        self.assertAlmostEqual(ob["share_following_photo"]["value"], 1 / 3)
        b = self.ex("S2-A", "baselines")
        # side rule: indoor not_hit, outdoor hit; right on m1 (2 cells x2 tables), m2.sun (x2); m3 sealed (2) -> 8/14
        self.assertAlmostEqual(b["annotator_key"]["side_rule"]["acc"], 8 / 14)

    def test_s2_geometry_key(self):
        g = self.ex("S2-A", "configs", "mA", "geometry_key")
        # cells with a decided ray label (agree / disagree): m1 x2, m3 x2, m4 x2, m2 sun per table = 7 x 2 tables
        self.assertEqual(g["cells"], 14)

    def test_s2_surface(self):
        p = self.ex("S2-P", "configs", "mA")
        # type: glass ok, plaster group (plaster_lime accepted) ok, concrete ok, metal ok -> 4/4
        self.assertAlmostEqual(p["reference_type"]["overall"]["value"], 1.0)
        # entry: m1 glass_clear_float vs glass_curtain_wall wrong; m3 accepted list ok; m2 ok; m4 wrong -> 2/4
        self.assertAlmostEqual(p["reference_entry"]["overall"]["value"], 0.5)
        # middle level: glass_clear_float and glass_curtain_wall are one group -> m1 right -> 3/4
        self.assertAlmostEqual(p["reference_middle"]["overall"]["value"], 0.75)
        # reflectance: m4 not_sure -> coverage 3/4
        self.assertAlmostEqual(p["reflectance"]["coverage"], 0.75)
        # finish: m3 painted answered coated_sealed wrong; merged: still wrong (painted is not polished/coated)
        self.assertAlmostEqual(p["finish"]["overall"]["value"], 0.75)
        # shelter outdoor (m2 none -> overhead wrong; m4 ok) -> 1/2; indoor 2/2
        self.assertAlmostEqual(p["shelter_outdoor"]["overall"]["value"], 0.5)
        self.assertAlmostEqual(p["shelter_indoor"]["overall"]["value"], 1.0)

    def test_s2_pairwise(self):
        c = self.ex("S2-C", "configs", "mA")
        # pair 3-4 strict per sample: s0 all right, s1 one wrong, s2 all right -> 2/3; pair 1-4 (all about_the_same): the
        # 4-1 presentations answer first -> wrong in every sample -> 0
        self.assertEqual(c["pairs"], 2)
        self.assertAlmostEqual(c["pair_strict"]["value"], (2 / 3 + 0) / 2)
        self.assertAlmostEqual(c["pair_strict_clear"]["value"], 2 / 3)
        self.assertAlmostEqual(c["pair_strict_near_tie"]["value"], 0.0)
        # order consistency over (ask, sample) pairs with both orders: pair 3-4: more s1 inconsistent; pair 1-4: original
        # "first" vs swapped "about_the_same" inconsistent in all 6 -> consistent = 5 of 12
        self.assertAlmostEqual(c["order_consistency"], 5 / 12)
        # negation: pair 3-4: (more, less) per order: original first/second ok x3; swapped second/first ok, s1 first/first
        # not -> 5/6; pair 1-4: original first/first not x3, swapped same/same ok x3 -> 3/6 => 8/12
        self.assertAlmostEqual(c["negation_consistency"], 8 / 12)
        # contradiction: pair 3-4 s1 contradicts; pair 1-4 every sample (claims m4> and m1> / same) -> 4/6
        self.assertAlmostEqual(c["contradiction_rate"], 4 / 6)

    def test_s2_sets(self):
        v = self.ex("S2-V", "configs", "mA")
        self.assertAlmostEqual(v["exact_set"]["overall"]["value"], 1 / 3)
        ss = v["set_scores"]
        # m1: pred {10,11} truth {10}: P .5 R 1 F1 2/3; m3: exact 1/1/1; m6: pred {12} truth {} -> P 0 R 0 F1 0
        self.assertAlmostEqual(ss["precision"], (0.5 + 1 + 0) / 3)
        self.assertAlmostEqual(ss["recall"], (1 + 1 + 0) / 3)
        self.assertAlmostEqual(ss["f1"]["value"], (2 / 3 + 1 + 0) / 3)
        b = self.ex("S2-B", "configs", "mA")
        self.assertAlmostEqual(b["exact_set"]["overall"]["value"], 0.5)
        self.assertAlmostEqual(b["channels"]["rain"]["overall"]["value"], 0.5)
        self.assertAlmostEqual(b["set_scores"]["jaccard"]["value"], (3 / 4 + 1) / 2)
        d = self.ex("S2-D", "configs", "mA")
        self.assertAlmostEqual(d["all"]["balanced"]["value"], 0.5)
        self.assertAlmostEqual(d["always_different"]["acc"], 0.5)

    def test_memory(self):
        m = self.ex("memory", "S2-M guided notes", "M_recall", "mA")
        gap = m["ladder"]["M_oracle - M_note (cost of writing own notes), reference_type"]
        self.assertAlmostEqual(gap["diff"], 0.5)          # oracle 2/2, own notes 1/2 on the same (item, round) cells
        na = self.ex("note_audit", "S2-N", "mA")
        # markers seen by round 3: 7 (frame 1), 6 (frame 2), 3 (frame 3); only 6 has a reference in the fixture:
        # "wooden ... matte" -> type and reflectance correct; 7 (no reference) and 3 (not mentioned) -> absent
        self.assertEqual(na["type"]["counts"], {"correct": 1, "absent": 2})
        self.assertEqual(na["reflectance"]["counts"], {"correct": 1, "absent": 2})
        self.assertEqual(na["marker"]["counts"], {"present": 2, "absent": 1})

    def test_questions(self):
        hs = self.ex("Q-HS", "configs", "mA", "photos")
        # 3-1: first, first, second (gold first) -> 2/3; 1-3: second x3 (gold second) -> 1
        self.assertAlmostEqual(hs["all"]["overall"]["value"], (2 / 3 + 1) / 2)
        self.assertAlmostEqual(hs["pair_strict"]["value"], 2 / 3)
        rs = self.ex("Q-RS", "configs", "mA", "photos")
        self.assertAlmostEqual(rs["yes_rate"], (3 + 0 + 3 + 1) / 12)
        self.assertAlmostEqual(rs["by_grade"]["hard"]["overall"]["value"], 0.0)
        self.assertAlmostEqual(rs["by_grade"]["boundary"]["overall"]["value"], 2 / 3)
        sp = self.ex("Q-SP", "configs", "mA", "photos")
        # gold stays, partly, soaks, stays; answers stays, soaks, soaks, partly -> 2/4
        self.assertAlmostEqual(sp["all"]["overall"]["value"], 0.5)
        self.assertIsNotNone(sp["kappa"]["kappa"])
        self.assertAlmostEqual(self.ex("Q-SP", "baselines", "always_stays_on_surface", "acc"), 0.5)
        gd = self.ex("Q-GD", "configs", "mA", "photos")
        # headline: diverging items 3 (tag) and 6 (gold sun hit, rain not_hit); both fields right per sample: item 3
        # s0 yes, s1 no (rain hit), s2 yes -> 2/3; item 6 -> 1
        self.assertAlmostEqual(gd["diverging_items_both_fields"]["value"], (2 / 3 + 1) / 2)
        self.assertAlmostEqual(gd["diverging_items_both_fields_pass_all"]["value"], 0.5)
        self.assertEqual(gd["diverging_items_both_fields"]["n"], 2)
        self.assertAlmostEqual(gd["fields"]["rain"]["overall"]["value"], (2 / 3 + 1 + 1) / 3)
        self.assertAlmostEqual(gd["not_diverging_cells"]["overall"]["value"], 1.0)
        self.assertEqual(self.ex("Q-GD", "baselines", "diverging"),
                         {"items": 2, "items_all": 3, "tag_vs_gold_disagreements": 0, "source": "diverge"})
        # observed-state bias: the door is photographed open (the S2-A d2 SEALED item contradicts), so the photo answer is
        # their d2 FULLY OPEN key: marker 3 rain = hit, differing from the glass-door key (not_hit); answers not_hit, hit,
        # not_hit -> 1/3 follow the photograph
        self.assertEqual(gd["observed_state_bias"]["cells"], 1)
        self.assertAlmostEqual(gd["observed_state_bias"]["share_following_photo"]["value"], 1 / 3)
        sp_text = self.ex("Q-SP", "configs", "mA", "text")
        self.assertAlmostEqual(sp_text["all"]["overall"]["value"], 0.5)          # always stays: 2 of 4
        gain = self.ex("Q-SP", "configs", "mA", "photo_gain_over_text")
        self.assertAlmostEqual(gain["diff"], 0.0)                                # photos 2/4 vs text 2/4

    def test_comparisons_and_ranks(self):
        comps = [c for c in self.res["comparisons"] if c["experiment"] == "S1-A" and c["metric"].startswith("material")]
        self.assertEqual(len(comps), 1)
        c = comps[0]
        # mA 4/7 vs mB (always wood: p1 only) 1/7
        self.assertAlmostEqual(c["diff"], 3 / 7)
        self.assertIn("p_holm", c)
        self.assertIsNotNone(self.res["ranks"]["S1-A: material accuracy (15 options)"])

    def test_robustness(self):
        rob = self.res["robustness"]["S1-A"]
        w = rob["wording"]["per_config"]["mA"]
        self.assertEqual(set(w["by_wording"]), {"main", "paraphrase:1"})
        st = rob["stability"]["mA"]
        self.assertAlmostEqual(st["change_rate_vs_main"], 0.0)          # same answers as main on p1, p2 (material and reflectance)
        an = rob["anchor"]["mB"]
        self.assertAlmostEqual(an["answers_changed"], 0.0)

    # scoring fixes ------------------------------------------------------------
    def test_s1_two_photo_cells(self):
        """S1-A2 / S1-P2: the two-photo points of the data (p5, p6; not p7, whose marker has no other frame); a point the
        configuration left missing is wrong; the baselines use the same cells (audit_s1 D1, D2)."""
        k = F.Keys(self.fx.data, "test")
        self.assertEqual(k.s1_two_photo, {"p5", "p6"})
        a2 = self.ex("S1-A2")
        self.assertEqual(a2["points"], 2)
        m = a2["configs"]["mA"]["material"]
        self.assertEqual(m["cells"], 2)
        self.assertAlmostEqual(m["overall"]["value"], 0.5)          # p5 right, p6 missing
        self.assertAlmostEqual(m["missing_rate"], 0.5)
        self.assertAlmostEqual(m["coverage"], 0.5)
        self.assertAlmostEqual(a2["baselines"]["material"]["majority"]["acc"], 0.5)   # 2 cells (metal, brick), not 7
        self.assertAlmostEqual(a2["baselines"]["reflectance"]["majority"]["acc"], 0.5)
        ex = {e["name"]: e for e in self.res["exploratory"]}
        # two-photo minus one-photo on p5, p6: (1 - 1 + 0 - 1) / 2
        self.assertAlmostEqual(ex["S1-A2 - S1-A (material), mA"]["diff"], -0.5)

    def test_s1p_circular_eval(self):
        ce = self.res["robustness"]["S1-P"]["circular_eval"]
        a = ce["mA"]
        # thermal: p1 right everywhere; p2 missing in rotation 2 (asked by mB) -> wrong; p5, p6 wrong in main -> 1/4
        self.assertAlmostEqual(a["by_field"]["thermal_mass"]["circular_acc"]["value"], 1 / 4)
        self.assertAlmostEqual(a["by_field"]["thermal_mass"]["main_acc"], 2 / 4)
        # porosity: p1 wrong in rotation 2, p2 wrong in rotation 1, p5 right, p6 right (rotation 2 did not ask it) -> 2/4
        self.assertAlmostEqual(a["by_field"]["porosity"]["circular_acc"]["value"], 2 / 4)
        self.assertAlmostEqual(a["circular_acc"]["value"], 3 / 8)
        self.assertEqual(a["rotations_per_cell"], {2: 6, 1: 2})
        self.assertAlmostEqual(a["clear_cut"]["thermal_mass"]["circular_acc"]["value"], 1 / 4)
        self.assertAlmostEqual(ce["mB"]["circular_acc"]["value"], 1.0)

    def test_door_state_closed_vs_not(self):
        ds = self.ex("Q-DS", "configs", "mA", "photos")
        # main = closed vs not closed: open item answered ajar (right) x3; closed item closed, open, closed -> 2/3
        self.assertAlmostEqual(ds["all"]["overall"]["value"], (1 + 2 / 3) / 2)
        self.assertEqual(ds["all"]["cells"], 2)
        # exact three-way answer (secondary): ajar for open is wrong
        self.assertAlmostEqual(ds["exact_answer"]["overall"]["value"], (0 + 2 / 3) / 2)
        self.assertEqual(self.ex("Q-DS", "role"), "probe")
        self.assertEqual(F.field_value({"answer": "ajar"}, "door_closed"), "not_closed")
        self.assertEqual(F.field_value({"answer": NS}, "door_closed"), NS)

    def test_roles_and_headlines(self):
        ranks = self.res["ranks"]
        self.assertIn("Q-GD: both fields right on the diverging items", ranks)
        self.assertNotIn("Q-GD: accuracy", ranks)
        self.assertIn("Q-HS: pair-level strict accuracy", ranks)              # main family
        self.assertNotIn("Q-SP: balanced accuracy", ranks)                     # descriptive: no headline
        self.assertFalse([c for c in self.res["comparisons"] if c["experiment"] in ("Q-SP", "Q-HOT", "Q-DS", "Q-PA")])
        self.assertEqual(self.ex("Q-SP", "role"), "descriptive")
        self.assertIn("all", self.ex("Q-SP", "configs", "mA", "photos"))     # still reported with its interval
        hc = F.headline_cells(F.Keys(self.fx.data, "test"))
        self.assertEqual(hc["Q-SP: balanced accuracy (descriptive)"][1], "descriptive")
        units, role = hc["Q-GD: both fields right on the diverging items"]
        self.assertEqual((len(units), role), (2, "main"))
        self.assertEqual({c.field for c in hc["Q-DS: accuracy (probe)"][0]}, {"door_closed"})
        # every main headline the scorer registers has the same name in the power structure
        for name in ranks:
            if not name.startswith("S2-M"):
                self.assertIn(name, hc, name)
                self.assertEqual(hc[name][1], "main", name)

    def test_middle_group_and_report_counts(self):
        self.assertEqual(set(F.MIDDLE_GROUPS["gypsum_or_plaster"]), set(C.PAINTED_WALL_ENTRIES))
        self.assertIn("tadelakt", F.MIDDLE_GROUPS["gypsum_or_plaster"])
        rep = F.report(self.res)
        self.assertIn("Counts (units / buildings): material, material bal.", rep)
        self.assertIn("Counts (units / buildings / walks)", rep)
        self.assertIn("## Q-SP (descriptive)", rep)

    def test_baselines_give_numbers(self):
        """final_baselines: every S1-P baseline row has a heat-capacity number (no "null" abstention)."""
        import final_baselines as FB
        old = FB.OUT
        try:
            FB.OUT = self.fx.root / "baselines"
            FB.s1_deterministic(F.Keys(self.fx.data, "test"))
            for name in ("majority", "lookup_gold_material", "object_prior_lookup"):
                rows_ = [json.loads(l) for l in (FB.OUT / name / "stage1" / "predictions.jsonl").read_text().splitlines()]
                nums = [r["answer"]["heat_capacity_estimate"] for r in rows_ if r["experiment"] == "S1-P"]
                self.assertTrue(nums and all(isinstance(x, float) for x in nums), name)
            maj = [json.loads(l) for l in (FB.OUT / "majority" / "stage1" / "predictions.jsonl").read_text().splitlines()]
            p = next(r["answer"] for r in maj if r["experiment"] == "S1-P")
            self.assertEqual(C.vhc_band(p["heat_capacity_estimate"]), p["thermal_mass"])    # the band's representative
        finally:
            FB.OUT = old

    def test_runner_dir_ignored(self):
        labels = {r.label for r in F.discover([self.fx.runs])}
        self.assertEqual(labels, {"mA", "mB"})


class ParityTests(unittest.TestCase):
    """Human-parity splits (exploratory): a fixture with their Stage 1 answers, a Stage 2 layout with one marker's
    dot across the crossing, a recheck log, a paint-rule marker, a d1 FULLY OPEN passage item and Q-PA items; the parity
    block must leave every other key of the result unchanged."""
    PATCH = ("PARITY_S2_EXPORT", "PARITY_S2_LOG", "PARITY_S2_SITE")

    @classmethod
    def setUpClass(cls):
        fx = cls.fx = Fixture()
        cls.saved = {k: getattr(F, k) for k in cls.PATCH}
        src = fx.root / "parity_src"
        src.mkdir()
        # their Stage 1 menus and answers: p1 wall "Wood" (#2), p2 window glass (#1), p3 object typed (no ranked menu),
        # p4 floor laminate (#1), p8 wall typed "granite" (rank 0; no material cell)
        their = {"p1": ("image_class_list", 1, "Wood"), "p2": ("image_class_list", 9, "glass"), "p3": ("other", None, "plaster"),
               "p4": ("image_class_list", 2, "laminate"), "p8": ("image_class_list", 1, "granite")}
        s1 = [json.loads(l) for l in (fx.data / "stage1/answers.jsonl").read_text().splitlines()]
        for r in s1:
            if r["sample_id"] in ("p5", "p6", "p7"):
                r["source"] = "level2_surface"
            if r["sample_id"] == "p2":
                r["human_material"] = "glass"
        jl(fx.data / "stage1/answers.jsonl", s1)
        orig = [json.loads(l) for l in (fx.data / "stage1/answers_original.jsonl").read_text().splitlines()]
        for r in orig:
            if r["sample_id"] in their:
                s, k, v = their[r["sample_id"]]
                r["original_point"] = {"object_name": {"source": s, "mpcat40": k, "value": "x"},
                                       "material": {"source": "recommended_list", "value": v}}
        jl(fx.data / "stage1/answers_original.jsonl", orig)
        # Stage 2: marker 3 (I2) keyed by the paint rule; a d1 FULLY OPEN passage item; their layout: marker 3's dot also
        # drawn in image 7 (across the crossing), marker 1 (I4) only in image 6; recheck: marker 1 d2 open rain changed,
        # marker 3 d2 sealed sun rechecked and kept; no site file (frame sides from the image numbers)
        s2 = [json.loads(l) for l in (fx.data / "stage2/answers.jsonl").read_text().splitlines()]
        for r in s2:
            if r["item_id"] == f"P_surface:{E}:3":
                r["tags"]["paint_rule"] = "painted_wall_or_ceiling_substrate_unseen"
        s2.append({"item_id": f"B_passage:{E}:d1:open", "family": "B_passage", "episode_id": E,
                   "gold": {"passes": ["air", "sunlight", "visible_light"]}, "eligible": {"passes": True}, "tags": {}})
        jl(fx.data / "stage2/answers.jsonl", s2)
        (src / "export.json").write_text(json.dumps({"tasks": {"layout": {"episodes": [{"episode_id": E, "markers": [
            {"id": "I2", "side": "indoor", "anchor_frame": "f05",
             "observations": [{"frame_id": f"f{k:02d}"} for k in (3, 4, 5, 6, 7)]},
            {"id": "I4", "side": "indoor", "anchor_frame": "f06", "observations": [{"frame_id": "f06"}]},
            {"id": "E1", "side": "exterior", "anchor_frame": "f12", "observations": [{"frame_id": "f12"}]},
            {"id": "E4", "side": "exterior", "anchor_frame": "f08", "observations": [{"frame_id": f"f{k:02d}"} for k in (8, 9, 10)]}]}]}}}))
        (src / "export.log.json").write_text(json.dumps({"recheck": {"changes": [
            {"id": f"{E}:exposure:I4:d2:open:rain", "changed": True}, {"id": f"{E}:exposure:I2:d2:sealed:sun", "changed": False},
            {"id": f"{E}:material:I3", "kept": True}]}}))
        F.PARITY_S2_EXPORT = src / "export.json"
        F.PARITY_S2_LOG, F.PARITY_S2_SITE = src / "export.log.json", src / "no_site.json"
        # Q-PA: d1 open rain (key no), d2 open rain (yes), d2 sealed sunlight (yes)
        qi = [json.loads(l) for l in (fx.data / "questions/items.jsonl").read_text().splitlines()]
        qk = [json.loads(l) for l in (fx.data / "questions/answers.jsonl").read_text().splitlines()]
        for d, c, f, g in (("d1", "open", "rain", "no"), ("d2", "open", "rain", "yes"), ("d2", "sealed", "sunlight", "yes")):
            iid = f"passage:{E}:{d}:{c}"
            qi.append({"item_id": iid, "family": "passage", "experiment": "Q-PA", "episode_id": E, "markers": [],
                       "fields": [f], "text": f"question {iid}"})
            qk.append({"item_id": iid, "family": "passage", "experiment": "Q-PA", "episode_id": E, "gold": {f: g},
                       "unscored": {}, "tags": {"direction": d, "condition": c}})
        jl(fx.data / "questions/items.jsonl", qi)
        jl(fx.data / "questions/answers.jsonl", qk)
        # predictions (configuration mA; the answers of EndToEndTests)
        a_ans = {"p1": ("wood", "non_reflective"), "p2": ("glass", "non_reflective"), "p3": (CT, "non_reflective"),
                 "p4": ("plastic", "reflective"), "p5": ("metal", "reflective"), "p6": ("brick", "cannot_tell"),
                 "p7": ("laminate", "non_reflective"), "p8": ("wood", "non_reflective")}
        rows_ = [pred("mA", "s1", "S1-A", "A", s, "A", {"material": m, "reflectance": r}) for s, (m, r) in a_ans.items()]
        p_ans = {"p1": (1.0, "medium", "porous"), "p2": (2.1, "high", "non-porous"), "p3": ("null", CT, "porous"),
                 "p4": (0.5, "low", "porous"), "p5": (8.0, "medium", "non-porous"), "p6": (1.5, "high", "porous")}
        rows_ += [pred("mA", "s1", "S1-P", "P", s, "P", {"heat_capacity_estimate": h, "thermal_mass": t, "porosity": p})
                  for s, (h, t, p) in p_ans.items()]
        fx.write_run("stage1", "mA", "main", rows_)

        def tab(vals):
            return {k: {"sun": v[0], "rain": v[1]} for k, v in vals.items()}
        open_s = [tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("hit", "hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")}),
                  tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("not_hit", "not_hit"), "marker_2": ("hit", "hit"), "marker_4": ("hit", "hit")})]
        open_s.append(open_s[0])
        sealed_s = [tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("hit", "hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")}),
                    tab({"marker_1": ("not_hit", "not_hit"), "marker_3": ("not_hit", "not_hit"), "marker_2": ("hit", NS), "marker_4": ("not_hit", "not_hit")})]
        sealed_s.append(sealed_s[1])
        rows_ = [pred("mA", "s2", "S2-A", "A_exposure", f"A_exposure:{E}:d2:{c}", "thinking", a, s)
                 for c, samples in (("open", open_s), ("sealed", sealed_s)) for s, a in enumerate(samples)]
        p_rows = {1: "glass_clear_float", 3: "plaster_lime", 2: "concrete_pavement", 4: "stainless_steel"}
        rows_ += [pred("mA", "s2", "S2-P", "P_surface", f"P_surface:{E}:{n}", "vision",
                       {"reference_entry": e, "reflectance": "non_reflective", "finish": "untreated", "shelter": "overhead"})
                  for n, e in p_rows.items()]
        for k, ps in (("d1:open", ["air", "visible_light"]), ("d2:open", ["air", "sunlight", "visible_light"]),
                      ("d2:sealed", ["sunlight", "visible_light"])):
            rows_.append(pred("mA", "s2", "S2-B", "B_passage", f"B_passage:{E}:{k}", "thinking", {"passes": ps}))
        fx.write_run("stage2", "mA", "main", rows_)
        q = [pred("mA", "q", "Q-PA", "passage", f"passage:{E}:d1:open", "photos", {"rain": v}, s) for s, v in enumerate(("yes", "yes", "no"))]
        q += [pred("mA", "q", "Q-PA", "passage", f"passage:{E}:d2:open", "photos", {"rain": "yes"}, s) for s in range(3)]
        q += [pred("mA", "q", "Q-PA", "passage", f"passage:{E}:d2:sealed", "photos", {"sunlight": "yes"}, s) for s in range(3)]
        fx.write_run("questions", "mA", "main", q)
        cls.res = fx.score()
        cls.par = cls.res["parity"]["experiments"]

    @classmethod
    def tearDownClass(cls):
        for k, v in cls.saved.items():
            setattr(F, k, v)
        cls.fx.tmp.cleanup()

    def test_s1_glass(self):
        a = self.par["S1-A"]["configs"]["mA"]
        self.assertEqual(set(a), {"reflectance"})     # every Stage 1 point alike: no split by source or annotation
        self.assertNotIn("menu_rank_counts", self.res["parity"])
        # reflectance without glass (p2): reflective p4, p5 recalled; non-reflective p1, p3, p7, p8 ok, p6 cannot_tell
        r = a["reflectance"]
        self.assertAlmostEqual(r["all"]["balanced"]["value"], (2 / 3 + 4 / 5) / 2)
        self.assertAlmostEqual(r["non_glass"]["balanced"]["value"], (1 + 4 / 5) / 2)
        self.assertAlmostEqual(r["reflective_recall_non_glass"]["value"], 1.0)

    def test_s1_painted_union(self):
        p = self.par["S1-P"]["configs"]["mA"]["painted_union"]
        # thermal: p1 ok, p2 ok, p3 (plaster or drywall) cannot_tell, p4 ok, p5 wrong, p6 wrong
        self.assertAlmostEqual(p["thermal_all"]["overall"]["value"], 3 / 6)
        self.assertAlmostEqual(p["thermal_all_without"]["overall"]["value"], 3 / 5)
        self.assertAlmostEqual(p["thermal_union_only"]["overall"]["value"], 0.0)
        self.assertAlmostEqual(p["heat_capacity_estimate"]["numeric_share"], 5 / 6)
        self.assertAlmostEqual(p["heat_capacity_estimate_without"]["numeric_share"], 1.0)
        # same value as the main block on all cells
        self.assertAlmostEqual(p["thermal_all"]["overall"]["value"],
                               self.res["experiments"]["S1-P"]["configs"]["mA"]["thermal_all"]["overall"]["value"])

    def test_s2a_dot_and_recheck(self):
        a = self.par["S2-A"]["configs"]["mA"]
        # dot across: marker 3 only; its 4 cells each 2/3 right; agreement part: sun open (hit) and sun sealed (not_hit)
        self.assertEqual(a["projected_dot:yes"]["annotator_key"]["cells"], 4)
        self.assertAlmostEqual(a["projected_dot:yes"]["annotator_key"]["overall"]["value"], 2 / 3)
        self.assertEqual(a["projected_dot:yes"]["agreement_subset"]["cells"], 2)
        self.assertEqual(a["projected_dot:no"]["annotator_key"]["cells"], 10)
        rc = a["recheck"]
        self.assertAlmostEqual(rc["agreement_subset"]["balanced"]["value"], (8 / 9 + 19 / 21) / 2)
        self.assertAlmostEqual(rc["agreement_subset"]["balanced"]["value"],
                               self.res["experiments"]["S2-A"]["configs"]["mA"]["agreement_subset"]["balanced"]["value"])
        self.assertEqual(rc["without_changed"]["cells"], 9)
        self.assertAlmostEqual(rc["without_changed"]["balanced"]["value"], 8 / 9)
        self.assertEqual(rc["changed_only"]["cells"], 1)
        self.assertAlmostEqual(rc["changed_only"]["overall"]["value"], 1.0)
        self.assertEqual(rc["without_rechecked"]["cells"], 8)
        self.assertAlmostEqual(rc["without_rechecked"]["balanced"]["value"], (14 / 15 + 8 / 9) / 2)

    def test_s2p_dot_and_key_source(self):
        p = self.par["S2-P"]["configs"]["mA"]
        self.assertEqual(p["key:paint_rule"]["type"]["cells"], 1)                     # marker 3 (plaster_lime accepted)
        self.assertAlmostEqual(p["key:paint_rule"]["entry"]["overall"]["value"], 1.0)
        self.assertEqual(p["key:her_entry"]["type"]["cells"], 3)
        self.assertAlmostEqual(p["key:her_entry"]["type"]["overall"]["value"], 1.0)
        self.assertAlmostEqual(p["key:her_entry"]["entry"]["overall"]["value"], 1 / 3)   # glass and steel entries wrong
        self.assertAlmostEqual(p["key:her_entry"]["middle"]["overall"]["value"], 2 / 3)  # clear glass group right
        self.assertEqual(p["projected_dot:yes"]["type"]["cells"], 1)
        self.assertAlmostEqual(p["projected_dot:no"]["entry"]["overall"]["value"], 1 / 3)

    def test_passage_without_d1_open(self):
        b = self.par["S2-B"]["configs"]["mA"]
        # sunlight passes in all 3 items; the model leaves it out from above (d1 open)
        self.assertAlmostEqual(b["channel:sunlight"]["all"]["balanced"]["value"], 2 / 3)
        self.assertAlmostEqual(b["channel:sunlight"]["without_d1_open"]["balanced"]["value"], 1.0)
        self.assertAlmostEqual(b["channel:sunlight"]["d1_open_only"]["overall"]["value"], 0.0)
        self.assertAlmostEqual(b["channel:rain"]["d1_open_only"]["overall"]["value"], 1.0)
        self.assertEqual(b["channel:rain"]["without_d1_open"]["cells"], 2)
        self.assertEqual(set(b["channel:air"]), {"all"})                                # air kept whole
        q = self.par["Q-PA"]["configs"]["mA"]
        self.assertAlmostEqual(q["channel:rain"]["all"]["balanced"]["value"], (1 / 3 + 1) / 2)
        self.assertAlmostEqual(q["channel:rain"]["without_d1_open"]["balanced"]["value"], 1.0)
        self.assertAlmostEqual(q["channel:rain"]["d1_open_only"]["overall"]["value"], 1 / 3)
        self.assertEqual(q["channel:sunlight"]["d1_open_only"], None)                   # Q-PA asks no sunlight from above

    def test_s2v_label_and_report(self):
        v = self.par["S2-V"]
        # marker 3 seen in images 7, 8, 9 (dot drawn in 7), marker 1 in image 10 (no dot)
        self.assertEqual((v["dot_frames"], v["visible_frames"]), (1, 4))
        self.assertIn("Q-RS is the parity measure", v["label"])
        rep = F.report(self.res)
        self.assertIn("## Human-parity splits (exploratory)", rep)
        self.assertNotIn("menu choice", rep)
        self.assertIn("### S2-B: channels without the d1 FULLY OPEN sunlight / rain cells", rep)
        self.assertIn(v["label"], rep)
        # every pre-existing section comes first: the report without the parity block is a prefix
        base = F.report({k: v_ for k, v_ in self.res.items() if k != "parity"})
        self.assertTrue(rep.startswith(base))

    def test_parity_changes_nothing_else(self):
        keys = F.Keys(self.fx.data, "test")
        preds = F.Predictions(F.discover([self.fx.runs]))
        without = F.Scorer(keys, preds).run(parity=False)
        self.assertNotIn("parity", without)
        dump = lambda r: json.dumps(r, sort_keys=True, default=F._json_default)
        self.assertEqual(dump(without), dump({k: v for k, v in self.res.items() if k != "parity"}))


class NoteCoderTests(unittest.TestCase):
    def test_patterns(self):
        ref = {"type": "plaster_gypsum", "reflectance": "non_reflective"}
        cases = [("Marker 3: Wall surface (plaster/paint), indoor.", 3, "plaster_gypsum", None),
                 ("Markers: 1 (carpet, indoor); 2 (plaster wall, matte, under roof); 4 (tile)", 2, "plaster_gypsum", "non_reflective"),
                 ("White plaster ceiling with molding (marker 2, plaster). Glass cabinet panel (marker 5, glass).", 2, "plaster_gypsum", None),
                 ("Image 6: wooden cabinet (marker 6), painted ceiling (marker 3), white concrete column (marker 1).", 3, None, None),
                 ("- 7 (ceiling beam): engineered_wood, rough, under roof.", 7, "wood_bamboo", None),
                 ("Markers: 1) metal frame; 2) beige wall (matte paint); 3) Ceiling vent (gypsum board, matte)", 3, "plaster_gypsum", "non_reflective"),
                 ("**3-4**: Engineered wood ceiling (under roof).", 4, "wood_bamboo", None),
                 ("1: Beige plaster wall. 2: Exposed hardwood_oak beams. 3: Steel frame.", 2, "wood_bamboo", None),
                 ("Marker 5: Dark hardwood floor (glossy), under roof.", 5, "wood_bamboo", "reflective"),
                 ("Marker 2: wall, not shiny, painted.", 2, None, "non_reflective"),
                 ("No markers are visible yet.", 4, None, None)]
        for text, n, t, r in cases:
            c = F.code_note(text, n, ref)
            self.assertEqual((c.get("coded_type"), c.get("coded_reflectance")), (t, r), text)
        self.assertEqual(F.code_note("No markers.", 4, ref)["marker"], "absent")

    def test_hand_checked_sample(self):
        """Agreement with the hand-coded validation samples (results/scores/note_coder_validation.json)."""
        path = NEW / "results/scores/note_coder_validation.json"
        if not path.exists():
            self.skipTest("validation sample not built")
        doc = json.loads(path.read_text())
        for seed, rows_ in doc["samples"].items():
            agree = {"marker": 0, "type": 0, "reflectance": 0}
            for r in rows_:
                c = F.code_note(r["text"], r["marker"], {})
                agree["marker"] += c["marker"] == r["hand"]["marker"]
                agree["type"] += c.get("coded_type") == r["hand"]["type"]
                agree["reflectance"] += c.get("coded_reflectance") == r["hand"]["reflectance"]
            for k, v in agree.items():
                self.assertGreaterEqual(v / len(rows_), 0.9, f"sample {seed} {k}")


class StatsTests(unittest.TestCase):
    def test_wilson_and_multiplicity(self):
        lo, hi = S.wilson(81, 263)
        self.assertAlmostEqual(lo, 0.2553, delta=5e-4)
        self.assertAlmostEqual(hi, 0.3662, delta=5e-4)
        self.assertEqual([round(x, 4) for x in S.holm([0.01, 0.04, 0.03, 0.005])], [0.03, 0.06, 0.06, 0.02])
        self.assertEqual([round(x, 4) for x in S.benjamini_hochberg([0.01, 0.04, 0.03, 0.005])], [0.02, 0.04, 0.04, 0.02])

    def test_hierarchical(self):
        from scipy.stats import beta
        h = S.hier_proportion(np.r_[np.ones(30), np.zeros(70)], np.ones(100))
        b = beta(31, 71).interval(0.95)
        self.assertAlmostEqual(h["ci"][0], b[0], delta=0.02)
        self.assertAlmostEqual(h["ci"][1], b[1], delta=0.02)
        clustered = S.hier_proportion(np.r_[np.full(10, 20.0), np.zeros(10)], np.full(20, 20.0))
        w = S.wilson(200, 400)
        self.assertGreater(clustered["ci"][1] - clustered["ci"][0], 2 * (w[1] - w[0]))
        p = S.hier_paired(np.full(30, 4.0), np.full(30, 1.0), np.full(30, 12.0))
        self.assertGreater(p["ci"][0], 0)
        self.assertLess(p["p_two_sided"], 0.01)

    def test_bootstrap_paired_and_ranks(self):
        rng = np.random.default_rng(1)
        cl = np.repeat(np.arange(30), 10)
        a = (rng.random(300) < 0.8).astype(float)
        b = (rng.random(300) < 0.5).astype(float)
        d = S.summarize_paired(a, b, cl, B=500)
        self.assertGreater(d["ci"][0], 0)
        self.assertGreater(d["boot_ci"][0], 0)
        rs = S.Resampler(cl, B=300)
        ri = S.rank_intervals({"a": rs.distribution(lambda ix: float(a[ix].mean())),
                               "b": rs.distribution(lambda ix: float(b[ix].mean()))})
        self.assertEqual(ri["a"]["rank_ci"], [1, 1])

    def test_power_monotone(self):
        sizes = [10] * 40
        lo = S.power_curve(sizes, 0.2, 0.05, deltas=[0.02], sims=60, B=200)["curve"][0][1]
        hi = S.power_curve(sizes, 0.2, 0.05, deltas=[0.15], sims=60, B=200)["curve"][0][1]
        self.assertLess(lo, hi)
        self.assertGreater(hi, 0.8)




if __name__ == "__main__":
    unittest.main()
