#!/usr/bin/env python3
"""Offline invariants of scripts/final_questions.py (no server, no API).

One provisional build (stand-ins only for inputs that do not exist yet) goes to a temporary directory in the scratch
area; every test reads it. Keys are re-derived here from the annotator's complete Stage 2 file, independently of the
builder's code paths where that is possible.

  $PY -m unittest tests.test_final_questions -v
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as F  # noqa: E402
import final_questions as Q  # noqa: E402

NS = Q.NS


def rows(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (Q.F.SITE_L2 / "data/geometry").is_dir():
            raise unittest.SkipTest("the question build needs the mesh-derived walk geometry "
                                    "(data/annotation_tasks/stage2/data/geometry/*.npz): see provenance/")
        Q.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="test_final_q_", dir=Q.SCRATCH))
        cls.data = Q.build(cls.tmp / "q", provisional=True)
        cls.items = rows(cls.data / "items.jsonl")
        cls.keys = {k["item_id"]: k for k in rows(cls.data / "answers.jsonl")}
        cls.by_fam = defaultdict(list)
        for it in cls.items:
            cls.by_fam[it["family"]].append((it, cls.keys[it["item_id"]]))
        cls.their = {e["episode_id"]: e for e in json.loads(F.ANN_S2.read_text())["episodes"]}
        cls.eps = {e["episode_id"]: e for e in json.loads((Q.SRC / "episodes.json").read_text())}
        cls.num = {(eid, mk["number"]): mid for eid, ep in cls.eps.items() for mid, mk in ep["markers"].items()}
        cls.D = Q.load_set(cls.data)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ── the set as a whole ────────────────────────────────────────────────────
    def test_checks_pass(self):
        self.assertEqual(Q.check_set(self.data), [])

    def test_every_family_present(self):
        self.assertEqual(set(self.by_fam), set(F.Q_FAMILIES))

    def test_no_answer_in_items(self):
        for it in self.items:
            self.assertFalse({"gold", "tags", "unscored", "split", "robustness"} & set(it), it["item_id"])
            blob = json.dumps(it)
            self.assertNotIn("her_", blob)

    def test_options_shuffled_not_sure_last_and_gold_listed(self):
        for it in self.items:
            k = self.keys[it["item_id"]]
            for f in it["fields"]:
                self.assertEqual(it["options"][f][-1], NS)
                self.assertEqual(Q.shuffled(list(it["option_text"][f]), it["item_id"], f), it["options"][f])
                if f in k["gold"]:
                    self.assertIn(k["gold"][f], it["options"][f][:-1])
                for o in it["options"][f]:
                    self.assertIn(it["option_text"][f][o], it["text"])

    def test_image_phrases(self):
        bad = re.compile(r"Images \d+\)|Images \d+(?![\d,]| and)")
        for it in self.items:
            self.assertIsNone(bad.search(it["text"]), it["item_id"])
            self.assertNotIn("paint or thin coating", it["text"])
            self.assertNotIn("CLOSED", it["text"])

    def test_max_tokens(self):
        self.assertTrue(all(it["max_tokens"] == F.S2_REASONING_CAP + 200 for it in self.items))

    def test_system_text_has_no_paint_entries(self):
        s = (self.data / "system.txt").read_text()
        for e in F.PAINT_ENTRIES:
            self.assertNotIn(e, s)
        self.assertIn("gypsum_board", s)

    def test_scenario_definitions_are_the_main_runs(self):
        for fam in ("passage", "glass_door", "hot_in_sun", "warm_after_dark"):
            for it, _ in self.by_fam[fam]:
                ep = self.eps[it["episode_id"]]
                defs = Q.V5.V5_DEFINITIONS.format(open=ep["condition_text"]["open"], sealed=ep["condition_text"]["sealed"])
                self.assertTrue(it["text"].startswith(defs), it["item_id"])
                self.assertIn("- SEALED: Close and tightly seal", it["text"])
                self.assertIn("answer not_sure for it.", it["text"])
                self.assertIn(Q.V5.GLASS_LINE.strip(), it["text"])

    def test_pairs_both_orders(self):
        flip = {"first": "second", "second": "first", "about_the_same": "about_the_same"}
        for fam in Q.PAIR_FAMILIES:
            groups = defaultdict(list)
            for it, k in self.by_fam[fam]:
                groups[k["tags"]["pair_key"]].append((it, k))
            self.assertTrue(groups, fam)
            for pk, two in groups.items():
                self.assertEqual(len(two), 2, pk)
                (a, ka), (b, kb) = two
                self.assertEqual(a["markers"], b["markers"][::-1])
                self.assertEqual(flip[ka["gold"]["answer"]], kb["gold"]["answer"])
                self.assertEqual({ka["tags"]["order"], kb["tags"]["order"]}, {"original", "swapped"})

    # ── keys re-derived ───────────────────────────────────────────────────────
    def _ref(self, eid, n):
        s = self.their[eid]["answers"]["surfaces"][self.num[(eid, n)]]
        hier = json.loads(F.HIERARCHY.read_text())["materials"]
        e = s.get("hierarchy_id") if s.get("hierarchy_id") in hier else None
        return F.paint_rule(e, s.get("substrate_known"), s.get("substrate_hierarchy_id"), s.get("object_name")), s

    def test_range_pair_keys(self):
        """Q-HS: lower heat capacity rises more; Q-HOT: lower solar reflectance hotter; Q-WARM: higher heat capacity
        warmer; overlap -> about_the_same (near_tie). Ranges recomputed from the references."""
        ranges = Q.load_inputs(True)["ranges"]
        field = {"heating_sameside": "vhc_range", "hot_in_sun": "sr_range", "warm_after_dark": "vhc_range"}
        for fam, fld in field.items():
            for it, k in self.by_fam[fam]:
                x, y = it["markers"]
                rx = F.union_range(self._ref(it["episode_id"], x)[0]["accepted"], fld, ranges)
                ry = F.union_range(self._ref(it["episode_id"], y)[0]["accepted"], fld, ranges)
                rel = F.relation(rx, ry)
                if fam == "hot_in_sun":
                    self.assertNotEqual(rel, "overlap", it["item_id"])      # Q-HOT keys clear pairs only
                if rel == "overlap":
                    want = "about_the_same"
                elif fam == "warm_after_dark":
                    want = "second" if rel == "a_lower" else "first"
                else:
                    want = "first" if rel == "a_lower" else "second"
                self.assertEqual(k["gold"]["answer"], want, it["item_id"])
                self.assertEqual(k["tags"]["kind"], "near_tie" if rel == "overlap" else "clear")

    def test_heating_direction_physical(self):
        """QC finding (v5 bug): with equal volumes and equal heat, the LOWER volumetric heat capacity rises more. On every
        clear Q-HS pair the answer names the marker whose whole range lies below the other's; Q-WARM names the higher."""
        ranges = Q.load_inputs(True)["ranges"]
        rng = lambda eid, n: F.union_range(self._ref(eid, n)[0]["accepted"], "vhc_range", ranges)
        checked = 0
        for fam, lower_wins in (("heating_sameside", True), ("warm_after_dark", False)):
            for it, k in self.by_fam[fam]:
                if k["tags"]["kind"] != "clear":
                    continue
                x, y = it["markers"]
                rx, ry = rng(it["episode_id"], x), rng(it["episode_id"], y)
                win = x if k["gold"]["answer"] == "first" else y
                lose = y if win == x else x
                rw, rl = (rx, ry) if win == x else (ry, rx)
                self.assertTrue(rw[1] < rl[0] if lower_wins else rw[0] > rl[1], (it["item_id"], rx, ry))
                checked += 1
        self.assertGreater(checked, 100)
        # a known pair from the frozen catalogue: carpet (0.25-0.40) warms more than porcelain tile (1.93-2.06)
        carpet, tile = ranges["carpet"]["vhc_range"], ranges["ceramic_tile_porcelain"]["vhc_range"]
        self.assertEqual(F.relation(carpet, tile), "a_lower")

    def test_paint_convention_stated(self):
        for fam in ("sametype_sameside", "heating_sameside", "warm_after_dark"):
            for it, _ in self.by_fam[fam]:
                self.assertEqual(it["text"].count(F.PAINTED_WALL_CONVENTION), 1, it["item_id"])
        ctx = Q.Context(self.D, "text_only", False, True)
        for fam in ("sametype_sameside", "heating_sameside", "warm_after_dark"):
            it = self.by_fam[fam][0][0]
            self.assertIn(F.PAINTED_WALL_CONVENTION, ctx.request(it)["blocks"][-1]["text"])

    def test_hot_in_sun_every_clear_pair(self):
        """Every same-side clear pair of sunlit, consequence_ok markers is asked, per direction, both orders."""
        W = Q.Walks(Q.load_inputs(True))
        want = set()
        for eid in W.eps:
            if not W.gate_ok(eid, "hot_in_sun"):
                continue
            for d in ("d1", "d2"):
                ok = [v for v in W.markers(eid) if v["reach"][d]["open"]["sun"] == "yes"
                      and W.final_cell(f"A_exposure:{eid}:{d}:open", f"marker_{v['n']}", "sun", expect="hit")
                      and F.consequence_ok(v["ref"], v["finish"], family="hot_in_sun") and W.range_of(v, "sr_range")]
                for a in ok:
                    for b in ok:
                        if a["n"] != b["n"] and a["side"] == b["side"] and \
                                F.relation(W.range_of(a, "sr_range"), W.range_of(b, "sr_range")) != "overlap":
                            want.add(f"hot_in_sun:{eid}:{d}:{a['n']}-{b['n']}")
        self.assertEqual({it["item_id"] for it, _ in self.by_fam["hot_in_sun"]}, want)

    def test_qc_removed_markers_and_cells_absent(self):
        rem = json.loads(F.QC_REMOVALS.read_text()) if F.QC_REMOVALS.exists() else {}
        gone = set()
        for key in rem.get("stage2_markers", {}):
            eid, _, m = key.rpartition(":")
            mid = m if m in self.eps[eid]["markers"] else self.num[(eid, int(m))]
            gone.add((eid, self.eps[eid]["markers"][mid]["number"]))
        cells = {(iid.split(":")[1], int(iid.split(":")[2]), c) for iid, cs in rem.get("stage2_cells", {}).items() for c in cs}
        for it, k in zip(self.items, [self.keys[i["item_id"]] for i in self.items]):
            for n in it["markers"]:
                self.assertNotIn((it["episode_id"], n), gone, it["item_id"])
                if it["family"] == "shinier":
                    self.assertNotIn((it["episode_id"], n, "reflectance"), cells, it["item_id"])
                if it["family"] == "point_obstruction":
                    self.assertNotIn((it["episode_id"], n, "shelter"), cells, it["item_id"])
            self.assertTrue(k["gold"], it["item_id"])                 # no item without a scored field

    def test_substrate_final_types(self):
        for it, k in self.by_fam["substrate"]:
            self.assertIn(k["gold"]["answer"], F.FINAL_TYPES)
            self.assertNotIn("paint_coating", it["options"]["answer"])

    def test_consequence_selection(self):
        for fam in ("hot_in_sun", "warm_after_dark"):
            for it, k in self.by_fam[fam]:
                d = k["tags"]["direction"]
                sides = set()
                for n in it["markers"]:
                    ref, s = self._ref(it["episode_id"], n)
                    self.assertEqual(s["reachable"][d]["open"]["sun"], "yes", it["item_id"])
                    self.assertTrue(F.consequence_ok(ref, s.get("finish"), family=fam), it["item_id"])
                    if fam == "hot_in_sun":
                        self.assertNotEqual(s.get("finish"), "painted")
                    sides.add(self.eps[it["episode_id"]]["markers"][self.num[(it["episode_id"], n)]]["side"])
                self.assertEqual(len(sides), 1, it["item_id"])

    def test_passage_keys(self):
        for it, k in self.by_fam["passage"]:
            _, eid, d, c = it["item_id"].split(":")
            raw = self.their[eid]["checks"]["opening_passage"][d][c]
            passes = set() if raw == ["none"] else set(raw)
            for f, g in k["gold"].items():
                self.assertEqual(g, "yes" if f in passes else "no", it["item_id"])
            self.assertIn(f"Opening condition: {'FULLY OPEN' if c == 'open' else 'SEALED'}.", it["text"])

    def test_glass_door_keys(self):
        for it, k in self.by_fam["glass_door"]:
            eid, n = it["episode_id"], it["markers"][0]
            reach = self.their[eid]["answers"]["surfaces"][self.num[(eid, n)]]["reachable"]["d2"]
            hit = {"yes": "hit", "no": "not_hit"}
            self.assertEqual(k["gold"]["sun"], hit[reach["open"]["sun"]])
            self.assertEqual(k["gold"]["rain"], hit[reach["sealed"]["rain"]])
            self.assertEqual(k["tags"]["diverge"], k["gold"]["sun"] != k["gold"]["rain"])
            self.assertIn(self.their[eid]["answers"]["boundary"]["pane_transparency"], ("opaque", "obscured"))
        self.assertTrue(any(k["tags"]["diverge"] for _, k in self.by_fam["glass_door"]))

    def test_spill_keys(self):
        ranges = Q.load_inputs(True)["ranges"]
        c = Counter()
        for it, k in self.by_fam["spill"]:
            ref, s = self._ref(it["episode_id"], it["markers"][0])
            self.assertNotIn("water_surface", ref["accepted"])
            fin = s["finish"]
            self.assertIn((s.get("object_name") or "").strip().lower(), Q.SPILL_SURFACES, it["item_id"])
            if fin in ("untreated", "other"):
                self.assertFalse(any(ranges[e].get("porosity_borderline") for e in ref["accepted"]), it["item_id"])
            if fin in ("glazed", "polished", "coated_sealed", "painted"):
                want = "stays_on_surface"
            elif fin == "fabric":
                want = "soaks_in"
            else:
                self.assertIn(fin, ("untreated", "other"))
                (p,) = {ranges[e]["porosity_final"] for e in ref["accepted"]}
                want = {"porous": "soaks_in", "semi-porous": "partly", "non-porous": "stays_on_surface"}[p]
            self.assertEqual(k["gold"]["answer"], want, it["item_id"])
            c[want] += 1
        # every eligible marker is asked (no class subsampling): recount the eligible pool independently
        failed = {tuple(x.split(":")) for x in self.D["manifest"]["failed_markers"]}
        rem = json.loads(F.QC_REMOVALS.read_text()) if F.QC_REMOVALS.exists() else {}
        removed = {tuple(k.rsplit(":", 1)) for k in rem.get("stage2_markers", {})}
        want_ids = set()
        for eid, rec in self.their.items():
            for mid, s in rec["answers"]["surfaces"].items():
                if (eid, mid) in failed or (eid, mid) in removed or eid in rem.get("stage2_episodes", {}):
                    continue
                ref, _ = self._ref(eid, self.eps[eid]["markers"][mid]["number"])
                if not ref["accepted"] or "water_surface" in ref["accepted"]:
                    continue
                if (s.get("object_name") or "").strip().lower() not in {"floor", "carpet", "rug", "stairs", "counter",
                                                                        "ground", "deck", "table", "desk", "shelf",
                                                                        "sill", "bench", "steps"}:
                    continue
                fin = s.get("finish")
                if fin in ("untreated", "other"):
                    por = {ranges[e]["porosity_final"] for e in ref["accepted"]}
                    if len(por) != 1 or any(ranges[e].get("porosity_borderline") for e in ref["accepted"]):
                        continue
                elif fin not in ("glazed", "polished", "coated_sealed", "painted", "fabric"):
                    continue
                want_ids.add(f"spill:{eid}:{self.eps[eid]['markers'][mid]['number']}")
        self.assertEqual({it["item_id"] for it, _ in self.by_fam["spill"]}, want_ids)
        self.assertGreater(c["stays_on_surface"], c["soaks_in"] + c["partly"])
        self.assertGreater(c["soaks_in"], 0)
        man = self.D["manifest"]["spill"]
        self.assertFalse(set(man["object_names_asked"]) - Q.SPILL_SURFACES)
        self.assertFalse(set(man["object_names_left_out"]) & Q.SPILL_SURFACES)
        self.assertFalse({"wall", "ceiling", "door", "window"} & set(man["object_names_asked"]))

    def test_shinier_keys_and_anchor_frames(self):
        lay = {e["episode_id"]: e for e in json.loads((F.SITE_L2 / "collection-tasks.json").read_text())["layout"]["episodes"]}
        for it, k in self.by_fam["shinier"]:
            x, y = it["markers"]
            refl = {n: self._ref(it["episode_id"], n)[1]["reflectance"] for n in (x, y)}
            self.assertEqual(set(refl.values()), {"reflective", "non_reflective"})
            self.assertEqual(k["gold"]["answer"], "first" if refl[x] == "reflective" else "second")
            anchors = {m["id"]: int(m["anchor_frame"][1:]) for m in lay[it["episode_id"]]["markers"]}
            for n in (x, y):
                self.assertIn(f"marker {n} looks in Image {anchors[self.num[(it['episode_id'], n)]]}", it["text"])

    def test_shinier_stereotype(self):
        """Review p.20: every pair whose material stereotype gives the wrong answer (conflict: reflective marker of a
        usually-matte type vs non-reflective glass / ceramic / metal) or none (uninformative) is built; tags re-derived
        from the paint-rule types."""
        matte = {"wood_bamboo", "stone", "concrete_cement", "plaster_gypsum", "textile_soft", "earth", "brick_fired_clay",
                 "insulation_cork"}
        shiny = {"glass", "ceramic_tile", "metal"}

        def cat(eid, r, n):
            R, N = self._ref(eid, r)[0]["type"], self._ref(eid, n)[0]["type"]
            return ("conflict" if R in matte and N in shiny else "consistent" if R in shiny and N in matte else
                    "uninformative" if (R in matte and N in matte) or (R in shiny and N in shiny) else "unknown")
        built = set()
        for it, k in self.by_fam["shinier"]:
            x, y = it["markers"]
            r, n = (x, y) if k["gold"]["answer"] == "first" else (y, x)
            self.assertEqual(k["tags"]["stereotype"], cat(it["episode_id"], r, n), it["item_id"])
            self.assertEqual(k["tags"]["stereotype_conflict"], k["tags"]["stereotype"] == "conflict")
            built.add((it["episode_id"], frozenset((x, y))))
        W = Q.Walks(Q.load_inputs(True))
        want = Counter()
        for eid in W.eps:
            if eid in W.removed_walks:
                continue
            ms = [v for v in W.markers(eid) if v["reflectance"] in ("reflective", "non_reflective")
                  and W.final_cell(f"P_surface:{eid}:{v['n']}", "reflectance", expect=v["reflectance"])]
            for a in ms:
                for b in ms:
                    if a["reflectance"] == "reflective" and b["reflectance"] == "non_reflective":
                        c = cat(eid, a["n"], b["n"])
                        if c in ("conflict", "uninformative"):
                            want[c] += 1
                            self.assertIn((eid, frozenset((a["n"], b["n"]))), built, (eid, a["n"], b["n"], c))
        self.assertGreaterEqual(want["conflict"], 1)

    def test_sametype_keys(self):
        for it, k in self.by_fam["sametype_sameside"]:
            t = [self._ref(it["episode_id"], n)[0]["type"] for n in it["markers"]]
            self.assertNotIn(None, t)
            self.assertEqual(k["gold"]["answer"], "same" if t[0] == t[1] else "different")
            self.assertIn("Material types: " + F.TYPE_LIST_TEXT + ".", it["text"])

    def test_reseen_ring(self):
        grades = Counter()
        for it, k in self.by_fam["reseen_ring"]:
            eid, n = it["episode_id"], it["markers"][0]
            raw = self.their[eid]["checks"]["indoor_visibility"][self.num[(eid, n)]]
            vis = set() if raw == ["none"] else {int(f[1:]) for f in raw}
            g, frame = k["tags"]["grade"], k["tags"]["frame"]
            grades[g] += 1
            self.assertEqual(it["frame_override"]["frame"], frame)
            if g in ("positive", "boundary"):
                self.assertIn(frame, vis, it["item_id"])
            else:
                self.assertNotIn(frame, vis, it["item_id"])
            self.assertEqual(k["gold"]["answer"], "yes" if g == "positive" else "no")
            if g == "boundary":
                cid = f"{eid}:{n}:{frame}"
                self.assertEqual(Q.BOUNDARY_REVIEW[cid][0], "ok")
                self.assertEqual(Q.BOUNDARY_REVIEW[cid][1], k["tags"]["cell"])
            if g == "hard":
                self.assertEqual(k["tags"]["ring_marker_type"], k["tags"]["marker_type"])
            if g == "easy":
                self.assertNotEqual(k["tags"]["ring_marker_type"], k["tags"]["marker_type"])
            for p in (it["frame_override"]["path"], it["frame_override"]["alt_path"]):
                self.assertTrue((self.data / p).exists())
        self.assertEqual(grades["positive"], sum(v for g, v in grades.items() if g != "positive"))
        self.assertTrue(all(grades[g] for g in ("easy", "hard", "boundary")))

    def test_marker_reading_keys(self):
        for it, k in self.by_fam["marker_reading"]:
            ep = self.eps[it["episode_id"]]
            frame = k["tags"]["frame"]
            counts = {fr["index"]: len(fr["markers"]) for fr in ep["frames"]}
            self.assertEqual(frame, min(f for f in counts if counts[f] == max(counts.values())))
            drawn = set(ep["frames"][frame - 1]["markers"])
            for f, g in k["gold"].items():
                self.assertEqual(g, "yes" if int(f.split("_")[1]) in drawn else "no")

    def test_door_state(self):
        for it, k in self.by_fam["door_state"]:
            b = self.their[it["episode_id"]]["answers"]["boundary"]
            self.assertEqual(k["gold"]["answer"], b["observed_state"])
            self.assertEqual(b["object_identity_correct"], "yes")
            v = self.their[it["episode_id"]]["answers"]["boundary_visibility"].get(f"f{k['tags']['frame']:02d}") or {}
            self.assertNotEqual(v.get("object_match"), "no")
            self.assertNotEqual(v.get("box_correct"), "no")
            self.assertIn(k["tags"]["frame"], self.eps[it["episode_id"]]["opening_frames"])
            if k["tags"]["qc_states"] is not None:
                self.assertEqual(k["tags"]["qc_state_at_frame"], k["gold"]["answer"])
                bv = self.their[it["episode_id"]]["answers"]["boundary_visibility"]

                def usable(f):
                    v = bv.get(f"f{f:02d}") or {}
                    return (f in self.eps[it["episode_id"]]["opening_frames"] and v.get("object_match") != "no"
                            and v.get("box_correct") != "no" and v.get("visibility") not in ("out_of_frame", "occluded"))
                decidable = [int(f) for f, st in k["tags"]["qc_states"].items() if st in Q.DOOR_STATES]
                self.assertEqual(k["tags"]["frame"], max(f for f in decidable if usable(f)))
            self.assertTrue(it["text"].startswith(f"In Image {k['tags']['frame']}, "))

    def test_opening_surface(self):
        for it, k in self.by_fam["opening_surface"]:
            eid = it["episode_id"]
            if eid in Q.OPENING_TYPE_REVIEW:
                self.assertIn("type", k["unscored"])
            if "type" in k["gold"]:
                self.assertIn(k["gold"]["type"], F.FINAL_TYPES)
            self.assertNotIn("paint_coating", it["options"]["type"])

    def test_gates(self):
        failed = set(self.D["manifest"]["failed_scenes"])
        for fam in Q.TRANSITION:
            for it, _ in self.by_fam[fam]:
                self.assertNotIn(it["episode_id"], failed, it["item_id"])
        fm = {tuple(x.split(":")) for x in self.D["manifest"]["failed_markers"]}
        for it in self.items:
            for n in it["markers"]:
                self.assertNotIn((it["episode_id"], self.num[(it["episode_id"], n)]), fm, it["item_id"])

    # ── runner pieces ─────────────────────────────────────────────────────────
    def test_rotation(self):
        it = next(i for i, _ in self.by_fam["heating_sameside"])
        base = it["options"]["answer"][:-1]
        seen = [Q.rotated(it, r)["answer"][:-1] for r in range(3)]
        self.assertEqual(seen[0], base)
        self.assertEqual({tuple(s) for s in seen}, {tuple(base[r:] + base[:r]) for r in range(3)})
        self.assertIsNone(Q.rotated(it, 3))
        self.assertIsNone(Q.rotated(next(i for i, _ in self.by_fam["passage"]), 1))
        po = next(i for i, _ in self.by_fam["point_obstruction"])
        self.assertIsNotNone(Q.rotated(po, 4))

    def test_option_texts_not_nested(self):
        """Audit D1: no option text nests parentheses ('glass (glass (clear, ...))')."""
        for it in self.items:
            for f in it["fields"]:
                for o, t in it["option_text"][f].items():
                    self.assertLessEqual(t.count("("), 1, (it["item_id"], t))
                    self.assertTrue(t == o or (t.startswith(o + " (") and t.endswith(")")), (it["item_id"], t))
        it = next(i for i, _ in self.by_fam["opening_surface"])
        self.assertEqual(it["option_text"]["type"]["glass"], "glass (glass: clear, frosted, tinted, mirror, glass block)")
        self.assertEqual(it["option_text"]["type"]["stone"],
                         "stone (natural stone: granite, marble, slate, limestone, gravel)")

    @unittest.skipUnless(Q.FORMAT_ABLATION.exists(), "format ablation not built yet")
    def test_every_option_parses_free_and_choice(self):
        """Format ablation: on every item, every option parses in the free and the choice format, written as its value,
        its whole shown text or its label (and the label's head)."""
        free = Q.Context(self.D, "format:on:free", False, True)
        choice = Q.Context(self.D, "format:off:choice", False, True)
        n = 0
        for it in self.items:
            rf, rc = free.request(it), choice.request(it)
            self.assertEqual([f for f, _ in rf["fields"]], it["fields"])
            first = {f: it["options"][f][0] for f in it["fields"]}
            for f in it["fields"]:
                for o in it["options"][f]:
                    t = it["option_text"][f][o]
                    forms = {o, t}
                    m = re.fullmatch(re.escape(o) + r" \((.+)\)", t)
                    if m:
                        forms |= {m.group(1), m.group(1).split(": ", 1)[0]}
                    for form in forms:
                        vals = {g: (form if g == f else first[g]) for g in it["fields"]}
                        got = Q.parse_out(rf, "Some reasoning first.\n" + "\n".join(f"{g}: {vals[g]}" for g in it["fields"]),
                                          False, free.R)
                        self.assertEqual(got, ({**first, f: o}, True), (it["item_id"], f, form))
                        got = Q.parse_out(rc, "\n".join(vals[g] for g in it["fields"]), False, choice.R)
                        self.assertEqual(got, ({**first, f: o}, True), (it["item_id"], f, form))
                        n += 1
        self.assertGreater(n, 10000)

    def test_substrate_wording(self):
        for it, k in self.by_fam["substrate"]:
            self.assertTrue(it["text"].endswith(" What material is underneath or behind it? Options: "
                                                + ", ".join(it["option_text"]["answer"][o] for o in it["options"]["answer"]) + "."))
            self.assertNotIn("Its visible finish is", it["text"])
            painted = k["tags"]["finish"] == "painted" or k["tags"]["entry"] in F.PAINT_ENTRIES
            self.assertEqual("It is painted. What material" in it["text"], painted, it["item_id"])
            self.assertEqual("The marker is on a covering or an object" in it["text"], not painted, it["item_id"])

    def test_rotation_one_sample(self):
        ctx = Q.Context(self.D, "rotation:1", False, True)
        items = [i for i, _ in self.by_fam["heating_sameside"][:10]]
        reqs, _ = Q.build_requests(self.D, ctx, items, {"model": "x"})
        self.assertEqual(len(reqs), len(items))
        self.assertTrue(all(r["samples"] == 1 and r["sample"] == 0 for r in reqs))
        main, _ = Q.build_requests(self.D, Q.Context(self.D, "main", False, True), items, {"model": "x"})
        self.assertEqual(sorted(r["item_id"] for r in reqs), sorted(r["item_id"] for r in main if r["sample"] == 0))

    def test_strict_parse(self):
        sch = Q.answer_schema({"answer": ["first", "second", "about_the_same", NS]})
        self.assertEqual(Q.strict_parse('{"answer": "first"}', sch, False), ({"answer": "first"}, True))
        self.assertEqual(Q.strict_parse('{"answer": "First"}', sch, False), ({"answer": None}, False))
        self.assertEqual(Q.strict_parse('{"answer": "first", "x": 1}', sch, False), (None, False))
        self.assertEqual(Q.strict_parse('sure: {"answer": "second"}', sch, True), ({"answer": "second"}, True))
        self.assertEqual(Q.strict_parse('{"answer": "second"}', sch, False), ({"answer": "second"}, True))
        self.assertEqual(Q.strict_parse('sure: {"answer": "second"}', sch, False), (None, False))
        self.assertEqual(Q.strict_parse('```json\n{"answer": "second"}\n```', sch, True), ({"answer": "second"}, True))
        # a free-text answer that starts with "{" and ends with a stray code fence (final_common.json_from_text)
        yn = Q.answer_schema({"answer": ["yes", "no", NS]})
        self.assertEqual(Q.strict_parse('{"answer": "yes"}\n```', yn, True), ({"answer": "yes"}, True))
        self.assertEqual(Q.strict_parse('{"answer": "yes"}\n```', yn, False), (None, False))     # grammar runs: unchanged
        self.assertEqual(Q.strict_parse('{"answer": "maybe"}\n```', yn, True), ({"answer": None}, False))
        import final_robustness as R
        got = R.parse_answer("json", '{"answer": "yes"}\n```', [("answer", ["yes", "no", NS])])
        self.assertEqual((got["answer"], got["valid"]), ({"answer": "yes"}, True))

    def test_text_only_arm(self):
        ctx = Q.Context(self.D, "text_only", False, True)
        for it in self.items:
            r = ctx.request(it)
            blob = r["system"] + "".join(b["text"] for b in r["blocks"])
            self.assertNotIn(NS, blob, it["item_id"])
            self.assertNotIn(NS, json.dumps(r["schema"]))
            self.assertFalse(any(b["type"] == "image" for b in r["blocks"]))
            self.assertEqual(r["condition"], "text")

    def test_main_request_blocks(self):
        ctx = Q.Context(self.D, "main", False, True)
        for it in self.items[:: max(1, len(self.items) // 200)]:
            r = ctx.request(it)
            imgs = [b for b in r["blocks"] if b["type"] == "image"]
            self.assertEqual(len(imgs), 12)
            labels = [b["text"] for b in r["blocks"][:-1] if b["type"] == "text"]
            self.assertEqual(len(labels), 12)
            self.assertEqual(r["blocks"][-1]["text"], it["text"])
            self.assertEqual(r["samples"], 3)
            for b in imgs:
                self.assertEqual(F.sha256_file(b["path"]), b["sha256"])

    def test_free_text_format_line(self):
        ctx = Q.Context(self.D, "main", True, True)
        it = self.items[0]
        r = ctx.request(it)
        self.assertTrue(r["blocks"][-1]["text"].endswith(Q.V5.format_line(r["schema"])))

    def test_request_ids(self):
        ctx = Q.Context(self.D, "main", False, True)
        reqs, _ = Q.build_requests(self.D, ctx, self.items[:30], {"model": "x"})
        self.assertEqual(len({r["request_id"] for r in reqs}), len(reqs))
        again, _ = Q.build_requests(self.D, ctx, self.items[:30], {"model": "x"})
        self.assertEqual([r["request_id"] for r in reqs], [r["request_id"] for r in again])

    @unittest.skipUnless(Q.PARAPHRASES.exists(), "robustness paraphrases not built yet")
    def test_paraphrase_arm(self):
        rob = [it for it in self.items if it["item_id"] in set(self.D["subsets"]["robustness"])] or self.items[:200]
        for n in range(1, 6):
            ctx = Q.Context(self.D, f"paraphrase:{n}", False, True)
            changed = 0
            for it in rob:
                r = ctx.request(it)
                if r is None:
                    self.assertIn(it["family"], ("marker_reading", "door_state"))
                    continue
                changed += r["blocks"][-1]["text"] != it["text"]
            self.assertGreater(changed, 0)

    @unittest.skipUnless((Q.ALT_MARKER / "manifest.json").exists(), "alternative marker frames not rendered yet")
    def test_marker_alt_arm(self):
        ctx = Q.Context(self.D, "marker:alt", False, True)
        ok = lambda eid: all(f["main_sha256"] == self.D["episodes"][eid]["frames"][f["index"] - 1]["sha256"]
                             for f in json.loads((Q.ALT_MARKER / "manifest.json").read_text())["episodes"][eid])
        it = next(i for i, _ in self.by_fam["reseen_ring"] if ok(i["episode_id"]))
        bad = [i for i, _ in self.by_fam["reseen_ring"] if not ok(i["episode_id"])]
        if bad:                                   # alt frames rendered from other main frames: the arm refuses
            with self.assertRaises(SystemExit):
                ctx.request(bad[0])
        r = ctx.request(it)
        blob = r["system"] + "".join(b["text"] for b in r["blocks"] if b["type"] == "text")
        self.assertIsNone(re.search(r"\bred\b", blob))
        self.assertIn(it["frame_override"]["alt_sha256"], [b.get("sha256") for b in r["blocks"]])

    @unittest.skipUnless(Q.FORMAT_ABLATION.exists(), "format ablation not built yet")
    def test_template_answer_tokens(self):
        import final_robustness as R
        req = {"parse": "choice", "fields": [("answer", ["yes", "no", NS])]}
        self.assertEqual(Q.parse_out(req, "<|begin_of_box|>no<|end_of_box|>", False, R), ({"answer": "no"}, True))
        self.assertEqual(Q.parse_out(req, "no, yes", False, R)[1], False)
        req = {"parse": "free", "fields": [("sun", ["hit", "not_hit", NS]), ("rain", ["hit", "not_hit", NS])]}
        got = Q.parse_out(req, "x\n<|begin_of_box|>sun: hit\nrain: not_hit<|end_of_box|>", False, R)
        self.assertEqual(got, ({"sun": "hit", "rain": "not_hit"}, True))

    @unittest.skipUnless(Q.FORMAT_ABLATION.exists(), "format ablation not built yet")
    def test_format_arm(self):
        it = next(i for i, _ in self.by_fam["exterior_space"])
        for cell in ("on:free", "off:choice", "off:json"):
            r = Q.Context(self.D, f"format:{cell}", False, True).request(it)
            self.assertEqual(r["samples"], 1)
            self.assertEqual(r["thinking"], cell.startswith("on"))
            self.assertEqual(r["schema"] is None, not cell.endswith("json"))
        self.assertIsNone(Q.Context(self.D, "format:off:free", False, True, can_disable=False).request(it))


class ShownLabelParse(unittest.TestCase):
    """Free text: a value written as the option text shown in the question counts as that option."""

    def test_shown_label(self):
        schema = Q.answer_schema({"answer": ["first", "second", "about_the_same", "not_sure"]})
        shown = "Options: first (marker 3), second (marker 7), about_the_same, not_sure."
        self.assertEqual(Q.strict_parse('{"answer": "second (marker 7)"}', schema, True, shown), ({"answer": "second"}, True))
        # a label that is not the shown text (self-contradictory) stays invalid
        self.assertEqual(Q.strict_parse('{"answer": "second (marker 3)"}', schema, True, shown), ({"answer": None}, False))
        # grammar runs (free=False) are unchanged
        self.assertEqual(Q.strict_parse('{"answer": "second (marker 7)"}', schema, False, shown), ({"answer": None}, False))


if __name__ == "__main__":
    unittest.main()
