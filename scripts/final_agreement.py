#!/usr/bin/env python3
"""Agreement between the three BLOCKMIND annotators: annotator_1 (the benchmark key), annotator_2 and annotator_3.

Inputs (read only)
  Stage 1  annotations/annotator_1_stage1.json (their 387 points on the second site's 124 images)
           annotations/annotator_{2,3}_stage1.json (same point ids and positions)
  Stage 2  annotations/annotator_1_stage2.json (their 19 walks of the second site)
           annotations/annotator_{2,3}_stage2.json (all 19 walks complete)
  Benchmark key, QC removals, ranges, ray test: data/benchmark/*, data/raytraced_exposure
  Stage 1 model predictions: results/stage1/<config>/main/predictions.jsonl

Stage 1 labels are compared raw and mapped by the benchmark's own rules (blockmind/human_benchmark/dataset.py
MATERIAL_MAP + final_label_policy.POLICY_V5 + final_common.S1_MERGE -> the 15 scored options; physics from the
catalogue by raw label, as in the key). Stage 2 keys are re-derived per annotator with final_keys.derive (final mode,
the same QC removals and door-state flags for everyone); annotator_1's derivation must reproduce the final key exactly.

  $PY scripts/final_agreement.py --out results/agreement/reproduced
"""
import argparse
import itertools
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

NEW = Path(__file__).resolve().parents[1]
ROOT = NEW
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_keys as K  # noqa: E402
import final_label_policy as P5  # noqa: E402
from blockmind.human_benchmark import dataset as D  # noqa: E402
from blockmind.level2 import spec  # noqa: E402

RATERS = ("annotator_1", "annotator_2", "annotator_3")
PAIRS = list(itertools.combinations(RATERS, 2))
NEW_S1 = {r: ROOT / f"annotations/{r}_stage1.json" for r in RATERS[1:]}
NEW_S2 = {r: ROOT / f"annotations/{r}_stage2.json" for r in RATERS[1:]}
SEL_S2 = NEW / "data/agreement_selection.json"
S1_RUNS = NEW / "results/stage1"
NONE = "<none>"          # an annotator gave no scorable value (unmapped label, not_sure, not determinable)
B = 2000
RNG = np.random.default_rng(20261214)


# ── agreement statistics ─────────────────────────────────────────────────────
def _codes(units):
    cats = sorted({v for u in units for v in u if v is not None}, key=str)
    idx = {c: i for i, c in enumerate(cats)}
    return np.array([[idx[v] if v is not None else -1 for v in u] for u in units]), len(cats)


def pct(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(np.mean(a == b)) if len(a) else None


def cohen(a, b):
    a, b = list(a), list(b)
    n = len(a)
    if not n:
        return None
    ca, cb = Counter(a), Counter(b)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum(ca[k] * cb[k] for k in ca) / n ** 2
    return None if pe == 1 else (po - pe) / (1 - pe)


def fleiss(codes, q):
    """codes: (N, 3) ints, no missing."""
    n = codes.shape[1]
    counts = np.stack([(codes == k).sum(1) for k in range(q)], 1)
    p_i = ((counts ** 2).sum(1) - n) / (n * (n - 1))
    p_j = counts.sum(0) / counts.sum()
    pe = (p_j ** 2).sum()
    return None if pe == 1 else float((p_i.mean() - pe) / (1 - pe))


def gwet_ac1(codes, q):
    n = codes.shape[1]
    counts = np.stack([(codes == k).sum(1) for k in range(q)], 1)
    pa = (((counts ** 2).sum(1) - n) / (n * (n - 1))).mean()
    pi = counts.sum(0) / counts.sum()
    if q < 2:
        return None
    pe = (pi * (1 - pi)).sum() / (q - 1)
    return float((pa - pe) / (1 - pe))


def kripp(codes, q):
    """Krippendorff's alpha, nominal; -1 = missing."""
    o = np.zeros((q, q))
    for u in codes:
        v = u[u >= 0]
        m = len(v)
        if m < 2:
            continue
        for i, j in itertools.permutations(range(m), 2):
            o[v[i], v[j]] += 1 / (m - 1)
    n_c = o.sum(1)
    n = n_c.sum()
    if n <= 1:
        return None
    do = (o.sum() - np.trace(o)) / n
    de = (n ** 2 - (n_c ** 2).sum()) / (n * (n - 1))
    return None if de == 0 else float(1 - do / de)


def stats(units, clusters, boot=True):
    """units: list of (v_N, v_K, v_B) (NONE allowed as a category); clusters: building per unit."""
    units = [tuple(u) for u in units]
    if not units:
        return {"n": 0}
    codes, q = _codes(units)
    cl = np.array(clusters)

    def point(ix):
        c = codes[ix]
        out = {"unanimous": float(np.mean((c[:, 0] == c[:, 1]) & (c[:, 1] == c[:, 2]))),
               "all_differ": float(np.mean((c[:, 0] != c[:, 1]) & (c[:, 1] != c[:, 2]) & (c[:, 0] != c[:, 2])))}
        for (a, b) in PAIRS:
            i, j = RATERS.index(a), RATERS.index(b)
            out[f"pct_{a}_{b}"] = float(np.mean(c[:, i] == c[:, j]))
            out[f"kappa_{a}_{b}"] = cohen(c[:, i].tolist(), c[:, j].tolist())
        out["fleiss"] = fleiss(c, q)
        out["alpha"] = kripp(c, q)
        out["ac1"] = gwet_ac1(c, q)
        return out

    est = point(np.arange(len(units)))
    res = {"n": len(units), "n_buildings": len(set(clusters)), "categories": q, **est}
    if boot and len(set(clusters)) > 1:
        groups = defaultdict(list)
        for i, c in enumerate(cl):
            groups[c].append(i)
        keys = list(groups)
        draws = defaultdict(list)
        for _ in range(B):
            pick = RNG.integers(0, len(keys), len(keys))
            ix = np.concatenate([groups[keys[p]] for p in pick])
            for k, v in point(ix).items():
                if v is not None and not np.isnan(v):
                    draws[k].append(v)
        res["ci"] = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in draws.items() if v}
    # who is the odd one out in 2-1 splits
    odd = Counter()
    for u in units:
        if len(set(u)) == 2:
            for i, r in enumerate(RATERS):
                if u.count(u[i]) == 1:
                    odd[r] += 1
    res["odd_one_out"] = dict(odd)
    res["marginals"] = {r: {str(k): v for k, v in Counter(u[i] for u in units).most_common()} for i, r in enumerate(RATERS)}
    return res


