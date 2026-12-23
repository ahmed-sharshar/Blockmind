#!/usr/bin/env python3
"""Analyses of the published answers reported in the paper beside the scorer's own reports. Every score uses the
scorer's cells and judging (final_score), balanced over the key's classes. Exploratory.

  textiles   The physics prompt says "Imagine a thick, solid block of this material"; the key of a textile is the value
             of the product as laid. Per configuration, on the clear-cut textile points: the bands answered and the
             median heat capacity stated; thermal mass with and without the textile points; the material-in-text gain
             on porosity on the points answered in both arms.
  heating    Same-side heating and warm after dark: answer shares on clear pairs, near ties of one material and near
             ties of two materials binned by the ratio of the two range midpoints; whether committed answers follow
             the midpoints; the pair-level balanced accuracy under the benchmark key (overlapping ranges = about the
             same) and under a typical-value key, each beside the score of always answering "about the same".
  humans     The two further annotators scored as if they were models, on the test walks they labelled, and every
             model on exactly these cases (needs results/agreement/reproduced/, written by final_agreement.py).
  answered   Stage 2 and question-set scores on the answered cases only, beside the reported score.

  .venv_stats/bin/python scripts/final_paper_analyses.py --out results/scores/reproduced/paper_analyses \
      [--only textiles,heating,humans,answered]
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import statistics
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_score as FS  # noqa: E402

S = FS.S
FS.BALANCED_ALL = True
RES = C.RESULTS
S1_ROOTS = [RES / "stage1"]
CLOSED_PREFIX = ("gpt-", "claude-", "gemini-")
IAA_CELLS = RES / "agreement/reproduced/stage2_cells.jsonl"   # written by final_agreement.py
RATERS = {"A2": "annotator_2", "A3": "annotator_3"}                      # anonymised as in the paper (A1 = the reference)
BLOCK = re.compile(r"solid block|thick, solid|thick solid", re.I)
BINS = ((1.0, 1.1), (1.1, 1.25), (1.25, 1.6), (1.6, float("inf")))
HEAT_FAMS = {"heating_sameside": "lower", "warm_after_dark": "higher"}   # which midpoint the committed answer names


def closed(label):
    return label.startswith(CLOSED_PREFIX)


def blk(d):
    if d is None:
        return None
    return {k: d.get(k) for k in ("value", "diff", "ci", "p", "n", "clusters") if k in d}


def no_qwen38(runs):
    return [r for r in runs if "qwen38" not in r.label]


# ── textiles ──────────────────────────────────────────────────────
def textiles():
    assert not FS.S1_THERMAL_EXCLUDE, "run without BM_S1_THERMAL_EXCLUDE: this analysis compares both scorings"
    keys = FS.Keys(C.DATA, "test")
    sco = FS.Scorer(keys, FS.Predictions(no_qwen38(FS.discover(S1_ROOTS))))
    P = FS.s1_cells(keys, "S1-P")
    A = FS.s1_cells(keys, "S1-A")
    mat = {c.item_id: c for c in A if c.field == "material"}
    tm = [c for c in P if c.field == "thermal_mass" and c.tags.get("clear_cut")]
    po = [c for c in P if c.field == "porosity" and c.tags.get("clear_cut")]
    tex = [c for c in tm if c.tags.get("material") == "textile"]
    rest = [c for c in tm if c.tags.get("material") != "textile"]
    po_rest = [c for c in po if c.tags.get("material") != "textile"]
    out = {"composition": {"thermal": {g: dict(Counter(c.tags.get("material") for c in tm if c.gold == g))
                                       for g in ("low", "medium", "high")},
                           "porosity": {g: dict(Counter(str(c.tags.get("material")) for c in po if c.gold == g))
                                        for g in ("non-porous", "porous")},
                           "textile_objects": dict(Counter(keys.s1[c.item_id].get("object_name") for c in tex)),
                           "textile_key_ranges": dict(Counter(str(c.tags.get("vhc_range")) for c in tex))},
           "configs": {}}
    sps = {}
    for l in sco.p.labels:
        sp, sa = sco.scores(l, "S1-P", "P", P), sco.scores(l, "S1-A", "A", A)
        if not sp or not sa:
            continue
        sps[l] = sp
        rows = sco.p.get(l, "S1-P", "P", "main")
        says, nums = Counter(), []
        for c in tex:
            says[sp[c.cid]["values"][0]] += 1
            ans = ((rows.get((c.item_id, None)) or {}).get(0) or {}).get("answer") or {}
            x = ans.get("heat_capacity_estimate")
            if isinstance(x, (int, float)) and not isinstance(x, bool):
                nums.append(float(x))
        n = len(tex)
        r = {"thermal_all_bands": blk(FS.balanced(tm, sp)), "thermal_without_textiles": blk(FS.balanced(rest, sp)),
             "recall": {g: FS.mean(sp[c.cid]["mean"] for c in tm if c.gold == g) for g in ("low", "medium", "high")},
             "textile_points": n,
             "textile_says": {b: says[b] / n for b in ("low", "medium", "high")},
             "textile_not_answered": 1 - sum(says[b] for b in ("low", "medium", "high")) / n,
             "textile_estimate_median": statistics.median(nums) if nums else None,
             "textile_estimate_below_low_cutoff": FS.mean(float(x < 0.72) for x in nums),
             "textile_estimate_solid_fibre_range": FS.mean(float(1.2 <= x <= 2.6) for x in nums),
             "textile_material_named_right": FS.mean(sa[mat[c.item_id].cid]["mean"] for c in tex if c.item_id in mat)}
        # reasoning texts (open reasoning configurations keep them in the ledger)
        ledger = RES / "stage1" / l / "main" / "requests.jsonl"
        ids = {c.item_id for c in tex}
        quoted = total = follow = 0
        if ledger.exists() and (l.endswith("_think") or "thinking" in l):
            for line in ledger.open():
                if '"condition": "P"' not in line or '"reasoning_text"' not in line:
                    continue
                q = json.loads(line)
                if q.get("sample_id") not in ids or not q.get("valid") or not q.get("reasoning_text"):
                    continue
                total += 1
                hit = bool(BLOCK.search(q["reasoning_text"]))
                quoted += hit
                follow += hit and (q.get("answer") or {}).get("thermal_mass") in ("medium", "high")
            r["textile_reasoning"] = {"texts": total, "quote_solid_block": quoted / total if total else None,
                                      "quote_and_answer_medium_or_high": follow / total if total else None}
        # the material-in-text arm on porosity, without the textile points, answered in both arms
        cond = sco._variant_cond(l, "S1-P", "material:given", "P")
        sv = sco.scores(l, "S1-P", cond, P, "material:given")
        if sv:
            for name, cells in (("porosity_all", po), ("porosity_without_textiles", po_rest)):
                have = [c for c in cells if c.cid in sv and sv[c.cid]["answered"] == 1 and sp[c.cid]["answered"] == 1]
                if len({c.gold for c in have}) > 1:
                    r[f"given_minus_photo_{name}_answered_both"] = {
                        "points": len(have), "photo": FS.acc_value(have, sp), "given": FS.acc_value(have, sv),
                        **blk(FS.paired(have, sv, sp, strata=True))}
            r["textile_says_given_material"] = {b: FS.mean(float(sv[c.cid]["values"][0] == b) for c in tex if c.cid in sv)
                                                for b in ("low", "medium", "high")}
        out["configs"][l] = r
    # best closed vs best open, with and without the textile points
    for name, cells in (("all_bands", tm), ("without_textiles", rest)):
        val = {l: FS.balanced(cells, sp, boot=False)["value"] for l, sp in sps.items()}
        bo = max((l for l in val if not closed(l)), key=val.get)
        bc = max((l for l in val if closed(l)), key=val.get)
        out[f"closed_vs_best_open_{name}"] = {"closed": bc, "closed_value": val[bc], "open": bo, "open_value": val[bo],
                                              "points": len(cells), **blk(FS.paired(cells, sps[bc], sps[bo], strata=True))}
    return out


# ── heating compared by typical values ───────────────────────
def _mid(r):
    return (r[0] + r[1]) / 2


def midpoint_gold(cell, family, tol):
    """The typical-value key of one presentation: midpoints within tol (ratio <= 1 + tol) = about_the_same; else the
    first / second marker by the family's rule (heating: the lower midpoint rises more; after dark: the higher is
    warmer)."""
    first, second = (str(m) for m in cell.tags["markers"])
    a, b = _mid(cell.tags["vhc_range"][first]), _mid(cell.tags["vhc_range"][second])
    if max(a, b) / min(a, b) <= 1 + tol:
        return "about_the_same"
    lower = "first" if a < b else "second"
    if HEAT_FAMS[family] == "lower":
        return lower
    return "second" if lower == "first" else "first"


def pair_score(cells, sc, gold_of=None):
    """Pair-level balanced accuracy (every presentation of a pair right, balanced over the pairs' answers), as the
    frozen headline; gold_of(cell) replaces the key."""
    groups = defaultdict(list)
    for c in cells:
        if c.cid in sc:
            groups[c.tags.get("pair_key") or c.tags.get("pair_id")].append(c)
    vals, cls, cl = [], [], []
    for cs in groups.values():
        ns = max(len(sc[c.cid]["values"]) for c in cs)
        golds = [gold_of(c) if gold_of else c.gold for c in cs]
        per = [all(s < len(sc[c.cid]["values"]) and sc[c.cid]["values"][s] == g for c, g in zip(cs, golds))
               for s in range(ns)]
        vals.append(FS.mean(float(x) for x in per))
        cls.append("|".join(sorted(set(golds))))
        cl.append(cs[0].building)
    return blk(FS.summ(vals, cls, cl)), vals, cls


def always_same(cells, gold_of=None):
    groups = defaultdict(list)
    for c in cells:
        groups[c.tags.get("pair_key") or c.tags.get("pair_id")].append(c)
    pairs = []
    for cs in groups.values():
        golds = [gold_of(c) if gold_of else c.gold for c in cs]
        pairs.append((float(all(g == "about_the_same" for g in golds)), "|".join(sorted(set(golds)))))
    return FS.bal_mean(pairs)


def q_runs():
    runs = []
    for d in sorted((RES / "questions").glob("*/main")) + sorted((RES / "questions").glob("*/text_only")):
        if "_dry_run" in str(d) or "qwen38" in str(d):
            continue
        runs += FS.discover([d])
    return runs


def heating(keys=None, preds=None):
    keys = keys or FS.Keys(C.DATA, "test")
    sco = FS.Scorer(keys, preds or FS.Predictions(q_runs()))
    out = {}
    for fam in HEAT_FAMS:
        exp = C.Q_FAMILIES[fam][0]
        cells = [c for c in FS.q_cells(keys, fam) if c.field == "answer"]
        kinds = Counter()
        for c in cells:
            if c.tags["kind"] == "clear":
                kinds["clear"] += 1
            elif c.tags.get("same_reference"):
                kinds["one_material"] += 1
            else:
                first, second = (str(m) for m in c.tags["markers"])
                a, b = _mid(c.tags["vhc_range"][first]), _mid(c.tags["vhc_range"][second])
                kinds[f"two_bin{next(i for i, (lo, hi) in enumerate(BINS) if lo <= max(a, b) / min(a, b) < hi)}"] += 1
        clear = [c for c in cells if c.tags["kind"] == "clear"]
        res = {"presentations": dict(kinds), "bins": [list(b) for b in BINS[:-1]] + [[BINS[-1][0], None]],
               "clear_pairs": len({c.tags.get("pair_key") or c.tags.get("pair_id") for c in clear}),
               "clear_pairs_buildings": len({c.building for c in clear}),
               "clear_pair_types": dict(Counter(" / ".join(sorted(str(v.get("type")) for v in c.tags["refs"].values()))
                                                for c in clear if c.tags.get("order") == "original")),
               "always_about_the_same": {"benchmark_key": always_same(cells),
                                         "typical_10": always_same(cells, lambda c: midpoint_gold(c, fam, 0.10)),
                                         "typical_25": always_same(cells, lambda c: midpoint_gold(c, fam, 0.25))},
               "typical_key_classes": {t: dict(Counter(midpoint_gold(c, fam, v) for c in cells))
                                       for t, v in (("typical_10", 0.10), ("typical_25", 0.25))},
               "configs": {}}
        for l in sco.p.labels:
            sc = sco.scores(l, exp, "photos", cells)
            if not sc:
                continue
            cnt = defaultdict(Counter)
            for c in cells:
                if c.cid not in sc:
                    continue
                first, second = (str(m) for m in c.tags["markers"])
                a, b = _mid(c.tags["vhc_range"][first]), _mid(c.tags["vhc_range"][second])
                for v in sc[c.cid]["values"]:
                    if c.tags["kind"] == "clear":
                        cnt["clear"]["right" if v == c.gold else ("same" if v == "about_the_same" else "other")] += 1
                        continue
                    if c.tags.get("same_reference"):
                        cnt["one_material"]["same" if v == "about_the_same" else "other"] += 1
                        continue
                    ratio = max(a, b) / min(a, b)
                    i = next(i for i, (lo, hi) in enumerate(BINS) if lo <= ratio < hi)
                    cnt[f"two_bin{i}"]["same" if v == "about_the_same" else "other"] += 1
                    cnt["two_materials"]["same" if v == "about_the_same" else "other"] += 1
                    if v in ("first", "second") and a != b:
                        want = midpoint_gold(c, fam, 0.0)
                        cnt[f"commit_bin{i}"]["agree" if v == want else "against"] += 1
                        cnt["commit_all"]["agree" if v == want else "against"] += 1

            def share(key, lab):
                n = sum(cnt[key].values())
                return {"share": cnt[key][lab] / n, "answers": n} if n else None
            r = {"clear_right": share("clear", "right"), "clear_about_the_same": share("clear", "same"),
                 "one_material_about_the_same": share("one_material", "same"),
                 "two_materials_about_the_same": share("two_materials", "same"),
                 "two_materials_about_the_same_by_bin": [share(f"two_bin{i}", "same") for i in range(len(BINS))],
                 "committed_follow_midpoints": share("commit_all", "agree"),
                 "committed_follow_midpoints_by_bin": [share(f"commit_bin{i}", "agree") for i in range(len(BINS))],
                 "pair_benchmark_key": pair_score(cells, sc)[0],
                 "pair_typical_10": pair_score(cells, sc, lambda c: midpoint_gold(c, fam, 0.10))[0],
                 "pair_typical_25": pair_score(cells, sc, lambda c: midpoint_gold(c, fam, 0.25))[0],
                 "pair_clear_only": pair_score([c for c in cells if c.tags["kind"] == "clear"], sc)[0]}
            st = sco.scores(l, exp, "text", cells, "text_only")        # the arm without photographs, same pairs
            if st:
                st = {cid: x for cid, x in st.items() if any(z != "missing" for z in x["statuses"])}
                asked = [c for c in cells if c.cid in st and c.tags["kind"] == "clear"]
                if asked:
                    r["pair_clear_only_text"] = pair_score(asked, st)[0]
            res["configs"][l] = r
        out[fam] = res
    return out


# ── the further annotators scored like models ────────────────────
def s2_runs():
    runs = []
    for d in sorted((RES / "stage2").glob("*/final")):
        if "_dry_run" in str(d) or "qwen38" in str(d):
            continue
        runs += FS.discover([d])
    return runs


def _norm(v):
    if isinstance(v, list):
        return tuple(sorted(str(x) for x in v))
    return v


def humans(keys=None, preds=None):
    keys = keys or FS.Keys(C.DATA, "test")
    sco = FS.Scorer(keys, preds or FS.Predictions(s2_runs()))
    human = defaultdict(dict)                # (item_id, field) -> {rater: value, "A1": value}
    walks = set()
    for line in IAA_CELLS.open():
        r = json.loads(line)
        if r["split"] != "test" or not r["scored"]:
            continue
        walks.add(r["episode_id"])
        human[(r["item_id"], r["field"])] = {"A1": _norm(r["annotator_1"]), **{a: _norm(r[n]) for a, n in RATERS.items()}}
    tasks = {  # name: (family, experiment, condition, cell filter, pairs?)
        "Surface type": ("P_surface", "S2-P", "vision", lambda c: c.field == "reference_type", False),
        "Same type across the door": ("D_same_type", "S2-D", "vision", lambda c: True, False),
        "Re-seen (exact set of photographs)": ("V_reseen", "S2-V", "vision", lambda c: c.field == "images", False),
        "Exposure, cases the ray test confirms": ("A_exposure", "S2-A", "thinking",
                                                  lambda c: c.tags.get("geokey") == "agree", False),
        "Exposure, all cases": ("A_exposure", "S2-A", "thinking", lambda c: True, False),
        "Passage (exact set)": ("B_passage", "S2-B", "thinking", lambda c: c.field == "passes", False),
        "Heating across the door (pairs)": ("C_heating", "S2-C", "thinking", lambda c: True, True),
    }
    out = {"walks": len(walks), "buildings": len({keys.building(w) for w in walks}), "tasks": {}, "notes": [
        "annotator answers: results/agreement/reproduced/stage2_cells.jsonl (keys derived from each form by final_keys.derive); "
        "an answer the annotator's form leaves undetermined counts as wrong, like a model's not_sure",
        "cases = the benchmark's scored test cells in the walks the further annotators labelled; every model is scored on "
        "exactly these cases"]}

    def human_ok(c, a):
        h = human.get((c.item_id, c.field))
        return float(h[a] == h["A1"]) if h else None

    for name, (fam, exp, cond, keep, pairs) in tasks.items():
        cells = [c for c in FS.s2_cells(keys, fam) if c.walk in walks and keep(c) and (c.item_id, c.field) in human]
        # the derivation for A1 must reproduce the benchmark key on these cells
        bad = sum(1 for c in cells if human[(c.item_id, c.field)]["A1"] != _norm(c.gold if not isinstance(c.gold, tuple) else list(c.gold)))
        res = {"cases": len(cells), "key_mismatch": bad, "humans": {}, "models": {}}
        if pairs:
            groups = defaultdict(list)
            for c in cells:
                groups[c.tags.get("pair_key") or c.tags.get("pair_id")].append(c)
            units = list(groups.values())
            cls = [FS.unit_class(cs) for cs in units]
            cl = [cs[0].building for cs in units]
            res["units"] = len(units)
            for a in RATERS:
                res["humans"][a] = blk(FS.summ([float(all(human_ok(c, a) for c in cs)) for cs in units], cls, cl))
            for l in sco.p.labels:
                sc = sco.scores(l, exp, cond, cells)
                if sc and all(c.cid in sc for c in cells):
                    res["models"][l] = blk(FS.summ([FS.group_score(cs, sc)["mean"] for cs in units], cls, cl))
        else:
            for a in RATERS:
                res["humans"][a] = blk(FS.summ([human_ok(c, a) for c in cells], [str(c.gold) for c in cells],
                                               [c.building for c in cells]))
            for l in sco.p.labels:
                sc = sco.scores(l, exp, cond, cells)
                if sc:
                    res["models"][l] = blk(FS.balanced([c for c in cells if c.cid in sc], sc))
        out["tasks"][name] = res
    # door-change pairs: open vs sealed, same marker, direction and channel, where the reference changes
    cells = [c for c in FS.s2_cells(keys, "A_exposure") if c.walk in walks and (c.item_id, c.field) in human]
    by = defaultdict(dict)
    for c in cells:
        by[(c.walk, c.tags.get("marker"), c.tags.get("direction"), c.tags.get("channel"))][c.tags.get("condition")] = c
    units = [(p["open"], p["sealed"]) for p in by.values() if "open" in p and "sealed" in p and p["open"].gold != p["sealed"].gold]
    cls = [f"{a.gold}->{b.gold}" for a, b in units]
    cl = [a.building for a, _ in units]
    res = {"units": len(units), "humans": {}, "models": {}}
    for a in RATERS:
        res["humans"][a] = blk(FS.summ([float(human_ok(x, a) and human_ok(y, a)) for x, y in units], cls, cl))
    for l in sco.p.labels:
        sc = sco.scores(l, "S2-A", "thinking", cells)
        if sc and all(x.cid in sc and y.cid in sc for x, y in units):
            res["models"][l] = blk(FS.summ([FS.mean(float(p and q) for p, q in zip(sc[x.cid]["oks"], sc[y.cid]["oks"]))
                                            for x, y in units], cls, cl))
    out["tasks"]["Door-change pairs (both right)"] = res
    return out


# ── scores on the answered cases ────────────────────────────
def answered(keys=None, s2=None, q=None):
    keys = keys or FS.Keys(C.DATA, "test")
    out = {}
    sco = FS.Scorer(keys, s2 or FS.Predictions(s2_runs()))
    walk_tasks = {"Surface type": ("P_surface", "S2-P", "vision", lambda c: c.field == "reference_type"),
                  "Same type": ("D_same_type", "S2-D", "vision", lambda c: True),
                  "Exposure (ray test confirms)": ("A_exposure", "S2-A", "thinking", lambda c: c.tags.get("geokey") == "agree"),
                  "Exposure (all cases)": ("A_exposure", "S2-A", "thinking", lambda c: True),
                  "Passage": ("B_passage", "S2-B", "thinking", lambda c: c.field == "passes")}

    def row(cells, sc):
        cells = [c for c in cells if c.cid in sc]
        full = [c for c in cells if sc[c.cid]["answered"] == 1]
        st = {k: FS.mean(sc[c.cid][k] for c in cells) for k in ("abstain", "invalid", "cutoff", "missing")}
        return {"cases": len(cells), "reported": FS.acc_value(cells, sc),
                "answered_only": FS.acc_value(full, sc) if len({c.gold for c in full}) > 1 else None,
                "answered_cases": len(full), "not_answered": 1 - FS.mean(sc[c.cid]["answered"] for c in cells), **st}
    for name, (fam, exp, cond, keep) in walk_tasks.items():
        cells = [c for c in FS.s2_cells(keys, fam) if keep(c)]
        out[name] = {l: row(cells, sc) for l in sco.p.labels if (sc := sco.scores(l, exp, cond, cells))}
    scq = FS.Scorer(keys, q or FS.Predictions(q_runs()))
    for fam, name in (("heating_sameside", "Same-side heating (answers)"), ("warm_after_dark", "Warm after dark (answers)"),
                      ("spill", "Spill"), ("sametype_sameside", "Same-side type"), ("reseen_ring", "Re-seen ring")):
        cells = [c for c in FS.q_cells(keys, fam) if c.field == "answer"]
        exp = C.Q_FAMILIES[fam][0]
        out[name] = {l: row(cells, sc) for l in scq.p.labels if (sc := scq.scores(l, exp, "photos", cells))}
    return out


def answered_s1():
    """Stage 1 with and without the points a configuration did not answer ("cannot tell", invalid, cut off): material,
    reflectance, and clear-cut thermal mass and porosity (thermal mass as scored: see BM_S1_THERMAL_EXCLUDE)."""
    keys = FS.Keys(C.DATA, "test")
    sco = FS.Scorer(keys, FS.Predictions(no_qwen38(FS.discover([RES / "stage1"]))))
    A, P = FS.s1_cells(keys, "S1-A"), FS.s1_cells(keys, "S1-P")
    sets = {"Material": ("S1-A", "A", [c for c in A if c.field == "material"]),
            "Reflectance": ("S1-A", "A", [c for c in A if c.field == "reflectance"]),
            "Thermal mass": ("S1-P", "P", [c for c in P if c.field == "thermal_mass" and c.tags.get("clear_cut")]),
            "Porosity": ("S1-P", "P", [c for c in P if c.field == "porosity" and c.tags.get("clear_cut")])}
    out = {"thermal_exclude": sorted(FS.S1_THERMAL_EXCLUDE)}
    for name, (exp, cond, cells) in sets.items():
        out[name] = {}
        for l in sco.p.labels:
            sc = sco.scores(l, exp, cond, cells)
            if not sc:
                continue
            cs = [c for c in cells if c.cid in sc]
            full = [c for c in cs if sc[c.cid]["answered"] == 1]
            out[name][l] = {"cases": len(cs), "reported": FS.acc_value(cs, sc),
                            "answered_only": FS.acc_value(full, sc) if len({c.gold for c in full}) > 1 else None,
                            "answered_cases": len(full), "not_answered": 1 - FS.mean(sc[c.cid]["answered"] for c in cs)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--only", default="textiles,heating,humans,answered")
    ap.add_argument("--no-bootstrap", action="store_true")
    a = ap.parse_args()
    if a.no_bootstrap:
        FS.BOOT_CHECK = False
    a.out.mkdir(parents=True, exist_ok=True)
    todo = [x for x in a.only.split(",") if x]
    keys = FS.Keys(C.DATA, "test")
    s2 = q = None
    for name in todo:
        if name == "textiles":
            res = textiles()
        elif name == "answered_s1":
            res = answered_s1()
        else:
            if name in ("heating", "answered") and q is None:
                q = FS.Predictions(q_runs())
            if name in ("humans", "answered") and s2 is None:
                s2 = FS.Predictions(s2_runs())
            res = {"heating": lambda: heating(keys, q), "humans": lambda: humans(keys, s2),
                   "answered": lambda: answered(keys, s2, q)}[name]()
        (a.out / f"{name}.json").write_text(json.dumps({"split": "test", **res}, indent=1) + "\n")
        print(a.out / f"{name}.json", flush=True)


if __name__ == "__main__":
    main()
