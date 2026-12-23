#!/usr/bin/env python3
"""The comparisons behind the paper's Stage 1 claims, from the scorer's own code, balanced over the key's classes.

  1. The confirmatory comparisons of the analysis plan: the six headline measures, each configuration against the
     stage's reference, Holm within each stage and model group (open / closed).
  2. Paired differences (building-clustered; Benjamini-Hochberg within each block): best closed vs best open
     configuration; reasoning on minus off; the material given in text minus the main run.
  3. Thermal mass on the clear-cut points whose material the configuration named correctly.
  4. Knowing vs using: on those points, physics from the photograph vs from the material given in text.
  5. Reasoning gain on physics minus reasoning gain on material, averaged over the seven pairs (building bootstrap).

The paper's version leaves out textiles and compares the points answered in both arms:
  BM_S1_THERMAL_EXCLUDE=textile .venv_stats/bin/python scripts/final_paper_evidence.py --answered-both \
      --s1-scores results/scores/reference/stage1_paper --out results/scores/reproduced/paper_evidence
"""
import argparse
import json
from pathlib import Path
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_score as FS  # noqa: E402

S = FS.S
FS.BALANCED_ALL = True
RES = C.RESULTS
SC = RES / "scores"
H = {"S1-A: material balanced accuracy (15 options)", "S1-A: reflectance balanced accuracy",
     "S2-P: material type balanced accuracy", "Q-HS: pair-level balanced accuracy", "Q-RS: balanced accuracy",
     "Q-ST: balanced accuracy"}
PAIRS = [("qwen36_35b_a3b_fp8", "qwen36_35b_a3b_fp8_think"), ("qwen36_27b_fp8", "qwen36_27b_fp8_think"),
         ("minicpmv47_35b_a3b_fp8", "minicpmv47_35b_a3b_fp8_think"), ("glm46v_flash", "glm46v_flash_think"),
         ("ovis25_9b", "ovis25_9b_think"), ("internvl35_14b", "internvl35_14b_think"),
         ("kimivl_a3b_instruct_freetext", "kimivl_a3b_thinking2506_freetext")]
S1_ROOTS = [RES / "stage1"]
CLOSED_PREFIX = ("gpt-", "claude-", "gemini-")
S1_ALL, S2_ALL = SC / "reference/stage1_all_balanced", SC / "reference/stage2_all_balanced"
ANSWERED_BOTH = False      # --answered-both: the text-arm comparisons only on points answered in both arms
FROZEN16 = set(json.loads((SC / "reference/stage1_open16/scores.json").read_text())["experiments"]["S1-A"]["configs"])


def closed(label):
    return label.startswith(CLOSED_PREFIX)


def confirmatory():
    """Holm over the plan's H headlines, per stage and model group, from the reports' own comparison p-values."""
    groups = {
        "Stage 1, open (frozen 16 vs minicpmv47_35b_a3b_fp8_think)": (S1_ALL, lambda a: a in FROZEN16),
        "Stage 1, closed (7 models)": (S1_ALL, closed),
        "Stage 2, open (7 vs minicpmv47_35b_a3b_fp8)": (S2_ALL, lambda a: not closed(a) and not a.startswith("baseline")),
        "Stage 2, closed (7 models)": (S2_ALL, closed),
    }
    out = {}
    for name, (d, keep) in groups.items():
        cs = [c for c in json.loads((d / "scores.json").read_text())["comparisons"]
              if keep(c["a"]) and f"{c['experiment']}: {c['metric']}" in H]
        holm, bholm = S.holm([c["p"] for c in cs]), S.holm([c.get("boot_p") for c in cs])
        out[name] = {"source": str(d.relative_to(RES)), "m": len(cs), "comparisons": [
            {"headline": f"{c['experiment']}: {c['metric']}", "a": c["a"], "reference": c["b"], "diff": c["diff"],
             "ci": c["ci"], "p": c["p"], "p_holm_plan": h, "boot_p_holm_plan": bh,
             "p_holm_report": c.get("p_holm"), "units": c["n"], "buildings": c["clusters"]}
            for c, h, bh in zip(cs, holm, bholm)]}
    return out