def majority(u):
    v, c = Counter(u).most_common(1)[0]
    return v if c >= 2 else None


# ── Stage 1 ──────────────────────────────────────────────────────────────────
def s1_points(doc):
    return {p["point_id"]: (t, p) for t in doc["tasks"] for p in t.get("points", [])}


def s1_class(raw):
    lab = D.MATERIAL_MAP.get(D.clean(raw)) if raw else None
    return C.s1_material(lab) if lab else None


def s1_physics_table(key_rows):
    """raw label (clean) -> (thermal clear-cut label, porosity clear-cut label), from the key's own human points."""
    th, po = defaultdict(Counter), defaultdict(Counter)
    for a in key_rows:
        if not a["sample_id"].startswith("hp_"):
            continue
        p = a["physics"]
        t, q = p["thermal_mass"], p["porosity"]
        raw = D.clean(a["human_material"])
        th[raw][t["label"] if t.get("eligible") and t.get("clear_cut") else None] += 1
        po[raw][q["label"] if q.get("eligible") and q.get("clear_cut") else None] += 1
    one = lambda c: c.most_common(1)[0][0] if len(c) == 1 else (c.most_common(1)[0][0] if c.most_common(1)[0][1] / sum(c.values()) > .9 else None)
    return {k: (one(th[k]), one(po[k])) for k in th}


