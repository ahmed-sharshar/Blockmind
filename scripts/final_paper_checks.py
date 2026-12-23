#!/usr/bin/env python3
"""Further checks reported in the paper, on the published answers and annotations, with the scorer's cells and
judging, balanced over the key's classes, with building-clustered intervals. Exploratory.

  exposure   Leave one annotator out, on the test walks all three annotators labelled: the cases where two annotators
             agree, the third and every model scored against that value (also where the ray test agrees). The paper's
             comparison with the reference annotator's labels from before their review needs an earlier export that is
             not released.
  doors      Open vs sealed pairs whose key changes: how many the ray test confirms, models and the two further
             annotators on them, and whether they change their answer.
  stage1     Material without the laminate class; thermal mass per material of the clear-cut points.

  .venv_stats/bin/python scripts/final_paper_checks.py --out results/scores/reproduced/paper_checks
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_keys as K  # noqa: E402
import final_score as FS  # noqa: E402
import final_agreement as IAA  # noqa: E402
import final_paper_analyses as R1  # noqa: E402

FS.BALANCED_ALL = True
RATERS = {"A1": "annotator_1", "A2": "annotator_2", "A3": "annotator_3"}
BIN = ("hit", "not_hit")
blk = R1.blk


def flip(v):
    return {"hit": "not_hit", "not_hit": "hit"}.get(v)




def score_vs(cells, sc, gold_of):
    """Balanced accuracy of a model's samples against another key: gold_of(cell) -> value."""
    keep = [c for c in cells if c.cid in sc and gold_of(c) in BIN]
    if len({gold_of(c) for c in keep}) < 2:
        return None
    vals = [FS.mean(float(v == FS.canon(gold_of(c))) for v in sc[c.cid]["values"]) for c in keep]
    return blk(FS.summ(vals, [gold_of(c) for c in keep], [c.building for c in keep]))


def human_vs(cells, val, gold_of):
    keep = [c for c in cells if gold_of(c) in BIN]
    if len({gold_of(c) for c in keep}) < 2:
        return None
    return blk(FS.summ([float(val(c) == gold_of(c)) for c in keep], [gold_of(c) for c in keep],
                       [c.building for c in keep]))


def ray_of(c):
    g = c.tags.get("geokey")
    return c.gold if g == "agree" else flip(c.gold) if g == "disagree" else None


def exposure(keys, s2):
    sco = FS.Scorer(keys, s2)
    human, walks = {}, set()
    for line in R1.IAA_CELLS.open():
        r = json.loads(line)
        if r["split"] == "test" and r["family"] == "A_exposure":
            walks.add(r["episode_id"])
            human[(r["item_id"], r["field"])] = {a: r[n] for a, n in RATERS.items()}
    all_cells = FS.s2_cells(keys, "A_exposure")
    test_walks = {c.walk for c in all_cells}
    sub = [c for c in all_cells if c.walk in walks and (c.item_id, c.field) in human]
    h = lambda c, a: human[(c.item_id, c.field)][a]          # noqa: E731
    out = {"walks": len(walks), "test_walks": len(test_walks), "cells_subset": len(sub)}

    def block(cells, gold_of, raters):
        res = {"cases": sum(1 for c in cells if gold_of(c) in BIN), "humans": {}, "models": {}}
        for a in raters:
            res["humans"][a] = human_vs(cells, lambda c, a=a: h(c, a), gold_of)
        for l in sco.p.labels:
            sc = sco.scores(l, "S2-A", "thinking", cells)
            if sc:
                res["models"][l] = score_vs(cells, sc, gold_of)
        return res

    # benchmark key on the ray-confirmed cases (as in the paper), for reference
    out["final_key_ray_agree"] = block([c for c in sub if c.tags.get("geokey") == "agree"], lambda c: c.gold, ("A2", "A3"))
    # (b) leave one annotator out: the value two annotators share, the third and every model against it
    for held in ("A1", "A2", "A3"):
        others = [a for a in RATERS if a != held]
        g = lambda c, o=others: h(c, o[0]) if h(c, o[0]) == h(c, o[1]) and h(c, o[0]) in BIN else None   # noqa: E731
        out[f"loo_{held}"] = block(sub, g, (held,))
        gr = lambda c, g=g: g(c) if g(c) is not None and g(c) == ray_of(c) else None   # noqa: E731
        out[f"loo_{held}_ray_agree"] = block(sub, gr, (held,))
    return out


