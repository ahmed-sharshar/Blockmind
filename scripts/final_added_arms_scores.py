#!/usr/bin/env python3
"""Scores of the four added arms (scripts/final_added_arms.py), each against the main run on the same items, with the
scorer's own cells, judging and building-clustered intervals; every accuracy is balanced over the key's classes.

  wording  thermal mass on the clear-cut points with the "solid block" sentence deleted (plain) or replaced (as_laid):
           with the textile points (three bands) and without them (two bands), what is answered on the textile points
           and the median heat-capacity estimate there
  named    physics from the photograph, from the photograph with the material named, and from the name alone, on the
           clear-cut points whose material the configuration named correctly and which it answered all three ways
           (thermal mass without textiles); Benjamini-Hochberg within each of the two comparisons
  rule     the two heat comparisons as asked and with the rule for "about the same" stated: answer shares, pair
           scores and building-bootstrap intervals of the paired changes

  .venv_stats/bin/python scripts/final_added_arms_scores.py --out results/scores/reproduced/added_arms [--only wording,named,rule]
"""
import argparse
from collections import Counter
import json
from multiprocessing import Pool
from pathlib import Path
import statistics
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import final_common as C  # noqa: E402
import final_paper_analyses as PA  # noqa: E402
import final_score as FS  # noqa: E402

FS.BALANCED_ALL = True
S = FS.S


def keep(d, fields):
    return None if d is None else {k: d.get(k) for k in fields if k in d}


def runs(stage, arms):
    return FS.Predictions(FS.discover([p for a in arms for p in sorted((C.RESULTS / stage).glob(f"*/{a}"))]))


def as_main(preds, variant):
    """The rows of one arm read as a main run, for the functions that score main runs."""
    out = copy_empty(preds)
    for (label, exp, cond, v), rows in preds.groups.items():
        if v == variant:
            out.groups[(label, exp, cond, "main")] = rows
            if label not in out.labels:
                out.labels.append(label)
    return out


def main_on(preds, variant):
    """The main run of the configurations that ran the arm, on the arm's items."""
    out = copy_empty(preds)
    for (label, exp, cond, v), rows in preds.groups.items():
        if v != variant:
            continue
        ref = preds.groups.get((label, exp, cond, "main")) or {}
        out.groups[(label, exp, cond, "main")] = {k: x for k, x in ref.items() if k in rows}
        if label not in out.labels:
            out.labels.append(label)
    return out


def copy_empty(preds):
    out = FS.Predictions([])
    out.records, out.stops = preds.records, preds.stops
    return out


def wording():
    keys = FS.Keys(C.DATA, "test")
    P = FS.s1_cells(keys, "S1-P")
    tm = [c for c in P if c.field == "thermal_mass" and c.tags.get("clear_cut")]
    tex = [c for c in tm if c.tags.get("material") == "textile"]
    rest = [c for c in tm if c.tags.get("material") != "textile"]
    out = {"points": {"clear_cut": len(tm), "textile": len(tex), "without_textiles": len(rest)}, "arms": {}}
    f = ("value", "ci", "n", "clusters")
    for arm in ("plain", "as_laid"):
        sco = FS.Scorer(keys, as_main(runs("stage1", [f"wording_{arm}"]), f"wording:{arm}"))
        res = {}
        for l in sco.p.labels:
            sp = sco.scores(l, "S1-P", "P", P)
            answers = sco.p.get(l, "S1-P", "P", "main")
            says, nums = Counter(sp[c.cid]["values"][0] for c in tex), []
            for c in tex:
                x = (((answers.get((c.item_id, None)) or {}).get(0) or {}).get("answer") or {}).get("heat_capacity_estimate")
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    nums.append(float(x))
            res[l] = {"thermal_all_bands": keep(FS.balanced(tm, sp), f), "thermal_without_textiles": keep(FS.balanced(rest, sp), f),
                      "answered": FS.mean(float(sp[c.cid]["values"][0] in ("low", "medium", "high")) for c in tm),
                      "textile_says": {b: says[b] / len(tex) for b in ("low", "medium", "high")},
                      "textile_estimate_median": statistics.median(nums) if nums else None}
        out["arms"][arm] = res
    return out