def stage1(out):
    P5.apply_policy()
    docs = {"annotator_1": json.loads(C.ANN_S1.read_text()), **{r: json.loads(p.read_text()) for r, p in NEW_S1.items()}}
    pts = {r: s1_points(d) for r, d in docs.items()}
    ids = sorted(pts["annotator_2"])
    assert set(ids) == set(pts["annotator_3"]) and set(ids) <= set(pts["annotator_1"]), "point sets differ"
    for pid in ids:
        pos = {(pts[r][pid][1]["position"]["x"], pts[r][pid][1]["position"]["y"]) for r in RATERS}
        assert len(pos) == 1, pid
    key = {a["point_id"]: a for a in K.rows(C.DATA / "stage1/answers.jsonl") if a["sample_id"].startswith("hp_")}
    removed = json.loads(C.QC_REMOVALS.read_text())["stage1"]
    phys = s1_physics_table(K.rows(C.DATA / "stage1/answers.jsonl"))

    rows = []
    for pid in ids:
        t, _ = pts["annotator_2"][pid]
        r = {"point_id": pid, "task_id": t["task_id"], "building": t["scene_id"]}
        k = key.get(pid)
        r["sample_id"] = k["sample_id"] if k else None
        r["split"] = k["split"] if k else None
        r["qc_removed"] = bool(k and k["sample_id"] in removed) or k is None
        r["key_material"] = k["material_label"] if k and k["eligible_material"] else None
        r["key_reflectance"] = k["reflectance"] if k and k["eligible_reflectance"] else None
        if k:
            tm, pr = k["physics"]["thermal_mass"], k["physics"]["porosity"]
            r["key_thermal"] = tm["accepted"] if tm.get("eligible") and tm.get("clear_cut") else None
            r["key_porosity"] = pr["label"] if pr.get("eligible") and pr.get("clear_cut") else None
        for rater in RATERS:
            p = pts[rater][pid][1]
            raw = p["material"]["value"]
            obj = D.clean(p["object_name"]["value"])
            r[f"{rater}_object"] = D.OBJECT_ALIASES.get(obj, obj)
            r[f"{rater}_raw"] = D.clean(raw)
            r[f"{rater}_manual"] = p["material"]["source"] == "manual"
            r[f"{rater}_class"] = s1_class(raw)
            r[f"{rater}_reflectance"] = p["reflectance"]
            th, po = phys.get(D.clean(raw), (None, None))
            r[f"{rater}_thermal"], r[f"{rater}_porosity"] = th, po
        rows.append(r)
    (out / "stage1_points.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    res = {"n_points": len(rows), "n_images": len({r["task_id"] for r in rows}),
           "n_buildings": len({r["building"] for r in rows})}
    U = lambda f, sel=lambda r: True, none_ok=True: (
        [tuple(r[f"{x}_{f}"] if r[f"{x}_{f}"] is not None else NONE for x in RATERS) for r in rows if sel(r)],
        [r["building"] for r in rows if sel(r)])
    allc = lambda f: (lambda r: all(r[f"{x}_{f}"] is not None for x in RATERS))
    fields = {
        "object": U("object"),
        "material_raw": U("raw"),
        "material_class (all points, unmapped = own category)": U("class"),
        "material_class (all three mapped)": U("class", allc("class")),
        "reflectance": U("reflectance"),
        "thermal (all three clear-cut)": U("thermal", allc("thermal")),
        "porosity (all three clear-cut)": U("porosity", allc("porosity")),
    }
    # scored benchmark points only (key eligible, not QC removed)
    sc = lambda f: (lambda r: not r["qc_removed"] and r[f"key_{f}"] is not None)
    fields["material_class (benchmark-scored points)"] = U("class", sc("material"))
    fields["reflectance (benchmark-scored points)"] = U("reflectance", sc("reflectance"))
    res["fields"] = {name: stats(u, c) for name, (u, c) in fields.items()}

    # breakdowns
    def by(group_fn, f, sel=lambda r: True, min_n=8):
        g = defaultdict(lambda: ([], []))
        for r in rows:
            if sel(r):
                k = group_fn(r)
                g[k][0].append(tuple(r[f"{x}_{f}"] if r[f"{x}_{f}"] is not None else NONE for x in RATERS))
                g[k][1].append(r["building"])
        return {k: stats(u, c, boot=False) for k, (u, c) in sorted(g.items(), key=lambda kv: -len(kv[1][0]))
                if len(u) >= min_n}
    res["by_object_material"] = by(lambda r: r["annotator_1_object"], "class", allc("class"))
    res["by_object_reflectance"] = by(lambda r: r["annotator_1_object"], "reflectance")
    res["by_material_reflectance"] = by(lambda r: majority([r[f"{x}_class"] or NONE for x in RATERS]) or "no majority",
                                        "reflectance")
    res["by_annotator_1_class_material"] = by(lambda r: r["annotator_1_class"] or NONE, "class")

    # confusions (pairwise, both directions merged)
    conf = {}
    for f in ("class", "raw", "object"):
        c = Counter()
        for r in rows:
            vals = [r[f"{x}_{f}"] or NONE for x in RATERS]
            for i, j in itertools.combinations(range(3), 2):
                if vals[i] != vals[j]:
                    c[" vs ".join(sorted([vals[i], vals[j]]))] += 1
        conf[f] = c.most_common(25)
    res["confusions_pairwise"] = conf
    # raw disagreements that the scored classes absorb
    absorbed = Counter()
    for r in rows:
        raws = [r[f"{x}_raw"] for x in RATERS]
        cls = [r[f"{x}_class"] for x in RATERS]
        if len(set(raws)) > 1 and len(set(cls)) == 1 and cls[0] is not None:
            absorbed[" / ".join(sorted(set(raws)))] += 1
    res["raw_disagreements_absorbed_by_classes"] = absorbed.most_common(20)
    res["n_raw_disagree_class_agree"] = sum(absorbed.values())

    # reflectance: marginal bias (McNemar per pair)
    mc = {}
    for a, b in PAIRS:
        n01 = sum(r[f"{a}_reflectance"] == "reflective" and r[f"{b}_reflectance"] != "reflective" for r in rows)
        n10 = sum(r[f"{b}_reflectance"] == "reflective" and r[f"{a}_reflectance"] != "reflective" for r in rows)
        from scipy.stats import binomtest
        p = binomtest(n01, n01 + n10).pvalue if n01 + n10 else 1.0
        mc[f"{a}_{b}"] = {f"{a}_only_reflective": n01, f"{b}_only_reflective": n10, "p_exact": p}
    res["reflectance_mcnemar"] = mc
    res["reflective_rate"] = {x: float(np.mean([r[f"{x}_reflectance"] == "reflective" for r in rows])) for x in RATERS}
    res["manual_entries"] = {x: sum(r[f"{x}_manual"] for r in rows) for x in RATERS}
    res["unmapped_labels"] = {x: Counter(r[f"{x}_raw"] for r in rows if r[f"{x}_class"] is None).most_common()
                              for x in RATERS}

    # key robustness: scored test points whose key would change under the majority of three
    kc = {}
    for f, kf in (("class", "material"), ("reflectance", "reflectance")):
        sel = [r for r in rows if not r["qc_removed"] and r[f"key_{kf}"] is not None]
        test = [r for r in sel if r["split"] == "test"]
        maj = [majority([r[f"{x}_{f}"] or NONE for x in RATERS]) for r in sel]
        kc[kf] = {"scored": len(sel), "scored_test": len(test),
                  "both_others_agree_against_key": sum(r[f"annotator_2_{f}"] == r[f"annotator_3_{f}"] != r[f"key_{kf}"]
                                                       and r[f"annotator_2_{f}"] is not None for r in sel),
                  "no_majority": sum(m is None for m in maj),
                  "key_is_unanimous": sum(r[f"annotator_2_{f}"] == r[f"annotator_3_{f}"] == r[f"key_{kf}"] for r in sel)}
    res["key_vs_majority"] = kc

    # humans and models against each rater, on the benchmark-scored test points of this subset
    res["models_vs_raters"] = s1_models(rows)
    res["models_vs_consensus"] = s1_models_consensus(rows)

    # physics on the benchmark's clear-cut points: does each annotator's material give the key's class?
    ph = {}
    for f in ("thermal", "porosity"):
        sel = [r for r in rows if not r["qc_removed"] and r[f"key_{f}"] is not None]
        ok = lambda r, x: (r[f"{x}_{f}"] in r[f"key_{f}"]) if f == "thermal" else (r[f"{x}_{f}"] == r[f"key_{f}"])
        ph[f] = {"scored": len(sel), **{x: sum(ok(r, x) for r in sel) for x in RATERS},
                 **{f"{x}_not_clear_cut": sum(r[f"{x}_{f}"] is None for r in sel) for x in RATERS}}
    res["physics_on_key_points"] = ph

    # time
    res["time"] = {r: s1_time(docs[r]) for r in RATERS[1:]}
    return res, rows