def blk(d):
    return None if d is None else {k: d.get(k) for k in ("value", "diff", "ci", "p", "boot_ci", "boot_p", "n", "clusters")
                                   if k in d}


def stage1():
    keys = FS.Keys(C.DATA, "test")
    runs = [r for r in FS.discover(S1_ROOTS) if not r.label.startswith("qwen38")]
    sco = FS.Scorer(keys, FS.Predictions(runs))
    A = FS.s1_cells(keys, "S1-A")
    P = [c for c in FS.s1_cells(keys, "S1-P") if c.field != "heat_capacity_estimate"]
    mat, ref = FS.by_field(A, "material"), FS.by_field(A, "reflectance")
    cc = {f: [c for c in FS.by_field(P, f) if c.tags.get("clear_cut")] for f in ("thermal_mass", "porosity")}
    frozen = json.loads((S1_ALL / "scores.json").read_text())["experiments"]
    sa = {l: sco.scores(l, "S1-A", "A", A) for l in sco.p.labels}
    sp = {l: sco.scores(l, "S1-P", "P", P) for l in sco.p.labels}
    sa, sp = {l: v for l, v in sa.items() if v}, {l: v for l, v in sp.items() if v}
    # the balanced scoring's numbers must come out unchanged
    for l in sa:
        got = FS.acc_value([c for c in mat if c.cid in sa[l]], sa[l])
        want = frozen["S1-A"]["configs"][l]["material"]["overall"]["value"]
        assert abs(got - want) < 1e-9, (l, got, want)
        got = FS.balanced(cc["thermal_mass"], sp[l], boot=False)["value"]
        want = frozen["S1-P"]["configs"][l]["thermal_clear_cut"]["balanced"]["value"]
        assert abs(got - want) < 1e-9, (l, got, want)
    metrics = {"material (balanced)": (mat, sa, True), "reflectance (balanced)": (ref, sa, True),
               "thermal mass, clear-cut (balanced)": (cc["thermal_mass"], sp, True),
               "porosity, clear-cut (balanced)": (cc["porosity"], sp, True)}
    open_ = [l for l in sa if not closed(l)]
    out = {"closed_vs_best_open": {}, "reasoning_on_minus_off": {}, "material_given_minus_main": {},
           "thermal_given_material_right": {}}
    for m, (cells, sc, strata) in metrics.items():
        val = {l: (FS.balanced(cells, sc[l], boot=False)["value"] if strata else
                   FS.mean(sc[l][c.cid]["mean"] for c in cells if c.cid in sc[l])) for l in sc}
        best_open = max(open_, key=val.get)
        best_closed = max((l for l in sc if closed(l)), key=val.get)
        d = FS.paired(cells, sc[best_closed], sc[best_open], strata=strata)
        out["closed_vs_best_open"][m] = {"closed": best_closed, "closed_value": val[best_closed], "open": best_open,
                                         "open_value": val[best_open], **blk(d)}
    rows = []
    for off, on in PAIRS:
        for m, (cells, sc, strata) in metrics.items():
            d = FS.paired(cells, sc[on], sc[off], strata=strata)
            rows.append({"pair": f"{on} - {off}", "metric": m, **blk(d)})
    for r, q in zip(rows, S.benjamini_hochberg([r["p"] for r in rows])):
        r["q_bh"] = q
    out["reasoning_on_minus_off"] = rows
    rows = []
    for l in sa:
        cond = sco._variant_cond(l, "S1-P", "material:given", "P")
        sv = sco.scores(l, "S1-P", cond, P, "material:given")
        if not sv:
            continue
        for f in ("thermal_mass", "porosity"):
            have = [c for c in cc[f] if c.cid in sv and any(st != "missing" for st in sv[c.cid]["statuses"])]
            if ANSWERED_BOTH:
                have = [c for c in have if sv[c.cid]["answered"] == 1 and sp[l][c.cid]["answered"] == 1]
            if len({c.gold for c in have}) < 2:
                continue
            d = FS.paired(have, sv, sp[l], strata=True)
            rows.append({"config": l, "metric": f"{f}, clear-cut (balanced)", "points": len(have),
                         "given": FS.balanced(have, sv, boot=False)["value"],
                         "main": FS.balanced(have, sp[l], boot=False)["value"], **blk(d)})
    for r, q in zip(rows, S.benjamini_hochberg([r["p"] for r in rows])):
        r["q_bh"] = q
    out["material_given_minus_main"] = rows
    mat_by_item = {c.item_id: c for c in mat}
    for l in sa:
        vals, cl, gs = [], [], []
        for c in cc["thermal_mass"]:
            a = mat_by_item.get(c.item_id)
            if a is None or a.cid not in sa[l] or c.cid not in sp[l] or sa[l][a.cid]["mean"] < 1:
                continue
            vals.append(sp[l][c.cid]["mean"])
            cl.append(c.building)
            gs.append(c.gold)
        out["thermal_given_material_right"][l] = blk(FS.summ(vals, gs, cl)) | {"points": len(vals)}
    out["knowing_vs_using"] = knowing_vs_using(sco, sa, sp, mat, cc, P)
    out["reasoning_gain_difference"] = reasoning_did(sa, sp, mat, cc)
    out["reasoning_gain_difference_without_kimi"] = reasoning_did(sa, sp, mat, cc,
                                                                  pairs=[p for p in PAIRS if not p[0].startswith("kimi")])
    return out