def named():
    keys = FS.Keys(C.DATA, "test")
    sco = FS.Scorer(keys, runs("stage1", ["main", "material_[1-3]", "named_photo"]))
    A = FS.by_field(FS.s1_cells(keys, "S1-A"), "material")
    P = [c for c in FS.s1_cells(keys, "S1-P") if c.field in ("thermal_mass", "porosity")
         and not (c.field == "thermal_mass" and c.tags.get("material") == "textile")]
    mat, out = {c.item_id: c for c in A}, {}
    f = ("diff", "ci", "p", "n", "clusters")
    for l in sorted({k[0] for k in sco.p.groups if k[3] == "named:photo"}, key=sco.p.labels.index):
        sa, sp = sco.scores(l, "S1-A", "A", A), sco.scores(l, "S1-P", "P", P)
        st = sco.scores(l, "S1-P", sco._variant_cond(l, "S1-P", "material:given", "P"), P, "material:given")
        sn = sco.scores(l, "S1-P", "P", P, "named:photo")
        out[l] = {}
        for field in ("thermal_mass", "porosity"):
            cells = [c for c in FS.by_field(P, field) if c.tags.get("clear_cut") and all(c.cid in s for s in (sp, st, sn))]
            right = [c for c in cells if c.item_id in mat and mat[c.item_id].cid in sa and sa[mat[c.item_id].cid]["mean"] >= 1]
            both = [c for c in right if all(s[c.cid]["answered"] == 1 for s in (sp, st, sn))]
            r = {"points": len(both), "named_right": len(right), "clear_cut": len(cells),
                 "all_points": {k: FS.acc_value(cells, s) for k, s in (("photo", sp), ("both", sn), ("name", st))}}
            if len({c.gold for c in both}) > 1:
                r |= {"photo": FS.acc_value(both, sp), "both": FS.acc_value(both, sn), "name": FS.acc_value(both, st),
                      "both_minus_photo": keep(FS.paired(both, sn, sp, strata=True), f),
                      "name_minus_both": keep(FS.paired(both, st, sn, strata=True), f)}
            out[l][field] = r
    for k in ("both_minus_photo", "name_minus_both"):
        rows = [r[k] for x in out.values() for r in x.values() if r.get(k)]
        for r, q in zip(rows, S.benjamini_hochberg([r["p"] for r in rows])):
            r["q_bh"] = q
    return {"configs": out}


def _boot(job):
    """Building-bootstrap intervals (2,000 resamples) of the paired changes of one model."""
    label, data = job
    rng, res = np.random.default_rng(20261223), {}
    for name, (b, g, new, old) in data.items():
        b, g, d = np.array(b), np.array(g), np.array(new, float) - np.array(old, float)
        bl, cl = sorted(set(b)), sorted(set(g))
        bi = np.array([bl.index(x) for x in b])
        n = np.array([[np.sum((bi == i) & (g == c)) for c in cl] for i in range(len(bl))], float)
        t = np.array([[d[(bi == i) & (g == c)].sum() for c in cl] for i in range(len(bl))], float)
        w = rng.multinomial(len(bl), np.ones(len(bl)) / len(bl), size=2000)
        with np.errstate(invalid="ignore"):
            v = np.nanmean((w @ t) / (w @ n), axis=1)
        res[name] = {"diff": float(np.mean(t.sum(0) / n.sum(0))), "ci": [float(x) for x in np.nanpercentile(v, [2.5, 97.5])],
                     "n": len(b), "clusters": len(bl)}
    return label, res


def rule():
    keys = FS.Keys(C.DATA, "test")
    every = runs("questions", ["main", "rule_stated"])
    P1, P0 = as_main(every, "rule:stated"), main_on(every, "rule:stated")
    new, old = PA.heating(keys, P1), PA.heating(keys, P0)
    S1_, S0 = FS.Scorer(keys, P1), FS.Scorer(keys, P0)
    out, jobs = {"families": {f: {"main": old[f]["configs"], "stated": new[f]["configs"]} for f in PA.HEAT_FAMS}}, []
    cells = {f: [c for c in FS.q_cells(keys, f) if c.field == "answer"] for f in PA.HEAT_FAMS}
    for l in P1.labels:
        data = {}
        for f, cs in cells.items():
            exp = C.Q_FAMILIES[f][0]
            a, b = S1_.scores(l, exp, "photos", cs), S0.scores(l, exp, "photos", cs)
            clear = [c for c in cs if c.tags["kind"] == "clear"]
            if f == "warm_after_dark":            # the paper's after-dark pairs: ranges apart, no textile
                clear = [c for c in clear if not any((v or {}).get("type") == "textile_soft" for v in c.tags["refs"].values())]
            for name, sel in (("all_pairs", cs), ("clear_pairs", clear)):
                (_, va, ga), (_, vb, _) = PA.pair_score(sel, a), PA.pair_score(sel, b)
                blds, seen = [], set()
                for c in sel:
                    k = c.tags.get("pair_key") or c.tags.get("pair_id")
                    if k not in seen:
                        seen.add(k)
                        blds.append(c.building)
                data[f"{f}:{name}"] = (blds, ga, va, vb)
                out["families"][f].setdefault(name, {})[l] = {"main": FS.bal_mean(list(zip(vb, ga))),
                                                              "stated": FS.bal_mean(list(zip(va, ga)))}
            two = [c for c in cs if c.tags["kind"] != "clear" and not c.tags.get("same_reference")]
            same = lambda s: [np.mean([v == "about_the_same" for v in s[c.cid]["values"]]) for c in two]  # noqa: E731
            data[f"{f}:two_materials_same"] = ([c.building for c in two], ["x"] * len(two), same(a), same(b))
        jobs.append((l, data))
    with Pool(8) as p:
        out["change"] = dict(p.map(_boot, jobs))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--only", default="wording,named,rule")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for name in a.only.split(","):
        (a.out / f"{name}.json").write_text(json.dumps({"wording": wording, "named": named, "rule": rule}[name](), indent=1) + "\n")
        print(a.out / f"{name}.json", flush=True)