BAL = False   # --balanced-all (the paper's numbers): material scores balanced too


def mat_acc(gold, pred):
    """Material score of predictions against labels: plain accuracy, or balanced accuracy with --balanced-all."""
    if BAL:
        return balanced_acc(gold, pred)
    return float(np.mean([g == p for g, p in zip(gold, pred)]))


def balanced_acc(gold, pred):
    cls = sorted(set(gold))
    rec = [np.mean([p == g for g, p in zip(gold, pred) if g == c]) for c in cls]
    return float(np.mean(rec))


def s1_models(rows):
    """Material accuracy and reflectance balanced accuracy of every Stage 1 configuration and of each annotator,
    scored against each annotator's labels (mapped by the benchmark rules) on the scored test points."""
    preds = {}
    for d in sorted(S1_RUNS.iterdir()):
        f = d / "main/predictions.jsonl"
        if not f.exists():
            continue
        p = {}
        for x in K.rows(f):
            if x["experiment"] == "S1-A" and x.get("variant") == "main" and x.get("sample", 0) == 0:
                a = x["answer"] if x.get("valid") else {}
                p[x["item_id"]] = (a.get("material"), a.get("reflectance"))
        preds[d.name] = p
    sel = [r for r in rows if not r["qc_removed"] and r["split"] == "test"]
    out = {"n_material": 0, "n_reflectance": 0, "configs": {}}
    refs = {**{x: (lambda r, x=x: (r[f"{x}_class"], r[f"{x}_reflectance"])) for x in RATERS},
            "majority": lambda r: (majority([r[f"{x}_class"] or NONE for x in RATERS]),
                                   majority([r[f"{x}_reflectance"] for x in RATERS])),
            "key": lambda r: (r["key_material"], r["key_reflectance"])}
    mat_pts = [r for r in sel if r["key_material"] is not None and all(r[f"{x}_class"] for x in RATERS)]
    ref_pts = [r for r in sel if r["key_reflectance"] is not None]
    out["n_material"], out["n_reflectance"] = len(mat_pts), len(ref_pts)
    predictors = {**{f"human:{x}": (lambda r, x=x: (r[f"{x}_class"], r[f"{x}_reflectance"])) for x in RATERS},
                  **{m: (lambda r, m=m: preds[m].get(r["sample_id"], (None, None))) for m in preds}}
    for name, fn in predictors.items():
        row = {}
        for ref, rf in refs.items():
            mg = [(rf(r)[0], fn(r)[0]) for r in mat_pts if rf(r)[0] not in (None, NONE)]
            rg = [(rf(r)[1], fn(r)[1]) for r in ref_pts if rf(r)[1] is not None]
            row[ref] = {"material_acc": mat_acc([g for g, _ in mg], [p for _, p in mg]) if mg else None,
                        "reflectance_bal": balanced_acc([g for g, _ in rg], [p for _, p in rg]) if rg else None,
                        "n_mat": len(mg), "n_ref": len(rg)}
        out["configs"][name] = row
    return out