def knowing_vs_using(sco, sa, sp, mat, cc, P):
    """Points whose material the configuration named right from the photograph: physics band from the photograph
    (main run) vs from the material given in text (material:given arm), same points, plain accuracy."""
    mat_by_item = {c.item_id: c for c in mat}
    rows = []
    for l in sa:
        cond = sco._variant_cond(l, "S1-P", "material:given", "P")
        sv = sco.scores(l, "S1-P", cond, P, "material:given")
        if not sv:
            continue
        for f in ("thermal_mass", "porosity"):
            have = [c for c in cc[f] if c.cid in sv and c.cid in sp[l] and mat_by_item.get(c.item_id) is not None
                    and mat_by_item[c.item_id].cid in sa[l] and sa[l][mat_by_item[c.item_id].cid]["mean"] >= 1]
            if ANSWERED_BOTH:
                have = [c for c in have if sv[c.cid]["answered"] == 1 and sp[l][c.cid]["answered"] == 1]
            if len({c.gold for c in have}) < 2:
                continue
            d = FS.paired(have, sv, sp[l], strata=True)
            rows.append({"config": l, "metric": f"{f}, clear-cut, material named right (balanced)", "points": len(have),
                         "given": FS.acc_value(have, sv), "photo": FS.acc_value(have, sp[l]), **blk(d)})
    for r, q in zip(rows, S.benjamini_hochberg([r["p"] for r in rows])):
        r["q_bh"] = q
    return rows