def doors(keys, s2):
    sco = FS.Scorer(keys, s2)
    human = {}
    for line in R1.IAA_CELLS.open():
        r = json.loads(line)
        if r["split"] == "test" and r["family"] == "A_exposure":
            human[(r["item_id"], r["field"])] = {a: r[n] for a, n in RATERS.items()}
    cells = FS.s2_cells(keys, "A_exposure")
    by = defaultdict(dict)
    for c in cells:
        by[(c.walk, c.tags.get("marker"), c.tags.get("direction"), c.tags.get("channel"))][c.tags.get("condition")] = c
    units = [(q["open"], q["sealed"]) for q in by.values() if "open" in q and "sealed" in q and q["open"].gold != q["sealed"].gold]
    conf = [(x, y) for x, y in units if x.tags.get("geokey") == "agree" and y.tags.get("geokey") == "agree"]
    out = {"pairs": len(units), "pairs_ray_confirmed": len(conf),
           "pairs_one_cell_ray_disagrees": sum(1 for x, y in units if "disagree" in (x.tags.get("geokey"), y.tags.get("geokey"))),
           "by_change": dict(Counter(f"{x.tags.get('channel')}:{x.tags.get('side')}:{x.gold}->{y.gold}" for x, y in units)),
           "models": {}, "models_ray_confirmed": {}}

    def pair_score(us, sc):
        return blk(FS.summ([FS.mean(float(a and b) for a, b in zip(sc[x.cid]["oks"], sc[y.cid]["oks"])) for x, y in us],
                           [f"{x.gold}->{y.gold}" for x, y in us], [x.building for x, _ in us]))

    for l in sco.p.labels:
        sc = sco.scores(l, "S2-A", "thinking", cells)
        if sc and all(x.cid in sc and y.cid in sc for x, y in units):
            out["models"][l] = pair_score(units, sc)
            out["models_ray_confirmed"][l] = pair_score(conf, sc) if conf else None
            out.setdefault("model_changes_answer", {})[l] = FS.mean(
                FS.mean(float(a != b) for a, b in zip(sc[x.cid]["values"], sc[y.cid]["values"])) for x, y in units)
    hu = [(x, y) for x, y in units if (x.item_id, x.field) in human and (y.item_id, y.field) in human]
    hres = {"pairs": len(hu), "pairs_ray_confirmed": sum(1 for x, y in hu if (x, y) in conf)}
    for a in ("A2", "A3"):
        hx = lambda c: human[(c.item_id, c.field)][a]   # noqa: E731
        hres[a] = {"both_right": FS.mean(float(hx(x) == x.gold and hx(y) == y.gold) for x, y in hu),
                   "changes_answer": FS.mean(float(hx(x) != hx(y)) for x, y in hu),
                   "same_answer_both": FS.mean(float(hx(x) == hx(y)) for x, y in hu)}
    hres["A2_A3_agree_on_both"] = FS.mean(float(human[(x.item_id, x.field)]["A2"] == human[(x.item_id, x.field)]["A3"]
                                                and human[(y.item_id, y.field)]["A2"] == human[(y.item_id, y.field)]["A3"])
                                          for x, y in hu)
    hres["A2_A3_both_differ_from_A1_alike"] = FS.mean(
        float(all(human[(c.item_id, c.field)]["A2"] == human[(c.item_id, c.field)]["A3"] for c in (x, y))
              and not all(human[(c.item_id, c.field)]["A2"] == c.gold for c in (x, y))) for x, y in hu)
    out["humans"] = hres
    return out


def stage1(keys):
    sco = FS.Scorer(keys, FS.Predictions(R1.no_qwen38(FS.discover(R1.S1_ROOTS))))
    A = [c for c in FS.s1_cells(keys, "S1-A") if c.field == "material"]
    P = FS.s1_cells(keys, "S1-P")
    tm = [c for c in P if c.field == "thermal_mass" and c.tags.get("clear_cut") and c.tags.get("material") != "textile"]
    out = {"laminate_points": sum(1 for c in A if c.gold == "laminate"), "material_points": len(A),
           "thermal_points": dict(Counter(f"{c.tags.get('material')}:{c.gold}" for c in tm)), "configs": {}}
    for l in sco.p.labels:
        sa = sco.scores(l, "S1-A", "A", A)
        sp = sco.scores(l, "S1-P", "P", P)
        if not sa or not sp:
            continue
        lam = [c for c in A if c.gold == "laminate" and c.cid in sa]
        r = {"material": blk(FS.balanced(A, sa)),
             "material_without_laminate": blk(FS.balanced([c for c in A if c.gold != "laminate"], sa)),
             "laminate_recall": FS.mean(sa[c.cid]["mean"] for c in lam),
             "laminate_called": dict(Counter(sa[c.cid]["values"][0] for c in lam).most_common(3)),
             "thermal_two_bands": blk(FS.balanced(tm, sp)),
             "thermal_by_material": {m: {"points": len(cs), "acc": FS.mean(sp[c.cid]["mean"] for c in cs if c.cid in sp)}
                                     for m, cs in _group(tm, lambda c: f"{c.tags.get('material')}:{c.gold}").items()}}
        out["configs"][l] = r
    return out


def _group(cells, f):
    g = defaultdict(list)
    for c in cells:
        g[f(c)].append(c)
    return dict(g)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--only", default="exposure,doors,stage1")
    ap.add_argument("--no-bootstrap", action="store_true")
    a = ap.parse_args()
    if a.no_bootstrap:
        FS.BOOT_CHECK = False
    a.out.mkdir(parents=True, exist_ok=True)
    keys = FS.Keys(C.DATA, "test")
    s2 = None
    for name in [x for x in a.only.split(",") if x]:
        if name in ("exposure", "doors") and s2 is None:
            s2 = FS.Predictions(R1.s2_runs())
        res = {"exposure": lambda: exposure(keys, s2), "doors": lambda: doors(keys, s2), "stage1": lambda: stage1(keys)}[name]()
        (a.out / f"{name}.json").write_text(json.dumps({"split": "test", **res}, indent=1,
                                                       default=str) + "\n")
        print(a.out / f"{name}.json", flush=True)


if __name__ == "__main__":
    main()
