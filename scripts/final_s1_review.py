#!/usr/bin/env python3
"""Additions to the Stage 1 report: analyses computed from the same answers and keys.

Everything here is computed from the same predictions and keys with the frozen scorer's own code (final_score: Keys,
s1_cells, score_cells, balanced, rob_circular); no frozen number changes. Items marked exploratory were not in the
frozen analysis plan; the rest were planned but missing from the report. Output: <scores dir>/review_additions.json,
which scripts/final_s1_report.py reads when present.

  item 1   greedy reproduction: the main run vs a greedy repeat (final_s1_greedy_repeat.py) on the robustness subset;
           the sampling each stability rerun used (exploratory)
  item 2   class composition of the clear-cut sets; per-class recall; each configuration's answer shares
  item 5   eyes-off point counts per experiment
  item 7   material balanced accuracy over the classes with >= 20 test points, and with the rare classes pooled
           (exploratory)
  item 8   the material-name-only arm on balanced accuracy, with the main run on the same points (exploratory)
  item 9   porosity by finish: points whose surface is painted or coated (their Stage 2 finish answer, or a paint label)
           vs untreated (exploratory)
  item 10  internal consistency: the S1-P band vs the band the catalogue lookup gives for the material the same
           configuration named in S1-A (lookup_own, planned); and the lookup's own score
  item 11  option rotation: the all-rotations-right score expected from run-to-run noise alone (per-point success rate
           from the repeat draws: stability reruns for sampling configurations, the greedy repeat for greedy ones)
           vs the observed score; the remainder is order sensitivity (exploratory)
  plan     the baselines (majority, SigLIP, OpenCLIP, object-prior and gold-material lookups) on the current keys
  Holm     with configurations beyond the frozen 16, the frozen 16 keep their frozen Holm p-values and the added
           configurations are corrected among themselves
  --balanced-all (the paper's numbers): final_score.BALANCED_ALL on, every accuracy
           here balanced over the key's classes (first-sample and expected scores too); the frozen 16 are then
           Holm-corrected among themselves on the balanced comparisons (the frozen p-values are for plain accuracy)

  .venv_final_stats/bin/python scripts/final_s1_review.py --scores results/scores/<dir> \\
      --runs <the report's run roots> [--frozen-scores results/scores/reference/stage1_open16]
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_score as FS  # noqa: E402

S = FS.S
RES = C.RESULTS
GREEDY = RES / "stage1_greedy_repeat"
STABILITY = RES / "stage1"
BASELINES = [RES / "baselines"]
STAGE2_EXPORT = C.ROOT / "annotations/annotator_1_stage2.json"
ROT = ["rotation:1", "rotation:2"]
COATED = {"painted", "coated_sealed", "glazed"}
BANDS = {"thermal_mass": ("low", "medium", "high"), "porosity": ("non-porous", "semi-porous", "porous")}


def sampled(label):
    """Configurations whose main run samples (thinking models, closed reasoning models): their stability reruns are
    draws of the same policy. Greedy configurations need the greedy repeat."""
    return label.endswith("_think") or "thinking" in label or label.startswith(("gpt-", "claude-"))


def first(sc, c):
    return sc[c.cid]["values"][0]


def blk(x):
    return None if x is None else {"value": x.get("value"), "ci": x.get("ci")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", required=True, type=Path)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--frozen-scores", type=Path, default=RES / "scores/reference/stage1_open16")
    ap.add_argument("--no-bootstrap", action="store_true")
    ap.add_argument("--balanced-all", action="store_true")
    a = ap.parse_args()
    FS.BALANCED_ALL = a.balanced_all
    BAL = a.balanced_all

    def acc(pairs):
        """(score, key) pairs -> plain mean, or balanced over the keys."""
        pairs = list(pairs)
        if not pairs:
            return None
        return FS.bal_mean(pairs) if BAL else FS.mean(x for x, _ in pairs)
    if a.no_bootstrap:
        FS.BOOT_CHECK = False
    scores = json.loads((a.scores / "scores.json").read_text())
    configs = list(scores["experiments"]["S1-A"]["configs"])
    keys = FS.Keys(C.DATA, "test")
    runs = FS.discover(a.runs) + FS.discover(BASELINES)
    for run in FS.discover([GREEDY]) if GREEDY.exists() else []:
        for r in run.rows:
            r["variant"] = "repeat:greedy"
        runs.append(run)
    preds = FS.Predictions(runs)
    sco = FS.Scorer(keys, preds)
    A = FS.s1_cells(keys, "S1-A")
    P = [c for c in FS.s1_cells(keys, "S1-P") if c.field != "heat_capacity_estimate"]
    mat, ref = FS.by_field(A, "material"), FS.by_field(A, "reflectance")
    cc = {f: [c for c in FS.by_field(P, f) if c.tags.get("clear_cut")] for f in ("thermal_mass", "porosity")}
    out = {"created": "2026-12-12", "configs": configs, "notes": []}

    # item 2: composition, per-class recall, answer shares
    comp = {}
    for exp in ("S1-P", "S1-P2"):
        cs = [c for c in FS.s1_cells(keys, exp) if c.tags.get("clear_cut")]
        comp[exp] = {f: dict(Counter(c.gold for c in cs if c.field == f)) for f in ("thermal_mass", "porosity")}
    out["clear_cut_composition"] = comp
    per = {}
    for label in configs:
        sp = sco.scores(label, "S1-P", "P", P)
        if not sp:
            continue
        r = {}
        for f, cs in cc.items():
            vals = Counter(first(sp, c) for c in cs)
            n = sum(vals.values())
            r[f] = {"recall": {g: FS.mean(sp[c.cid]["mean"] for c in cs if c.gold == g) for g in sorted({c.gold for c in cs})},
                    "answer_share": {str(k): v / n for k, v in vals.items()}, "n": n}
        per[label] = r
    out["physics_classes"] = per

    # item 5: eyes-off counts
    eo = {}
    for exp in ("S1-A", "S1-A2", "S1-P", "S1-P2"):
        cs = FS.s1_cells(keys, exp)
        for f in ("material", "reflectance", "thermal_mass", "porosity"):
            sub = [c for c in cs if c.field == f and (f in ("material", "reflectance") or c.tags.get("clear_cut"))]
            if sub:
                e = [c for c in sub if c.tags.get("eyes_off")]
                eo[f"{exp} {f}"] = {"cells": len(sub), "eyes_off": len(e), "eyes_off_buildings": len({c.building for c in e})}
    out["eyes_off_counts"] = eo

    # item 7: material balanced over classes with >= 20 points; rare classes pooled
    n_by = Counter(c.gold for c in mat)
    big = sorted(g for g, n in n_by.items() if n >= 20)
    rare = sorted(g for g, n in n_by.items() if n < 20)
    m7 = {}
    for label in configs:
        sa = sco.scores(label, "S1-A", "A", A)
        if not sa:
            continue
        keep = [c for c in mat if c.cid in sa]
        b20 = FS.balanced([c for c in keep if c.gold in big], sa)
        pooled = S.summarize_stratified([sa[c.cid]["mean"] for c in keep],
                                        [c.gold if c.gold in big else "rare pooled" for c in keep],
                                        [c.building for c in keep], bootstrap=FS.BOOT_CHECK)
        m7[label] = {"balanced_ge20": blk(b20), "balanced_rare_pooled": blk(pooled),
                     "balanced_all": blk(FS.balanced(keep, sa))}
    out["material_balanced_robust"] = {"classes_ge20": big, "rare_pooled": rare,
                                      "rare_points": {g: n_by[g] for g in rare}, "per_config": m7}

    # item 8: material name only, balanced
    m8 = {}
    for label in configs:
        cond = sco._variant_cond(label, "S1-P", "material:given", "P")
        sv = sco.scores(label, "S1-P", cond, P, "material:given")
        sm = sco.scores(label, "S1-P", "P", P)
        if not sv or not sm:
            continue
        r = {}
        for f, cs in cc.items():
            have = [c for c in cs if c.cid in sv and any(st != "missing" for st in sv[c.cid]["statuses"])]
            if not have:
                continue
            k = len({c.gold for c in have})
            maj = Counter(c.gold for c in have).most_common(1)[0][1] / len(have)
            r[f] = {"points": len(have), "classes": k, "majority_acc": 1 / k if BAL else maj, "majority_balanced": 1 / k,
                    "name_only": {"acc": FS.acc_value(have, sv), "balanced": blk(FS.balanced(have, sv))},
                    "main": {"acc": FS.acc_value(have, sm), "balanced": blk(FS.balanced(have, sm))}}
        m8[label] = r
    out["name_only_balanced"] = m8

    # item 9: porosity by finish
    export = json.loads(STAGE2_EXPORT.read_text())
    finish = {}
    for e in export["episodes"]:
        for sid, s in (e["answers"].get("surfaces") or {}).items():
            finish[f"{e['episode_id']}:{sid}"] = s.get("finish")
    coat = {}
    for sid, row in keys.s1.items():
        src = row.get("source")
        if src == "level2_surface":
            f = finish.get(row.get("point_id"))
            coat[sid] = None if f is None else f in COATED
        elif src == "stage1":
            coat[sid] = "paint" in (row.get("human_material") or "").lower()
        else:
            coat[sid] = None
    pcs = cc["porosity"]
    groups = {"coated": [c for c in pcs if coat.get(c.item_id) is True],
              "untreated": [c for c in pcs if coat.get(c.item_id) is False]}
    m9 = {"definition": "coated = their Stage 2 finish painted / coated_sealed / glazed, or a Stage 1 label with 'paint'; "
                        "untreated = every other Stage 1 point and Stage 2 marker with another finish; Stage 2 doors left out",
          "composition": {g: dict(Counter(c.gold for c in cs)) for g, cs in groups.items()}, "per_config": {}}
    for label in configs:
        sp = sco.scores(label, "S1-P", "P", P)
        if not sp:
            continue
        r = {}
        for g, cs in groups.items():
            por = [c for c in cs if c.gold == "porous"]
            r[g] = {"acc": FS.acc_value(cs, sp), "n": len(cs),
                    "porous_called_non_porous": FS.mean(float(first(sp, c) == "non-porous") for c in por) if por else None,
                    "n_porous": len(por)}
        m9["per_config"][label] = r
    out["porosity_by_finish"] = m9

    # item 10: internal consistency with the configuration's own material
    m10 = {}
    for label in configs:
        sp = sco.scores(label, "S1-P", "P", P)
        sl = sco.scores(f"baseline:lookup_own:{label}", "S1-P", "P", P)
        if not sp or not sl:
            continue
        r = {}
        for f, cs in cc.items():
            both = [c for c in cs if first(sl, c) in BANDS[f] and first(sp, c) in BANDS[f]]
            r[f] = {"consistent": FS.mean(float(first(sp, c) == first(sl, c)) for c in both), "n": len(both),
                    "lookup_own_balanced": blk(FS.balanced(cs, sl)), "model_balanced": blk(FS.balanced(cs, sp))}
        m10[label] = r
    out["internal_consistency"] = m10

    # item 11: noise vs order sensitivity in the option rotation
    asked = defaultdict(set)
    for (lab, ex, cond, var), g in preds.groups.items():
        if ex == "S1-P" and var in ROT:
            for key in g:
                asked[key].add(var)
    part = [c for c in P if asked.get((c.item_id, c.round))]
    circ = sco.rob_circular("S1-P", P, lambda l: "P", ROT)
    m11 = {}
    for label in configs:
        ob = circ.get(label)
        sm = sco.scores(label, "S1-P", "P", part)
        if not ob or not sm:
            continue
        reps = [v for v in (["stability:1", "stability:2", "stability:3"] if sampled(label) else ["repeat:greedy"])]
        svs = [s for s in (sco.scores(label, "S1-P", "P", part, v) for v in reps) if s]
        if not svs:
            m11[label] = {"observed": ob.get("circular_acc", {}).get("value"), "main_acc": ob.get("main_acc"),
                          "expected_noise_only": None, "draws": 0}
            continue
        exp_, main_, obs_ = [], [], []
        for c in part:
            draws = [sm[c.cid]["oks"][0]] + [s[c.cid]["oks"][0] for s in svs
                                            if c.cid in s and s[c.cid]["statuses"][0] != "missing"]
            if len(draws) < 2:
                continue
            p = sum(draws) / len(draws)
            exp_.append((p ** (1 + len(asked[(c.item_id, c.round)])), c.gold))
            main_.append((float(sm[c.cid]["oks"][0]), c.gold))
        m11[label] = {"observed": ob.get("circular_acc", {}).get("value"), "main_acc": ob.get("main_acc"),
                      "cells": len(exp_), "main_acc_on_cells": acc(main_), "expected_noise_only": acc(exp_),
                      "draws": 1 + len(svs), "repeat_source": "stability reruns" if sampled(label) else "greedy repeat"}
    out["rotation_noise"] = m11

    # item 1: greedy reproduction and the stability sampling
    m1 = {}
    for label in configs:
        rec = {}
        st = STABILITY / label / "stability_1" / "run.json"
        if st.exists():
            j = json.loads(st.read_text())
            rec["stability_sampling"] = j.get("sampling")
            rec["stability_temperature"] = j.get("temperature")
        if not sampled(label):
            for exp, cells, cond in (("S1-A", A, "A"), ("S1-P", P, "P")):
                sm = sco.scores(label, exp, cond, cells)
                sv = sco.scores(label, exp, cond, cells, "repeat:greedy")
                if not sm or not sv:
                    continue
                have = [c for c in cells if c.cid in sv and sv[c.cid]["statuses"][0] != "missing"]
                if have:
                    rec[exp] = {"cells": len(have), "changed": FS.mean(float(first(sv, c) != first(sm, c)) for c in have),
                                "main_acc": acc((float(sm[c.cid]["oks"][0]), c.gold) for c in have),
                                "repeat_acc": acc((float(sv[c.cid]["oks"][0]), c.gold) for c in have)}
        m1[label] = rec
    out["reruns"] = m1

    # baselines on the current keys
    bl = {}
    names = ["baseline:majority", "baseline:siglip", "baseline:openclip", "baseline:object_prior_lookup",
             "baseline:lookup_gold_material"]
    for b in names:
        r = {}
        sa = sco.scores(b, "S1-A", "A", A) or sco.scores(b, "S1-A", (preds.conditions(b, "S1-A") or ["A"])[0], A)
        if sa:
            keep = [c for c in mat if c.cid in sa]
            r["material"] = {"acc": blk(FS.prop(keep, sa)), "balanced": blk(FS.balanced(keep, sa)),
                             "balanced_ge20": blk(FS.balanced([c for c in keep if c.gold in big], sa))}
            r["reflectance_balanced"] = blk(FS.balanced([c for c in ref if c.cid in sa], sa))
        conds = preds.conditions(b, "S1-P")
        sp = sco.scores(b, "S1-P", conds[0], P) if conds else None
        if sp:
            for f, cs in cc.items():
                r[f] = {"acc": blk(FS.prop(cs, sp)), "balanced": blk(FS.balanced(cs, sp))}
        if r:
            bl[b.split(":", 1)[1]] = r
    out["baselines"] = bl

    # Holm: frozen family kept; added configurations corrected among themselves
    frozen = json.loads((a.frozen_scores / "scores.json").read_text())
    fz = {(c["experiment"], c["metric"], c["a"]): c["p_holm"] for c in frozen["comparisons"]}
    frozen_cfgs = set(frozen["experiments"]["S1-A"]["configs"])
    extra = [c for c in scores["comparisons"] if c["a"] not in frozen_cfgs]
    hx = S.holm([c.get("p") for c in extra]) if extra else []
    disp = {}
    for c in scores["comparisons"]:
        k = (c["experiment"], c["metric"], c["a"])
        disp["|".join(k)] = {"p_holm_display": fz.get(k), "family": "frozen (60)"} if c["a"] in frozen_cfgs else None
    if BAL:   # balanced comparisons: the frozen 16 corrected among themselves, as the plan's family but balanced
        fc = [c for c in scores["comparisons"] if c["a"] in frozen_cfgs]
        for c, h in zip(fc, S.holm([c.get("p") for c in fc])):
            disp["|".join((c["experiment"], c["metric"], c["a"]))] = {"p_holm_display": h,
                                                                      "family": f"frozen configurations, balanced ({len(fc)})"}
    for c, h in zip(extra, hx):
        disp["|".join((c["experiment"], c["metric"], c["a"]))] = {"p_holm_display": h, "family": f"added ({len(extra)})"}
    out["holm_display"] = disp
    out["frozen_configs"] = sorted(frozen_cfgs)

    (a.scores / "review_additions.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(a.scores / "review_additions.json")


if __name__ == "__main__":
    main()