def reasoning_did(sa, sp, mat, cc, B=2000, seed=20261209, pairs=None):
    """Mean over the seven pairs of (on - off) on each metric, and physics gain minus material gain, with one building
    bootstrap shared by every cell set (so the difference keeps the pairing)."""
    import numpy as np
    PAIRS_ = pairs or PAIRS
    sets = {"material": (mat, sa, True), "thermal": (cc["thermal_mass"], sp, True), "porosity": (cc["porosity"], sp, True)}
    data = {}
    for m, (cells, sc, strata) in sets.items():
        keep = [c for c in cells if all(c.cid in sc[l] for p in PAIRS_ for l in p)]
        b = np.array([str(c.building) for c in keep])
        g = np.array([str(c.gold) for c in keep])
        gains = np.array([[sc[on][c.cid]["mean"] - sc[off][c.cid]["mean"] for c in keep] for off, on in PAIRS_], float)
        on_v = np.array([[sc[on][c.cid]["mean"] for c in keep] for off, on in PAIRS_], float)
        off_v = np.array([[sc[off][c.cid]["mean"] for c in keep] for off, on in PAIRS_], float)
        data[m] = (b, g, on_v, off_v, strata, len(keep))

    def stat(m, idx):
        b, g, on_v, off_v, strata, _ = data[m]
        if not strata:
            return float((on_v[:, idx].mean(1) - off_v[:, idx].mean(1)).mean())
        gs = g[idx]
        levels = [x for x in sorted(set(g)) if (gs == x).sum() > 0]   # classes a resample misses are left out of it
        if not levels:
            return float("nan")
        on_b = np.mean([on_v[:, idx][:, gs == x].mean(1) for x in levels], 0)
        off_b = np.mean([off_v[:, idx][:, gs == x].mean(1) for x in levels], 0)
        return float((on_b - off_b).mean())

    blds = sorted(set().union(*(set(d[0]) for d in data.values())))
    pos = {m: {x: np.where(d[0] == x)[0] for x in blds} for m, d in data.items()}
    rng = np.random.default_rng(seed)
    point = {m: stat(m, np.arange(data[m][5])) for m in data}
    dist = {k: [] for k in ("material", "thermal", "porosity", "thermal - material", "porosity - material")}
    for _ in range(B):
        pick = rng.integers(0, len(blds), size=len(blds))
        v = {}
        for m in data:
            idx = np.concatenate([pos[m][blds[j]] for j in pick])
            v[m] = stat(m, idx) if idx.size else float("nan")
        for m in data:
            dist[m].append(v[m])
        dist["thermal - material"].append(v["thermal"] - v["material"])
        dist["porosity - material"].append(v["porosity"] - v["material"])
    point["thermal - material"] = point["thermal"] - point["material"]
    point["porosity - material"] = point["porosity"] - point["material"]
    out = {"pairs": [f"{on} - {off}" for off, on in PAIRS_], "resamples": B, "seed": seed,
           "cells": {m: data[m][5] for m in data}, "buildings": len(blds)}
    for k, d in dist.items():
        d = np.array([x for x in d if not np.isnan(x)])
        out[k] = {"diff": point[k], "ci": S.percentile_ci(d), "p": S.bootstrap_p(d), "resamples_used": int(d.size)}
    return out


def fmt(x):
    return "—" if x is None else f"{100 * x:.1f}"


def ci(d):
    return f"[{100 * d['ci'][0]:+.1f}, {100 * d['ci'][1]:+.1f}]" if d.get("ci") else ""