def s1_models_consensus(rows):
    """Fair human-vs-model comparison: for each pair of annotators, the points where the pair agrees are the reference;
    the third annotator and every model are scored on exactly those points (material accuracy; reflectance balanced
    accuracy). Scored test points of the benchmark only."""
    preds = {}
    for d in sorted(S1_RUNS.iterdir()):
        f = d / "main/predictions.jsonl"
        if f.exists():
            preds[d.name] = {x["item_id"]: ((x["answer"] or {}).get("material") if x.get("valid") else None,
                                            (x["answer"] or {}).get("reflectance") if x.get("valid") else None)
                             for x in K.rows(f) if x["experiment"] == "S1-A" and x.get("variant") == "main"
                             and x.get("sample", 0) == 0}
    sel = [r for r in rows if not r["qc_removed"] and r["split"] == "test"]
    out = {}
    for a, b in PAIRS:
        third = next(x for x in RATERS if x not in (a, b))
        mat = [r for r in sel if r["key_material"] is not None and r[f"{a}_class"] and r[f"{a}_class"] == r[f"{b}_class"]]
        ref = [r for r in sel if r["key_reflectance"] is not None and r[f"{a}_reflectance"] == r[f"{b}_reflectance"]]
        row = {"n_material": len(mat), "n_reflectance": len(ref), "third": third, "scores": {}}
        cands = {f"human:{third}": lambda r, t=third: (r[f"{t}_class"], r[f"{t}_reflectance"]),
                 **{m: (lambda r, m=m: preds[m].get(r["sample_id"], (None, None))) for m in preds}}
        for name, fn in cands.items():
            row["scores"][name] = {
                "material_acc": mat_acc([r[f"{a}_class"] for r in mat], [fn(r)[0] for r in mat]),
                "reflectance_bal": balanced_acc([r[f"{a}_reflectance"] for r in ref], [fn(r)[1] for r in ref])}
        # third annotator minus each model, paired over the same points, buildings resampled
        hum = cands[f"human:{third}"]
        gm, gr = defaultdict(list), defaultdict(list)
        for i, r in enumerate(mat):
            gm[r["building"]].append(i)
        for i, r in enumerate(ref):
            gr[r["building"]].append(i)
        blds = sorted(set(gm) | set(gr))
        draws = defaultdict(lambda: ([], []))
        hm = np.array([hum(r)[0] == r[f"{a}_class"] for r in mat])
        gold_m = np.array([r[f"{a}_class"] for r in mat], dtype=object)
        for name in preds:
            fn = cands[name]
            mm = np.array([fn(r)[0] == r[f"{a}_class"] for r in mat])
            gold_r = [r[f"{a}_reflectance"] for r in ref]
            hp_r, mp_r = [hum(r)[1] for r in ref], [fn(r)[1] for r in ref]
            for _ in range(B // 2):
                pick = [blds[k] for k in RNG.integers(0, len(blds), len(blds))]
                im = np.array([i for bl in pick for i in gm.get(bl, [])], dtype=int)
                ir = [i for bl in pick for i in gr.get(bl, [])]
                if BAL:   # balanced over the classes present in the resample
                    gm_ = gold_m[im]
                    cls = sorted(set(gm_))
                    draws[name][0].append(float(np.mean([hm[im][gm_ == c].mean() for c in cls])
                                                - np.mean([mm[im][gm_ == c].mean() for c in cls])))
                else:
                    draws[name][0].append(float(hm[im].mean() - mm[im].mean()))
                g = [gold_r[i] for i in ir]
                if len(set(g)) == 2:
                    draws[name][1].append(balanced_acc(g, [hp_r[i] for i in ir]) - balanced_acc(g, [mp_r[i] for i in ir]))
        row["human_minus_model_ci"] = {m: {"material": [float(np.percentile(d[0], 2.5)), float(np.percentile(d[0], 97.5))],
                                           "reflectance": [float(np.percentile(d[1], 2.5)), float(np.percentile(d[1], 97.5))]}
                                       for m, d in draws.items()}
        out[f"{a}+{b}"] = row
    return out


def s1_time(doc):
    ts = sorted(datetime.fromisoformat(p[k].replace("Z", "+00:00")).timestamp()
                for t in doc["tasks"] for p in t["points"] for k in ("created_at", "updated_at") if p.get(k))
    ts += sorted(datetime.fromisoformat(t["completed_at"].replace("Z", "+00:00")).timestamp()
                 for t in doc["tasks"] if t.get("completed_at"))
    ts.sort()
    gaps = np.diff(ts)
    return {"active_hours_gap5min": float(gaps[gaps <= 300].sum() / 3600),
            "first": datetime.utcfromtimestamp(ts[0]).isoformat(), "last": datetime.utcfromtimestamp(ts[-1]).isoformat()}


# ── Stage 2 ──────────────────────────────────────────────────────────────────
def s2_ctx(export, base):
    """final_keys.stage2_context() for one annotator's export of the subset walks (no frozen-oracle check)."""
    ctx = {k: base[k] for k in ("episodes", "oracle", "manifest", "catalogue", "failed_markers", "opening_frames")}
    ctx["export"], ctx["markers"] = export, {}
    layout = {e["episode_id"]: e for e in json.loads(K.SITE_TASKS.read_text())["layout"]["episodes"]}
    type_frozen = spec.material_type_of()
    for eid in export:
        ep = base["episodes"][eid]
        anchors = {m["id"]: int(m["anchor_frame"][1:]) for m in layout[eid]["markers"]}
        surfaces = export[eid]["answers"]["surfaces"]
        ms = {}
        for mid, m in ep["markers"].items():
            s = surfaces[mid]
            hid = s.get("hierarchy_id")
            entry = hid if hid in base["catalogue"] else None
            frozen = {"entry": entry, "type": type_frozen.get(entry) if entry else None,
                      "reflectance": s.get("reflectance"), "finish": s.get("finish"), "shelter": s.get("shelter")}
            ref = C.paint_rule(entry, s.get("substrate_known"), s.get("substrate_hierarchy_id"), s.get("object_name"))
            ms[m["number"]] = {"id": mid, "side": m["side"], "frames": m["frames"], "surface": s, "frozen": frozen,
                               "ref": ref, "anchor_frame": anchors[mid],
                               "memory_target": export[eid]["checks"]["indoor_visibility"].get(mid) == ["none"]
                               if m["side"] == "indoor" else False}
        ctx["markers"][eid] = ms
    return ctx


def leaves(gold, elig, prefix=""):
    if isinstance(elig, dict):
        for k in elig:
            yield from leaves(gold.get(k) if isinstance(gold, dict) else None, elig[k], f"{prefix}.{k}" if prefix else k)
    else:
        v = tuple(sorted(map(str, gold))) if isinstance(gold, list) else gold
        if isinstance(v, tuple) and len(v) == 1:
            v = v[0]
        yield prefix, v, bool(elig)


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k != "notes":
                out.update(flat(v, f"{prefix}.{k}" if prefix else k))
        return out
    return {prefix: tuple(sorted(value)) if isinstance(value, list) else value}


def building(eid):
    return eid.split("_")[2]


def stage2(out):
    sel = json.loads(SEL_S2.read_text())
    walks = [w if isinstance(w, str) else w["episode_id"] for w in sel["order"]]
    annotator_1 = {e["episode_id"]: e for e in json.loads(C.ANN_S2.read_text())["episodes"]}
    exports = {"annotator_1": {w: annotator_1[w] for w in walks}}
    meta = {}
    for r, p in NEW_S2.items():
        doc = json.loads(p.read_text())
        eps = {e["episode_id"]: e for e in doc["episodes"]}
        assert set(eps) == set(walks), r
        assert all(e["status"] == "complete" for e in eps.values()), r
        exports[r] = eps
        meta[r] = {w: eps[w]["time_tracking"]["active_ms"] / 3.6e6 for w in walks}
    meta["annotator_1"] = {w: sel["minutes_first_annotator"][w] / 60 for w in walks}      # their site's active time

    # benchmark context: annotator_1's full context resolves the QC removals; each annotator gets the same QC and door flags
    base = K.stage2_context()
    ranges = K.load_ranges(C.RANGES)
    qc, door = K.load_qc(C.QC_DIR)
    qc["markers"] = K.resolve_qc_markers(qc, base)
    qc["cells"], _ = K.resolve_qc_cells(qc, base)
    ctxs = {r: s2_ctx(exports[r], base) for r in RATERS}
    items = [i for i in K.rows(C.S2_RING / "items.jsonl") if i["episode_id"] in walks]
    final_key = {r["item_id"]: r for r in K.rows(C.DATA / "stage2/answers.jsonl")}

    def keyed(item, rater):
        gold, elig, extra = K.derive(item, ctxs[rater], "final", ranges=ranges, qc=qc, door=door)
        extra.pop("accepted", None)
        elig, _ = K.apply_qc(item, gold, elig, qc)
        for cell in qc["cells"].get(item["item_id"], {}):
            K.unscore_cell(elig, cell)
        return gold, elig, extra

    cells = []        # one row per scored key cell of the benchmark (annotator_1's eligibility)
    mismatch = 0
    for item in items:
        per = {r: keyed(item, r) for r in RATERS}
        fk = final_key[item["item_id"]]
        if (per["annotator_1"][0], per["annotator_1"][1]) != (fk["gold"], fk["eligible"]):
            mismatch += 1
        lv = {r: {p: (v, e) for p, v, e in leaves(per[r][0], per[r][1])} for r in RATERS}
        for path, (v, e) in lv["annotator_1"].items():
            vals = {r: (lv[r][path][0] if lv[r][path][1] else NONE) for r in RATERS}
            cells.append({"item_id": item["item_id"], "family": item["family"], "episode_id": item["episode_id"],
                          "building": building(item["episode_id"]), "split": fk["split"], "field": path,
                          "scored": e, **{r: vals[r] for r in RATERS},
                          "relation": {r: per[r][2].get("relation") for r in RATERS} if item["family"] == "C_heating" else None,
                          "item": {k: item.get(k) for k in ("marker", "marker_a", "marker_b", "partner", "ask",
                                                            "direction", "condition")}})
    assert mismatch == 0, f"annotator_1's re-derivation differs from the final key on {mismatch} items"
    (out / "stage2_cells.jsonl").write_text("".join(json.dumps(c, default=list) + "\n" for c in cells))

    res = {"walks": len(walks), "buildings": len({building(w) for w in walks}), "items": len(items),
           "hours": {r: {"total": sum(v.values()), "per_walk_median": float(np.median(list(v.values())))}
                     for r, v in meta.items()}}

    # ── task-level agreement on the benchmark's scored key cells (deduplicated to one unit per label) ──
    scored = [c for c in cells if c["scored"]]
    units = defaultdict(dict)
    for c in scored:
        fam, it = c["family"], c["item"]
        if fam in ("P_surface",):
            k = (fam, c["field"], c["episode_id"], it["marker"])
        elif fam == "P_opening":
            k = (fam, c["field"], c["episode_id"])
        elif fam == "A_exposure":
            k = (fam, f"{it['direction']}.{it['condition']}.{c['field'].split('.')[1]}", c["episode_id"], c["field"].split(".")[0])
        elif fam == "B_passage":
            k = (fam, "passes", c["episode_id"], it["direction"], it["condition"])
        elif fam == "V_reseen":
            k = (fam, "images", c["episode_id"], it["marker"])
        elif fam == "D_same_type":
            k = (fam, "answer", c["episode_id"], tuple(sorted((it["marker_a"], it["marker_b"]))))
        elif fam == "C_heating":
            a, b = it["marker_a"], it["marker_b"]
            flip = a > b
            rel = {r: c["relation"][r] for r in RATERS}
            canon = {r: ({"a_lower": "b_lower", "b_lower": "a_lower"}.get(v, v) if flip else v) or NONE
                     for r, v in rel.items()}
            k = (fam, "relation", c["episode_id"], tuple(sorted((a, b))))
            units[k] = {"vals": tuple(canon[r] for r in RATERS), "building": c["building"], "split": c["split"]}
            continue
        else:          # memory families: the same labels as P / A / D, keyed only for memory targets
            k = (fam, c["field"], c["item_id"])
        units[k] = {"vals": tuple(c[r] for r in RATERS), "building": c["building"], "split": c["split"]}
    task_groups = {
        "Surface perception: material type": lambda k: k[0] == "P_surface" and k[1] == "reference_type",
        "Surface perception: catalogue entry": lambda k: k[0] == "P_surface" and k[1] == "reference_entry",
        "Surface perception: reflectance": lambda k: k[0] == "P_surface" and k[1] == "reflectance",
        "Surface perception: finish": lambda k: k[0] == "P_surface" and k[1] == "finish",
        "Surface perception: shelter": lambda k: k[0] == "P_surface" and k[1] == "shelter",
        "Door perception: width": lambda k: k[0] == "P_opening" and k[1] == "width",
        "Door perception: see-through": lambda k: k[0] == "P_opening" and k[1] == "see_through",
        "Door perception: blocking": lambda k: k[0] == "P_opening" and k[1] == "blocking",
        "Door perception: state": lambda k: k[0] == "P_opening" and k[1] == "state",
        "Exposure: sun": lambda k: k[0] == "A_exposure" and k[1].endswith("sun"),
        "Exposure: rain": lambda k: k[0] == "A_exposure" and k[1].endswith("rain"),
        "Exposure: from above (d1)": lambda k: k[0] == "A_exposure" and k[1].startswith("d1"),
        "Exposure: sideways (d2)": lambda k: k[0] == "A_exposure" and k[1].startswith("d2"),
        "Exposure: door open": lambda k: k[0] == "A_exposure" and ".open." in k[1],
        "Exposure: door sealed": lambda k: k[0] == "A_exposure" and ".sealed." in k[1],
        "Passage (exact set)": lambda k: k[0] == "B_passage",
        "Re-seen (exact frame set)": lambda k: k[0] == "V_reseen",
        "Same type (pair)": lambda k: k[0] == "D_same_type",
        "Heating (pair relation)": lambda k: k[0] == "C_heating",
    }
    res["tasks"] = {}
    for name, f in task_groups.items():
        sel_units = [u for k, u in units.items() if f(k)]
        res["tasks"][name] = stats([u["vals"] for u in sel_units], [u["building"] for u in sel_units])

    # key change rate per family on the scored benchmark items (item = all its scored cells equal)
    fam_items = defaultdict(lambda: defaultdict(list))
    for c in scored:
        fam_items[c["family"]][c["item_id"]].append(c)
    kc = {}
    for fam, its in fam_items.items():
        row = {"items": len(its), "cells": sum(len(v) for v in its.values())}
        for r in ("annotator_2", "annotator_3"):
            row[f"cells_differ_{r}"] = sum(c[r] != c["annotator_1"] for v in its.values() for c in v)
            row[f"items_differ_{r}"] = sum(any(c[r] != c["annotator_1"] for c in v) for v in its.values())
        row["cells_both_others_against_key"] = sum(c["annotator_2"] == c["annotator_3"] != c["annotator_1"] for v in its.values() for c in v)
        row["cells_unanimous"] = sum(c["annotator_2"] == c["annotator_3"] == c["annotator_1"] for v in its.values() for c in v)
        row["cells_other_unscorable"] = sum(NONE in (c["annotator_2"], c["annotator_3"]) for v in its.values() for c in v)
        kc[fam] = row
    res["key_change"] = kc

    # ── raw fields of the form (every annotated field, incl. gates and checks) ──
    raw = defaultdict(lambda: ([], []))
    for w in walks:
        flats = {r: {**flat(exports[r][w]["answers"]), **flat(exports[r][w]["checks"], "checks")} for r in RATERS}
        for path in flats["annotator_1"]:
            vals = tuple(flats[r].get(path) for r in RATERS)
            if all(v is None for v in vals):
                continue
            parts = path.split(".")
            if parts[0] == "surfaces":
                if parts[2] == "visibility":
                    continue                      # optional per-frame visibility (not part of the benchmark form)
                parts[1] = "I*" if parts[1].startswith("I") else "E*"
            if parts[0] == "checks" and parts[1] == "surfaces":
                parts[2] = "*"
            if parts[0] == "boundary_visibility":
                parts[1] = "*"
            if parts[0] == "checks" and parts[1] == "indoor_visibility":
                parts[2] = "*"
            if parts[0] == "pathways":
                continue                          # superseded by checks.opening_passage (never filled)
            cat = ".".join(parts)
            raw[cat][0].append(tuple(NONE if v is None else (",".join(v) if isinstance(v, tuple) else v) for v in vals))
            raw[cat][1].append(building(w))
    res["raw_fields"] = {k: stats(u, c, boot=False) for k, (u, c) in sorted(raw.items())}

    # door / surface material type from the raw form (paint rule applied)
    mt = ([], [])
    for w in walks:
        for mid in exports["annotator_1"][w]["answers"]["surfaces"]:
            v = []
            for r in RATERS:
                s = exports[r][w]["answers"]["surfaces"][mid]
                ref = C.paint_rule(s.get("hierarchy_id"), s.get("substrate_known"), s.get("substrate_hierarchy_id"),
                                   s.get("object_name"))
                v.append(ref["type"] or NONE)
            mt[0].append(tuple(v)); mt[1].append(building(w))
    res["marker_type_all_markers"] = stats(*mt)
    conf = Counter()
    for u in mt[0]:
        for i, j in itertools.combinations(range(3), 2):
            if u[i] != u[j]:
                conf[" vs ".join(sorted([u[i], u[j]]))] += 1
    res["marker_type_confusions"] = conf.most_common(20)

    # exposure against the ray test on the mesh (the benchmark scores exposure where annotator and ray test agree)
    ray = K.geokey_cells()
    rt = defaultdict(lambda: {"n": 0, **{r: 0 for r in RATERS}, "all3": 0})
    for c in scored:
        if c["family"] != "A_exposure":
            continue
        mk, ch = c["field"].split(".")
        d = c["item"]["direction"]
        lab = ray.get((c["item_id"], mk, ch, d))
        if lab not in ("hit", "not_hit"):
            continue
        for grp in (f"{d}.{ch}", "all"):
            rt[grp]["n"] += 1
            for r in RATERS:
                rt[grp][r] += c[r] == lab
            rt[grp]["all3"] += all(c[r] == lab for r in RATERS)
    res["ray_test"] = dict(rt)

    # gates: would each annotator's checks pass the site's gates on each walk / marker
    gates = {}
    for r in RATERS:
        g = Counter()
        for w in walks:
            e = exports[r][w]
            ok = (e["answers"]["scene"].get("crossing_valid") == "yes" and e["answers"]["scene"].get("canonical_context_clear") == "yes"
                  and e["answers"]["boundary"].get("object_identity_correct") == "yes"
                  and e["checks"].get("indoor_region_correct") == "yes" and e["checks"].get("exterior_region_correct") == "yes")
            g["walks_pass"] += ok
            for mid, s in e["checks"]["surfaces"].items():
                g["markers_pass"] += s.get("anchor_correct") == "yes" and s.get("same_surface_across_frames") == "yes"
                g["markers"] += 1
        gates[r] = dict(g)
    res["gates"] = gates

    # memory targets (indoor marker never seen again after the crossing)
    mem = ([], [])
    for w in walks:
        for mid in exports["annotator_1"][w]["checks"]["indoor_visibility"]:
            mem[0].append(tuple(exports[r][w]["checks"]["indoor_visibility"].get(mid) == ["none"] for r in RATERS))
            mem[1].append(building(w))
    res["memory_target"] = stats(*mem)

    # re-seen per frame (binary per indoor marker and post-crossing frame) and passage per element
    fr, pe = ([], []), ([], [])
    site = {e["id"]: e for e in json.loads((ROOT / "data/annotation_tasks/stage2/dataset.json").read_text())["episodes"]}
    for w in walks:
        post = [f["id"] for f in site[w]["frames"] if f["side"] == "exterior"]      # the photographs after the crossing
        for mid in exports["annotator_1"][w]["checks"]["indoor_visibility"]:
            sets = [set(exports[r][w]["checks"]["indoor_visibility"].get(mid) or []) for r in RATERS]
            for f in post:
                fr[0].append(tuple(f in s for s in sets)); fr[1].append(building(w))
        for d, conds in exports["annotator_1"][w]["checks"]["opening_passage"].items():
            for cond in conds:
                sets = [set(exports[r][w]["checks"]["opening_passage"][d][cond] or []) for r in RATERS]
                for el in ("sunlight", "rain", "air", "visible_light"):
                    pe[0].append(tuple(el in s for s in sets)); pe[1].append(f"{building(w)}")
    res["reseen_per_frame"] = stats(*fr)
    res["passage_per_element"] = stats(*pe)
    per_el = defaultdict(lambda: ([], []))
    for w in walks:
        for d, conds in exports["annotator_1"][w]["checks"]["opening_passage"].items():
            for cond in conds:
                sets = [set(exports[r][w]["checks"]["opening_passage"][d][cond] or []) for r in RATERS]
                for el in ("sunlight", "rain", "air", "visible_light"):
                    per_el[f"{cond}.{el}"][0].append(tuple(el in s for s in sets)); per_el[f"{cond}.{el}"][1].append(building(w))
    res["passage_by_element"] = {k: stats(u, c, boot=False) for k, (u, c) in sorted(per_el.items())}

    # sensitivity: annotator_3's "fiber_cement_board" on painted walls / ceilings (29 markers) read as the paint rule's plaster
    def type_of(r, w, mid, recode):
        s = exports[r][w]["answers"]["surfaces"][mid]
        hid = s.get("hierarchy_id")
        if recode and r == "annotator_3" and hid == "fiber_cement_board" and s.get("finish") == "painted":
            hid = "paint_matte"
        ref = C.paint_rule(hid, s.get("substrate_known"), s.get("substrate_hierarchy_id"),
                           (s.get("object_name") or "").replace("cieling", "ceiling"))
        return ref["type"] or NONE
    for tag, recode in (("as_annotated", False), ("annotator_3_fiber_cement_as_paint", True)):
        u, c = [], []
        for w in walks:
            for mid in exports["annotator_1"][w]["answers"]["surfaces"]:
                u.append(tuple(type_of(r, w, mid, recode) for r in RATERS)); c.append(building(w))
        res.setdefault("marker_type_sensitivity", {})[tag] = stats(u, c)

    # sealed / open passage by the door's pane (annotator_1's pane_transparency)
    sp = defaultdict(Counter)
    for w in walks:
        pane = exports["annotator_1"][w]["answers"]["boundary"].get("pane_transparency")
        for d in ("d1", "d2"):
            for cond in ("open", "sealed"):
                for r in RATERS:
                    v = exports[r][w]["checks"]["opening_passage"][d][cond]
                    sp[f"{d}.{cond}.{pane}"][f"{r}:{','.join(sorted(v or []))}"] += 1
    res["passage_by_pane"] = {k: dict(v) for k, v in sorted(sp.items())}

    # per walk: share of all scored cells unanimous, and time
    pw = {}
    for w in walks:
        cs = [c for c in scored if c["episode_id"] == w]
        pw[w] = {"cells": len(cs), "unanimous": float(np.mean([c["annotator_2"] == c["annotator_3"] == c["annotator_1"] for c in cs])) if cs else None,
                 "pct_annotator_2_vs_key": float(np.mean([c["annotator_2"] == c["annotator_1"] for c in cs])) if cs else None,
                 "pct_annotator_3_vs_key": float(np.mean([c["annotator_3"] == c["annotator_1"] for c in cs])) if cs else None,
                 **{f"hours_{r}": meta[r][w] for r in RATERS},
                 "split": next((c["split"] for c in cs), None)}
    res["per_walk"] = pw
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--balanced-all", action="store_true", help="material scores of models / annotators as balanced accuracy")
    args = ap.parse_args()
    global BAL
    BAL = args.balanced_all
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    s1, _ = stage1(out)
    s2 = stage2(out)
    (out / "agreement.json").write_text(json.dumps({"stage1": s1, "stage2": s2}, indent=1, default=str))
    print("wrote", out / "agreement.json")


if __name__ == "__main__":
    main()