def markdown(res):
    L = ["# Evidence behind the paper's claims, balanced accuracy", "",
         "All numbers from the frozen scorer's code; test split; 95% building-clustered intervals. Differences in points.", "",
         "## 1. Confirmatory comparisons (plan section 8: the six H headlines, Holm within each stage and model group)", ""]
    for g, v in res["confirmatory"].items():
        L += [f"### {g} (m = {v['m']}; source `{v['source']}`)", "",
              "| headline | configuration | difference [95%] | p | Holm p (plan) | Holm p (report) |", "|---|---|---|---|---|---|"]
        for c in v["comparisons"]:
            L.append(f"| {c['headline']} | {c['a']} | {100 * c['diff']:+.1f} {ci(c)} | {c['p']:.4f} | "
                     f"**{c['p_holm_plan']:.4f}** | {c['p_holm_report']:.4f} |")
        L.append("")
    s1 = res["stage1"]
    L += ["## 2. Stage 1: best closed vs best open (paired, exploratory)", "",
          "| metric | closed | open | difference [95%] | p |", "|---|---|---|---|---|"]
    for m, d in s1["closed_vs_best_open"].items():
        L.append(f"| {m} | {d['closed']} {fmt(d['closed_value'])} | {d['open']} {fmt(d['open_value'])} | "
                 f"{100 * d['diff']:+.1f} {ci(d)} | {d['p']:.4f} |")
    L += ["", "## 3. Stage 1: reasoning on minus off (paired; BH over the 28)", "",
          "| pair | metric | difference [95%] | p | q (BH) |", "|---|---|---|---|---|"]
    for r in s1["reasoning_on_minus_off"]:
        L.append(f"| {r['pair']} | {r['metric']} | {100 * r['diff']:+.1f} {ci(r)} | {r['p']:.4f} | {r['q_bh']:.4f} |")
    L += ["", "## 4. Stage 1: material given in text minus the main run (same clear-cut points; BH)", "",
          "| configuration | metric | given | main | difference [95%] | q (BH) |", "|---|---|---|---|---|---|"]
    for r in s1["material_given_minus_main"]:
        L.append(f"| {r['config']} | {r['metric']} | {fmt(r['given'])} | {fmt(r['main'])} | {100 * r['diff']:+.1f} {ci(r)} | "
                 f"{r['q_bh']:.4f} |")
    L += ["", "## 5. Stage 1: thermal mass on clear-cut points whose material the configuration named correctly", "",
          "| configuration | points | thermal band right [95%] |", "|---|---|---|"]
    for l, d in sorted(s1["thermal_given_material_right"].items(), key=lambda kv: -kv[1]["value"]):
        L.append(f"| {l} | {d['points']} | {fmt(d['value'])} [{fmt(d['ci'][0])}, {fmt(d['ci'][1])}] |")
    L += ["", "## 6. Knowing vs using: points whose material the configuration named right (photo vs material in text; BH)", "",
          "| configuration | metric | points | from text | from photo | difference [95%] | q (BH) |", "|---|---|---|---|---|---|---|"]
    for r in s1["knowing_vs_using"]:
        L.append(f"| {r['config']} | {r['metric']} | {r['points']} | {fmt(r['given'])} | {fmt(r['photo'])} | "
                 f"{100 * r['diff']:+.1f} {ci(r)} | {r['q_bh']:.4f} |")
    d = s1["reasoning_gain_difference"]
    L += ["", f"## 7. Reasoning gain, mean over the seven pairs (building bootstrap, {d['resamples']} resamples; exploratory)", "",
          "| quantity | difference [95%] | bootstrap p |", "|---|---|---|"]
    for k in ("material", "thermal", "porosity", "thermal - material", "porosity - material"):
        L.append(f"| {k} | {100 * d[k]['diff']:+.1f} {ci(d[k])} | {d[k]['p']:.4f} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--s1-scores", type=Path, help="the balanced Stage 1 scoring to read (default: the reference report stage1_all_balanced)")
    ap.add_argument("--s2-scores", type=Path, help="the balanced Stage 2 scoring to read (default: the reference report stage2_all_balanced)")
    ap.add_argument("--answered-both", action="store_true",
                    help="material-given comparisons only on the points answered (no cannot_tell, invalid or cut-off "
                         "answer) in both arms")
    a = ap.parse_args()
    global S1_ALL, S2_ALL, ANSWERED_BOTH
    S1_ALL, S2_ALL, ANSWERED_BOTH = (a.s1_scores or S1_ALL).resolve(), (a.s2_scores or S2_ALL).resolve(), a.answered_both
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"s1_scores": str(S1_ALL.relative_to(RES)), "s2_scores": str(S2_ALL.relative_to(RES)), "answered_both": ANSWERED_BOTH,
           "s1_thermal_exclude": sorted(FS.S1_THERMAL_EXCLUDE), "confirmatory": confirmatory(), "stage1": stage1()}
    (a.out / "evidence.json").write_text(json.dumps(res, indent=1) + "\n")
    (a.out / "evidence.md").write_text(markdown(res))
    print(a.out / "evidence.md")


if __name__ == "__main__":
    main()
