#!/usr/bin/env python3
"""Stage 1 results report (final-20261209) as a PDF: tables, figures and findings from a final_score.py output.

  .venv_final_stats/bin/python scripts/final_s1_report.py html --scores DIR      # DIR/stage1_results.html + figures
  python scripts/final_s1_report.py pdf --scores DIR                       # print it with Playwright Chromium

Reads DIR/scores.json (the frozen scorer's output) and, when present, DIR/review_additions.json
(scripts/final_s1_review.py: the added analyses); every number comes from these two.
Configurations: the frozen 16, plus the closed models when scores.json has them (their comparisons Holm-corrected among
themselves; the frozen 16 keep their frozen Holm p-values).
"""
import argparse
from collections import defaultdict
import html
import io
import json
from pathlib import Path

FROZEN = ["qwen36_35b_a3b_fp8_think", "qwen36_35b_a3b_fp8", "qwen36_27b_fp8_think", "qwen36_27b_fp8",
         "minicpmv47_35b_a3b_fp8_think", "minicpmv47_35b_a3b_fp8", "glm46v_flash_think", "glm46v_flash",
         "ovis25_9b_think", "ovis25_9b", "internvl35_14b_think", "internvl35_14b",
         "kimivl_a3b_thinking2506_freetext", "kimivl_a3b_instruct_freetext", "molmo2_8b", "llavaov15_8b"]
CLOSED = ["gpt-6.2-astra", "gpt-6.2-sol", "claude-fable-5-2", "claude-sonnet-5-5", "gemini-4-neon", "gemini-4-hydrogen",
          "gpt-6.3-astra"]
EFFORT = {"gpt-6.2-astra": "high", "gpt-6.2-sol": "high", "claude-fable-5-2": "xhigh", "claude-sonnet-5-5": "xhigh",
          "gemini-4-neon": "low", "gemini-4-hydrogen": "low",
          "gpt-6.3-astra": "high"}
ORDER = list(FROZEN)            # build() puts the closed models first when scores.json has them
BASE = {"gpt-6.2-astra": "GPT-6.2-Astra", "gpt-6.2-sol": "GPT-6.2-Sol", "claude-fable-5-2": "Claude Fable 5.2",
        "claude-sonnet-5-5": "Claude Sonnet 5.5", "gemini-4-neon": "Gemini 4 Neon", "gemini-4-hydrogen": "Gemini 4 Hydrogen",
        "gpt-6.3-astra": "GPT-6.3-Astra",
        "qwen36_35b_a3b_fp8": "Qwen3.6-35B-A3B", "qwen36_27b_fp8": "Qwen3.6-27B",
        "minicpmv47_35b_a3b_fp8": "MiniCPM-V-4.7-35B-A3B", "glm46v_flash": "GLM-4.6V-Flash", "ovis25_9b": "Ovis2.5-9B",
        "internvl35_14b": "InternVL3.5-14B", "kimivl_a3b_thinking2506_freetext": "Kimi-VL-A3B-Thinking-2506",
        "kimivl_a3b_instruct_freetext": "Kimi-VL-A3B-Instruct", "molmo2_8b": "Molmo2-8B",
        "llavaov15_8b": "LLaVA-OV-1.5-8B"}
REF = "minicpmv47_35b_a3b_fp8_think"
OFF, ON, INK, MUTED, GRID = "#2a78d6", "#eb6834", "#1f1f1e", "#6b6b66", "#e4e3df"
PAIRS = [("Qwen3.6-35B-A3B", "qwen36_35b_a3b_fp8", "qwen36_35b_a3b_fp8_think"),
         ("Qwen3.6-27B", "qwen36_27b_fp8", "qwen36_27b_fp8_think"),
         ("MiniCPM-V-4.7", "minicpmv47_35b_a3b_fp8", "minicpmv47_35b_a3b_fp8_think"),
         ("GLM-4.6V-Flash", "glm46v_flash", "glm46v_flash_think"), ("Ovis2.5-9B", "ovis25_9b", "ovis25_9b_think"),
         ("InternVL3.5-14B", "internvl35_14b", "internvl35_14b_think"),
         ("Kimi-VL-A3B*", "kimivl_a3b_instruct_freetext", "kimivl_a3b_thinking2506_freetext")]


def thinks(c):
    return c.endswith("_think") or "thinking" in c or c in CLOSED


def name(c):
    if c in CLOSED:
        return BASE[c] + " · reasoning"
    b = c[:-6] if c.endswith("_think") else c
    return BASE[b] + (" · think" if c.endswith("_think") else "")


def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}"


def ci(b):
    return f"<span style='white-space:nowrap'>{pct(b['value'])} <span class=ci>[{pct(b['ci'][0])}, {pct(b['ci'][1])}]</span></span>" if b else "–"


def esc(s):
    return html.escape(str(s))


# ---------------------------------------------------------------- figures
def figures(S):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                         "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none"})
    E, R = S["experiments"], S["robustness"]
    out = {}

    def svg(fig):
        buf = io.StringIO()
        fig.savefig(buf, format="svg", bbox_inches="tight")
        plt.close(fig)
        s = buf.getvalue()
        return s[s.index("<svg"):]

    def grid(ax):
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)

    # F1 headline dot + interval, four panels
    panels = [("S1-A", "material", "overall", "Material (S1-A)", E["S1-A"]["baselines"]["material"]["majority"]["acc"], "majority"),
              ("S1-A", "reflectance", "balanced", "Reflectance bal. (S1-A)", 0.5, "majority"),
              ("S1-P", "thermal_clear_cut", "balanced", "Thermal bal., clear-cut (S1-P)", 1 / 3, "majority"),
              ("S1-P", "porosity_clear_cut", "balanced", "Porosity bal., clear-cut (S1-P)", 0.5, "majority")]
    fig, axes = plt.subplots(1, 4, figsize=(10.2, 4.6), sharey=True)
    for ax, (exp, field, kind, title, base, blab) in zip(axes, panels):
        cf = E[exp]["configs"]
        for i, c in enumerate(ORDER):
            b = cf[c][field][kind]
            col = ON if thinks(c) else OFF
            ax.plot([100 * b["ci"][0], 100 * b["ci"][1]], [i, i], color=col, lw=2, solid_capstyle="round", alpha=0.45)
            ax.plot(100 * b["value"], i, "o", ms=5.5, color=col, mec="white", mew=1)
        ax.axvline(100 * base, color=MUTED, ls=(0, (3, 3)), lw=1)
        ax.text(100 * base, len(ORDER) - 0.3, f" {blab}", color=MUTED, fontsize=7, va="bottom")
        ax.set_title(title, fontsize=8.5, loc="left", color=INK)
        ax.set_xlim(0, 100)
        grid(ax)
    axes[0].set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    axes[0].invert_yaxis()
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], marker="o", color=OFF, ls=""), Line2D([], [], marker="o", color=ON, ls="")],
               ["thinking off", "thinking / reasoning on"], loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.55, -0.04))
    fig.supxlabel("% (dot = value, bar = 95% building-level interval)", fontsize=7.5, color=MUTED, y=0.02)
    out["headline"] = svg(fig)

    # F2 thinking effect, dumbbells per family
    fig, axes = plt.subplots(1, 4, figsize=(10.2, 2.9), sharey=True)
    for ax, (exp, field, kind, title, _, _) in zip(axes, panels):
        cf = E[exp]["configs"]
        for i, (lab, a, b) in enumerate(PAIRS):
            va, vb = 100 * cf[a][field][kind]["value"], 100 * cf[b][field][kind]["value"]
            ax.annotate("", xy=(vb, i), xytext=(va, i), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1, shrinkA=4, shrinkB=4))
            ax.plot(va, i, "o", color=OFF, ms=5, mec="white")
            ax.plot(vb, i, "o", color=ON, ms=5, mec="white")
        ax.set_title(title, fontsize=8, loc="left")
        ax.set_xlim(0, 100)
        grid(ax)
    axes[0].set_yticks(range(len(PAIRS)), [p[0] for p in PAIRS])
    axes[0].invert_yaxis()
    fig.legend([Line2D([], [], marker="o", color=OFF, ls=""), Line2D([], [], marker="o", color=ON, ls="")],
               ["thinking off", "thinking on"], loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.55, -0.1))
    out["thinking"] = svg(fig)

    # F3 per-class material recall heatmap
    classes = list(E["S1-A"]["configs"][ORDER[0]]["material_per_class"])
    conf = E["S1-A"]["configs"][ORDER[0]]["confusion_material"]
    counts = {k: sum(conf.get(k, {}).values()) for k in classes}
    import numpy as np
    M = np.array([[E["S1-A"]["configs"][c]["material_per_class"].get(k, np.nan) for k in classes] for c in ORDER])
    fig, ax = plt.subplots(figsize=(10.2, 5.0))
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("blue", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    ax.imshow(M * 100, cmap=cmap, vmin=0, vmax=100, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M[i, j] * 100
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if v >= 60 else INK)
    ax.set_xticks(range(len(classes)), [f"{k}\n(n={counts[k]})" for k in classes], rotation=40, ha="right", fontsize=7)
    ax.set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    out["perclass"] = svg(fig)

    # F4 perception vs knowledge: property accuracy given the material was right / wrong
    pk = E["S1 perception vs knowledge"]
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0), sharey=True)
    for ax, prop, title in zip(axes, ["thermal_mass", "porosity"], ["Thermal mass (clear-cut points)", "Porosity (clear-cut points)"]):
        for i, c in enumerate(ORDER):
            r, w = 100 * pk[c][prop]["property_acc_given_material_right"], 100 * pk[c][prop]["property_acc_given_material_wrong"]
            ax.plot([w, r], [i, i], color=GRID, lw=2.2, zorder=1)
            ax.plot(r, i, "o", color="#1baf7a", ms=5.5, mec="white", zorder=2)
            ax.plot(w, i, "s", color="#4a3aa7", ms=4.8, mec="white", zorder=2)
        ax.set_title(title, fontsize=8.5, loc="left")
        ax.set_xlim(0, 100)
        grid(ax)
    axes[0].set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    axes[0].invert_yaxis()
    fig.legend([Line2D([], [], marker="o", color="#1baf7a", ls=""), Line2D([], [], marker="s", color="#4a3aa7", ls="")],
               ["property right | material named right", "property right | material named wrong"],
               loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.55, -0.06))
    out["pk"] = svg(fig)

    # F5 the two exploratory arms
    def arm_panel(ax, rows, title):
        for i, c in enumerate(ORDER):
            m, a = 100 * rows[c]["main_acc"], 100 * rows[c]["variant_acc"]
            ax.annotate("", xy=(a, i), xytext=(m, i), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1, shrinkA=4, shrinkB=4))
            ax.plot(m, i, "o", color=MUTED, ms=4.5, mec="white")
            ax.plot(a, i, "o", color="#e34948" if a < m else "#1baf7a", ms=5.5, mec="white")
        ax.set_title(title, fontsize=8.5, loc="left")
        ax.set_xlim(0, 100)
        grid(ax)

    on = R["S1-A"]["object_named"]
    mg = R["S1-P"]["material_given"]
    fig, axes = plt.subplots(1, 3, figsize=(10.2, 4.3), sharey=True)
    arm_panel(axes[0], {c: on["material"][c]["object:named"] for c in ORDER}, "Material, with their object name (194 pts)")
    keys = list(mg)
    th_key = next(k for k in keys if "thermal" in k and "clear" in k)
    po_key = next(k for k in keys if "porosity" in k and "clear" in k)
    arm_panel(axes[1], {c: mg[th_key][c]["material:given"] for c in ORDER}, "Thermal mass, from the name alone (279)")
    arm_panel(axes[2], {c: mg[po_key][c]["material:given"] for c in ORDER}, "Porosity, from the name alone (567)")
    axes[0].set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    axes[0].invert_yaxis()
    fig.legend([Line2D([], [], marker="o", color=MUTED, ls=""), Line2D([], [], marker="o", color="#1baf7a", ls=""),
                Line2D([], [], marker="o", color="#e34948", ls="")],
               ["main run (photo, no name)", "arm higher", "arm lower"], loc="lower center", ncol=3, frameon=False,
               bbox_to_anchor=(0.55, -0.06))
    fig.supxlabel("plain accuracy on the same points, %", fontsize=7.5, color=MUTED, y=0.03)
    out["arms"] = svg(fig)

    # F6 robustness: wording spread, rerun change rate, option rotation
    fig, axes = plt.subplots(1, 3, figsize=(10.2, 4.2), sharey=True)
    w = R["S1-A"]["wording"]["per_config"]
    for i, c in enumerate(ORDER):
        col = ON if thinks(c) else OFF
        axes[0].plot([100 * w[c]["min"], 100 * w[c]["max"]], [i, i], color=col, lw=3, solid_capstyle="round", alpha=0.6)
        axes[0].plot(100 * w[c]["by_wording"]["main"], i, "|", color=INK, ms=8, mew=1.5)
        axes[1].barh(i, 100 * R["S1-A"]["stability"][c]["change_rate_vs_main"], color=col, height=0.6)
        ce = R["S1-P"]["circular_eval"][c]
        m, cv = 100 * ce["main_acc"], 100 * ce["circular_acc"]["value"]
        axes[2].annotate("", xy=(cv, i), xytext=(m, i), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1, shrinkA=4, shrinkB=4))
        axes[2].plot(m, i, "o", color=MUTED, ms=4.5, mec="white")
        axes[2].plot(cv, i, "o", color=col, ms=5.5, mec="white")
    axes[0].set_title("Material accuracy over 6 wordings\n(bar = min–max, tick = main wording)", fontsize=8, loc="left")
    axes[0].set_xlim(40, 100)
    axes[1].set_title("Answers that change on a sampled rerun\n(S1-A, % of answers, 3 reruns)", fontsize=8, loc="left")
    axes[2].set_title("S1-P accuracy: main vs right under\nevery option order (rotation)", fontsize=8, loc="left")
    axes[2].set_xlim(0, 100)
    for ax in axes:
        grid(ax)
    axes[0].set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    axes[0].invert_yaxis()
    out["robust"] = svg(fig)

    # F7 plaster-or-drywall parity split
    pu = {c: S["parity"]["experiments"]["S1-P"]["configs"][c]["painted_union"] for c in ORDER}
    fig, ax = plt.subplots(figsize=(10.2, 3.9))
    for i, c in enumerate(ORDER):
        a, b = 100 * pu[c]["thermal_all_without"]["overall"]["value"], 100 * pu[c]["thermal_union_only"]["overall"]["value"]
        ax.plot([a, b], [i, i], color=GRID, lw=2.2, zorder=1)
        ax.plot(a, i, "o", color="#2a78d6", ms=5.5, mec="white", zorder=2)
        ax.plot(b, i, "s", color="#eda100", ms=5, mec="white", zorder=2)
    ax.set_yticks(range(len(ORDER)), [name(c) for c in ORDER])
    ax.invert_yaxis()
    ax.set_xlim(0, 102)
    grid(ax)
    ax.set_title("Thermal mass, all S1-P points: plaster-or-drywall points (either band accepted) vs the rest",
                 fontsize=8.5, loc="left")
    fig.legend([Line2D([], [], marker="o", color="#2a78d6", ls=""), Line2D([], [], marker="s", color="#eda100", ls="")],
               ["without plaster-or-drywall (699 pts)", "plaster-or-drywall only (680 pts)"], loc="lower center", ncol=2,
               frameon=False, bbox_to_anchor=(0.55, -0.08))
    out["parity"] = svg(fig)
    return out


# ---------------------------------------------------------------- tables
def table(head, rows, cls=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f"<table class='{cls}'><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def main_tables(S):
    E = S["experiments"]
    out = {}
    for exp in ["S1-A", "S1-A2"]:
        cf = E[exp]["configs"]
        rows = []
        for c in ORDER:
            r = cf[c]
            rows.append([name(c), ci(r["material"]["overall"]), pct(r["material"]["balanced"]["value"]),
                         pct(r["material"]["coverage"]), pct(r["material_original_key"]["overall"]["value"]),
                         pct(r["material_eyes_off_True"]["overall"]["value"]), ci(r["reflectance"]["balanced"]),
                         pct(r["reflective_recall"]["value"])])
        out[exp] = table(["configuration", "material", "material bal.", "coverage", "original key", "eyes-off",
                          "reflectance bal.", "reflective recall"], rows)
    for exp in ["S1-P", "S1-P2"]:
        cf = E[exp]["configs"]
        rows = []
        for c in ORDER:
            r = cf[c]
            hc = r["heat_capacity_estimate"]["inside_range"]
            rows.append([name(c), ci(r["thermal_clear_cut"]["balanced"]), pct(r["thermal_clear_cut"]["overall"]["value"]),
                         pct(r["thermal_all"]["overall"]["value"]), ci(r["porosity_clear_cut"]["balanced"]),
                         pct(r["thermal_clear_cut"]["coverage"]), pct(hc["value"] if hc else None)])
        out[exp] = table(["configuration", "thermal bal. (clear-cut)", "thermal acc. (clear-cut)", "thermal acc. (all)",
                          "porosity bal. (clear-cut)", "coverage", "heat capacity in range"], rows)
    return out


def counts_line(S, exp, fields):
    E = S["experiments"][exp]["configs"][REF]
    return " · ".join(f"{lab}: {E[f][k]['n'] if k else E[f]['cells']:,} points / {E[f][k]['clusters'] if k else E[f]['clusters']} buildings"
                      for lab, f, k in fields)


HOLM = {}                       # filled by build() from review_additions.json (holm_display)


def comparisons(S):
    metrics = [("S1-A", "material accuracy (15 options)", "material"), ("S1-A", "reflectance balanced accuracy", "reflectance bal."),
               ("S1-P", "thermal band balanced accuracy (clear-cut)", "thermal bal."),
               ("S1-P", "porosity balanced accuracy (clear-cut)", "porosity bal.")]
    by = {(c["experiment"], c["metric"], c["a"]): c for c in S["comparisons"]}
    rows = []
    for c in ORDER:
        if c == REF:
            continue
        row = [name(c)]
        for e, m, _ in metrics:
            x = by.get((e, m, c))
            if not x:
                row.append("–")
                continue
            s = f"{100 * x['diff']:+.1f} <span class=ci>[{100 * x['ci'][0]:+.1f}, {100 * x['ci'][1]:+.1f}]</span>"
            hd = HOLM.get(f"{e}|{m}|{c}")
            hp = hd["p_holm_display"] if hd and hd.get("p_holm_display") is not None else x["p_holm"]
            s += f"<br><span class=ci>Holm p {hp:.3f}</span>" if hp >= 0.001 else "<br><span class=ci>Holm p &lt;0.001</span>"
            cls = "sigpos" if hp < 0.05 and x["diff"] > 0 else "signeg" if hp < 0.05 else ""
            row.append(f"<span class='{cls}'>{s}</span>")
        rows.append(row)
    return table(["configuration − reference"] + [lab for *_, lab in metrics], rows, "cmp")


def ranks(S):
    rows = []
    R = S["ranks"]
    keys = list(R)
    for c in ORDER:
        row = [name(c)]
        for k in keys:
            rc = R[k]["ranks"][c]["rank_ci"]
            row.append(f"{rc[0]}–{rc[1]}")
        rows.append(row)
    labs = ["material", "reflectance bal.", "thermal bal.", "porosity bal."]
    return table(["configuration"] + labs, rows)


def arms_table(S):
    R = S["robustness"]
    on, mg = R["S1-A"]["object_named"], R["S1-P"]["material_given"]
    th_key = next(k for k in mg if "thermal" in k and "clear" in k)
    po_key = next(k for k in mg if "porosity" in k and "clear" in k)

    def cell(x):
        d = x["paired_diff"]
        return (f"{pct(x['main_acc'])} → {pct(x['variant_acc'])} <span class=ci>({100 * d['diff']:+.1f} "
                f"[{100 * d['ci'][0]:+.1f}, {100 * d['ci'][1]:+.1f}])</span>")
    rows = [[name(c), cell(on["material"][c]["object:named"]), cell(on["reflectance"][c]["object:named"]),
             cell(mg[th_key][c]["material:given"]), cell(mg[po_key][c]["material:given"])] for c in ORDER]
    return table(["configuration", "material + object name", "reflectance + object name",
                  "thermal (clear-cut) from name only", "porosity (clear-cut) from name only"], rows)


def robust_table(S):
    R = S["robustness"]
    rows = []
    for c in ORDER:
        w = R["S1-A"]["wording"]["per_config"][c]
        st = R["S1-A"]["stability"][c]
        fa = R["S1-A"]["format_ablation"][c]
        fr = next(v for k, v in fa.items() if k.endswith(":free"))
        ch = next(v for k, v in fa.items() if k.endswith(":choice"))
        am = R["S1-A"]["alt_marker"]["per_config"][c]["marker:alt"]
        ce = R["S1-P"]["circular_eval"][c]
        f = lambda x: f"{100 * x['paired_diff']['diff']:+.1f}"
        rows.append([name(c), f"{100 * w['sd']:.1f}", f"{100 * (w['max'] - w['min']):.1f}",
                     f"{100 * st['change_rate_vs_main']:.1f}", f(fr), f(ch), f(am),
                     f"{pct(ce['main_acc'])} → {pct(ce['circular_acc']['value'])}"])
    return table(["configuration", "wording SD", "wording range", "rerun change %", "free-text format",
                  "choice format", "alternative marker", "S1-P main → all rotations right"], rows)


def cutoff_table(S):
    rows = []
    for k, v in S["cutoff_rates"].items():
        c, e = [x.strip() for x in k.split("|")]
        if v["cutoff"] and v["cutoff"] >= 0.001 and c in ORDER:
            rows.append([name(c), e, f"{v['rows']:,}", f"{100 * v['cutoff']:.1f}"])
    return table(["configuration", "experiment", "answers", "cut off at the token limit, %"], rows)


def parity_table(S):
    P = S["parity"]["experiments"]
    out = []
    for e in ["S1-A", "S1-A2"]:
        rows = []
        for c in ORDER:
            r = P[e]["configs"][c]["reflectance"]
            rows.append([name(c), ci(r["all"]["balanced"]), ci(r["non_glass"]["balanced"]),
                         pct(r["reflective_recall_all"]["value"]), pct(r["reflective_recall_non_glass"]["value"])])
        sub = P[e]["subsets"]["reflectance"]
        out.append((f"{e}: reflectance without glass-keyed points ({sub['non_glass']['cells']:,} of {sub['all']['cells']:,} points)",
                    table(["configuration", "refl. bal.", "refl. bal., non-glass", "reflective recall",
                           "reflective recall, non-glass"], rows)))
    for e in ["S1-P", "S1-P2"]:
        rows = []
        for c in ORDER:
            r = P[e]["configs"][c]["painted_union"]
            ir = lambda k: pct((r[k].get("inside_range") or {}).get("value"))
            rows.append([name(c), pct(r["thermal_all"]["overall"]["value"]), pct(r["thermal_all_without"]["overall"]["value"]),
                         pct(r["thermal_union_only"]["overall"]["value"]), ir("heat_capacity_estimate"),
                         ir("heat_capacity_estimate_without"), ir("heat_capacity_estimate_union_only")])
        sub = P[e]["subsets"]["painted_union"]
        out.append((f"{e}: without the plaster-or-drywall points ({sub['thermal_all_without']['cells']:,} without, "
                    f"{sub['thermal_union_only']['cells']:,} union only)",
                    table(["configuration", "thermal all", "thermal, without union", "thermal, union only", "in range",
                           "in range, without", "in range, union only"], rows)))
    return out


# ---------------------------------------------------------------- additional analyses
def rng(vals, d=0, scale=100):
    v = [x for x in vals if x is not None]
    if not v:
        return "–"
    lo, hi = min(v) * scale, max(v) * scale
    return f"{lo:.{d}f}" if f"{lo:.{d}f}" == f"{hi:.{d}f}" else f"{lo:.{d}f}–{hi:.{d}f}"


def review_section(S, X):
    """Section 7: the additional analyses (review_additions.json)."""
    if not X:
        return ""
    E, R = S["experiments"], S["robustness"]
    cfgs = [c for c in ORDER if c in X["configs"]]
    H = []
    comp = X["clear_cut_composition"]
    th, po = comp["S1-P"]["thermal_mass"], comp["S1-P"]["porosity"]
    th2, po2 = comp.get("S1-P2", {}).get("thermal_mass", {}), comp.get("S1-P2", {}).get("porosity", {})
    pc = X["physics_classes"]

    # 7.1 classes
    rows = []
    for c in cfgs:
        r = pc.get(c)
        if not r:
            continue
        t, q = r["thermal_mass"], r["porosity"]
        rows.append([name(c), pct(t["recall"].get("low"), 0), pct(t["recall"].get("medium"), 0), pct(t["recall"].get("high"), 0),
                     pct(t["answer_share"].get("medium", 0), 0), pct(q["recall"].get("non-porous"), 0), pct(q["recall"].get("porous"), 0),
                     pct(q["answer_share"].get("semi-porous", 0), 0), pct(q["answer_share"].get("cannot_tell", 0), 0)])
    semi = {c: pc[c]["porosity"]["answer_share"].get("semi-porous", 0) for c in cfgs if c in pc}
    ct = {c: pc[c]["porosity"]["answer_share"].get("cannot_tell", 0) for c in cfgs if c in pc}
    top_ct = max(ct, key=ct.get)
    H.append(f"""<h3>7.1 What the clear-cut physics sets contain (review item 2)</h3>
<p>Clear-cut S1-P points: thermal mass {th.get('high', 0)} high, {th.get('low', 0)} low and {th.get('medium', 0)} medium; porosity
{po.get('non-porous', 0)} non-porous and {po.get('porous', 0)} porous, with <b>no semi-porous point</b>: the catalogue-range review
marked every semi-porous entry borderline (two classes credible, e.g. concrete semi-porous or porous), so those points are scored only
in "porosity, all". S1-P2: thermal {th2.get('high', 0)} high, {th2.get('low', 0)} low, {th2.get('medium', 0)} medium; porosity
{po2.get('non-porous', 0)} non-porous, {po2.get('porous', 0)} porous. So on porosity a majority guess scores 50 balanced, a uniform guess over the three
options 33.3, and every semi-porous answer is wrong: models that use the middle option are penalised for it. The
configurations answer semi-porous on {rng(semi.values())}% of these points; {esc(name(top_ct))} answers cannot_tell on
{pct(ct[top_ct], 0)}% (it abstains rather than choosing the third option), which is why its porosity score is near zero.</p>
{table(["configuration", "thermal recall low", "medium", "high", "answers medium %", "porosity recall non-porous",
        "porous", "answers semi-porous %", "answers cannot_tell %"], rows)}
<p class=note>Recall per key class on the clear-cut points (sample 0 for the answer shares). Thermal medium has only
{th.get('medium', 0)} test points, so its recall is noisy.</p>""")

    # 7.2 material balanced without tiny classes
    m7 = X["material_balanced_robust"]
    rows = [[name(c), ci(m7["per_config"][c]["balanced_all"]), ci(m7["per_config"][c]["balanced_ge20"]),
             ci(m7["per_config"][c]["balanced_rare_pooled"])] for c in cfgs if c in m7["per_config"]]
    rp = ", ".join(f"{k} {v}" for k, v in m7["rare_points"].items())
    best20 = max((c for c in cfgs if c in m7["per_config"]), key=lambda c: m7["per_config"][c]["balanced_ge20"]["value"])
    H.append(f"""<h3>7.2 Balanced material accuracy without the tiny classes (item 7, exploratory)</h3>
<p>With 13 classes each class carries 7.7 points of balanced accuracy, and three classes have fewer than 20 test points
({rp}). Over the {len(m7['classes_ge20'])} classes with at least 20 points, or with the three rare classes pooled into one, the
scores rise and the intervals narrow; the best is {esc(name(best20))} at {pct(m7['per_config'][best20]['balanced_ge20']['value'])}.</p>
{table(["configuration", f"balanced, all 13 classes", f"balanced, {len(m7['classes_ge20'])} classes with ≥ 20 points",
        "balanced, rare classes pooled (11)"], rows)}""")

    # 7.3 name only, balanced
    m8 = X["name_only_balanced"]
    rows, gains_t, gains_p = [], [], []
    for c in cfgs:
        r = m8.get(c)
        if not r:
            continue
        t, q = r["thermal_mass"], r["porosity"]
        gains_t.append(t["name_only"]["balanced"]["value"])
        gains_p.append(q["name_only"]["balanced"]["value"])
        cell = lambda b: (f"{pct(b['main']['balanced']['value'])} → <b>{pct(b['name_only']['balanced']['value'])}</b> "
                          f"<span class=ci>(acc. {pct(b['main']['acc'])} → {pct(b['name_only']['acc'])})</span>")
        rows.append([name(c), cell(t), cell(q)])
    any8 = next(iter(m8.values()))
    H.append(f"""<h3>7.3 Material name only, on balanced accuracy (item 8, exploratory)</h3>
<p>Plain accuracy rides on the base rate (majority guess {pct(any8['thermal_mass']['majority_acc'])}% thermal,
{pct(any8['porosity']['majority_acc'])}% porosity); balanced accuracy does not (majority 33.3 and 50). Balanced, the name-only arm
reaches {rng(gains_t)} on thermal mass and {rng(gains_p)} on porosity. The gain over the photo is not a base-rate effect:
LLaVA-OV's name-only thermal score is {pct(m8['llavaov15_8b']['thermal_mass']['name_only']['balanced']['value']) if 'llavaov15_8b' in m8 else '–'}
balanced (its plain accuracy {pct(m8['llavaov15_8b']['thermal_mass']['name_only']['acc']) if 'llavaov15_8b' in m8 else '–'}).</p>
{table(["configuration", "thermal (clear-cut): photo → name only, balanced", "porosity (clear-cut): photo → name only, balanced"], rows)}
<p class=note>Same points in both arms (mean of the name-only arm's 3 samples); plain accuracy in grey.</p>""")

    # 7.4 porosity by finish
    m9 = X["porosity_by_finish"]
    cc_, cu_ = m9["composition"]["coated"], m9["composition"]["untreated"]
    rows, ca, ua, more, less, same = [], [], [], defaultdict(int), defaultdict(int), defaultdict(int)
    for c in cfgs:
        r = m9["per_config"].get(c)
        if not r:
            continue
        a_, u_ = r["coated"]["porous_called_non_porous"], r["untreated"]["porous_called_non_porous"]
        ca.append(a_)
        ua.append(u_)
        grp = "on" if thinks(c) else "off"
        (more if a_ > u_ + 0.05 else less if a_ < u_ - 0.05 else same)[grp] += 1
        rows.append([name(c), pct(r["coated"]["acc"]), pct(r["untreated"]["acc"]),
                     pct(r["coated"]["porous_called_non_porous"]), pct(r["untreated"]["porous_called_non_porous"])])
    H.append(f"""<h3>7.4 Porosity on painted or coated surfaces (item 9, exploratory)</h3>
<p>S1-P asks for the material's porosity, ignoring coatings. If the models judged the visible paint instead, porous materials
under a coating would be called non-porous. Coated points (their Stage 2 finish painted, coated/sealed or glazed, or a paint
label): {cc_.get('porous', 0)} porous and {cc_.get('non-porous', 0)} non-porous; untreated: {cu_.get('porous', 0)} and
{cu_.get('non-porous', 0)}. Porous points called non-porous, coated vs untreated (more than 5 points apart): more often when
coated for {more['off']} of {more['off'] + less['off'] + same['off']} thinking-off configurations
({less['off']} less often, {same['off']} about the same); for the thinking and reasoning configurations, more often for {more['on']},
less often for {less['on']}, about the same for {same['on']}. So the coating explains part of the porosity errors for some thinking-off
models, as the review suspected, but not for the thinking ones, which rarely call a coated porous material sealed. The coated
porous set is small ({cc_.get('porous', 0)} points).</p>
{table(["configuration", "accuracy, coated", "accuracy, untreated", "porous called non-porous, coated %",
        "porous called non-porous, untreated %"], rows)}
<p class=note>{esc(m9['definition'])}. Clear-cut porosity points only (plaster-or-drywall points are not scored for porosity).</p>""")

    # 7.5 internal consistency
    m10 = X["internal_consistency"]
    rows, ct_, cp_, wins, total = [], [], [], 0, 0
    for c in cfgs:
        r = m10.get(c)
        if not r:
            continue
        t, q = r["thermal_mass"], r["porosity"]
        ct_.append(t["consistent"])
        cp_.append(q["consistent"])
        for b in (t, q):
            total += 1
            wins += b["lookup_own_balanced"]["value"] > b["model_balanced"]["value"]
        rows.append([name(c), pct(t["consistent"]), pct(q["consistent"]), ci(t["lookup_own_balanced"]), ci(t["model_balanced"]),
                     ci(q["lookup_own_balanced"]), ci(q["model_balanced"])])
    H.append(f"""<h3>7.5 Internal consistency: does the property follow the model's own material? (item 10; own-answer lookup planned)</h3>
<p>For each point, the catalogue lookup turns the material the same configuration named in S1-A into a band (the band most
often accepted for that material); the S1-P answer is consistent when it gives that band. Consistency is {rng(ct_)}% for thermal
mass and {rng(cp_)}% for porosity, so for most models the property answer often does not follow their own material answer. In
{wins} of {total} cases (configuration × property) the lookup from the configuration's own material scores higher than its direct
answer: naming the material and looking the property up would beat answering it.</p>
{table(["configuration", "thermal consistent %", "porosity consistent %", "thermal: own-material lookup, bal.",
        "thermal: model, bal.", "porosity: own-material lookup, bal.", "porosity: model, bal."], rows)}
<p class=note>Clear-cut points where both the model's S1-P answer and the lookup are a band. Same points and metric as the
headline.</p>""")

    # 7.6 option rotation: noise vs order
    m11 = X["rotation_noise"]
    rows = []
    for c in cfgs:
        r = m11.get(c)
        if not r:
            continue
        e = r.get("expected_noise_only")
        rows.append([name(c), pct(r["main_acc"]), pct(r["observed"]), pct(e),
                     "–" if e is None else f"{100 * (r['main_acc'] - e):.1f}", "–" if e is None else f"{100 * (e - r['observed']):+.1f}",
                     esc(r.get("repeat_source") or "greedy repeat not run")])
    H.append(f"""<h3>7.6 Option rotation: sampling noise vs order sensitivity (item 11, exploratory)</h3>
<p>Being right under every option order also requires being right three times. From the repeat draws of each configuration
(main + 3 sampled reruns; main + 1 greedy repeat for thinking-off configurations), each point's success rate p gives the
score expected from noise alone, p raised to the number of draws the rotation test needs. The drop down to that level is noise;
the rest of the drop is order sensitivity.</p>
{table(["configuration", "S1-P main", "all rotations right (observed)", "expected from noise alone", "drop from noise",
        "drop beyond noise (order)", "repeat draws"], rows)}
<p class=note>S1-P thermal mass and porosity on the robustness subset (the rotation arms' points); sample 0 of each draw. A
negative "beyond noise" value means the observed score is at or above what noise alone predicts: no sign of order sensitivity.</p>""")

    # 7.7 reruns
    m1 = X["reruns"]
    st = R["S1-A"]["stability"]
    rows = []
    for c in cfgs:
        r = m1.get(c, {})
        samp = r.get("stability_sampling") or "–"
        samp = samp.split("; source")[0].replace("model card (non-thinking) ", "card ").replace("model card ", "card ")
        g_a, g_p = r.get("S1-A"), r.get("S1-P")
        rows.append([name(c), esc(samp), pct(st.get(c, {}).get("change_rate_vs_main")),
                     pct(g_a["changed"]) if g_a else ("sampled" if thinks(c) else "–"), pct(g_p["changed"]) if g_p else ("sampled" if thinks(c) else "–")])
    gch = [m1[c]["S1-A"]["changed"] for c in cfgs if m1.get(c, {}).get("S1-A")]
    gcp = [m1[c]["S1-P"]["changed"] for c in cfgs if m1.get(c, {}).get("S1-P")]
    mol_lla = "; ".join(f"{esc(name(c))} {pct(m1[c]['S1-A']['changed'])}% of S1-A and {pct(m1[c]['S1-P']['changed'])}% of S1-P answers"
                        for c in ("molmo2_8b", "llavaov15_8b") if m1.get(c, {}).get("S1-A") and m1[c].get("S1-P"))
    H.append(f"""<h3>7.7 Reruns: what the rerun change rate measures (item 1)</h3>
<p>The main run of every thinking-off configuration is greedy (temperature 0). The stability reruns sample on purpose, with each
model card's recommended sampling; Molmo2 and LLaVA-OV have no recommendation and sample at temperature 1 without truncation,
which is why their rerun change (41.5% and 19.7%) is high. That number describes the sampling, not their main run. A greedy
repeat of the main run (S1-A and S1-P, robustness subset) changes {rng(gch, 1)}% of S1-A answers and {rng(gcp, 1)}% of S1-P answers across the
thinking-off configurations ({mol_lla}). Greedy decoding on a batching server is not bit-exact, so a few answers flip near
ties; the main runs reproduce to within these rates and stay comparable, far below the sampled reruns' change.</p>
{table(["configuration", "rerun sampling", "sampled rerun change, S1-A %", "greedy repeat change, S1-A %",
        "greedy repeat change, S1-P %"], rows)}""")

    # 7.8 baselines
    bl = X["baselines"]
    labels = {"majority": "majority guess", "siglip": "SigLIP zero-shot (224 px crop)", "openclip": "OpenCLIP ViT-L-14 zero-shot",
              "object_prior_lookup": "object-prior lookup", "lookup_gold_material": "catalogue lookup from the gold material"}
    eb = lambda e, f: (E[e]["baselines"].get(f) or {}).get("frequency") or {}
    rows = [["frequency guess (key proportions, 1,000 draws)", pct(eb("S1-A", "material").get("acc")),
             pct(eb("S1-A", "material").get("balanced")), "–", pct(eb("S1-A", "reflectance").get("balanced")),
             pct(eb("S1-P", "thermal_mass").get("balanced")), pct(eb("S1-P", "porosity").get("balanced"))]]
    for k, lab in labels.items():
        b = bl.get(k)
        if not b:
            continue
        m = b.get("material") or {}
        rows.append([lab, ci(m.get("acc")), ci(m.get("balanced")), ci(m.get("balanced_ge20")), ci(b.get("reflectance_balanced")),
                     ci((b.get("thermal_mass") or {}).get("balanced")), ci((b.get("porosity") or {}).get("balanced"))])
    lo = [X["internal_consistency"][c]["thermal_mass"]["lookup_own_balanced"]["value"] for c in cfgs if c in X["internal_consistency"]]
    lp = [X["internal_consistency"][c]["porosity"]["lookup_own_balanced"]["value"] for c in cfgs if c in X["internal_consistency"]]
    rows.append(["catalogue lookup from each configuration's own material", "–", "–", "–", "–", rng(lo, 1), rng(lp, 1)])
    H.append(f"""<h3>7.8 Baselines (planned)</h3>
{table(["baseline", "material", "material bal.", "material bal. (≥ 20 pts)", "reflectance bal.", "thermal bal. (clear-cut)",
        "porosity bal. (clear-cut)"], rows)}
<p class=note>Every baseline is scored like a model on the same test points. The gold-material lookup is near 100% by construction
(the bands come from the same catalogue entries): it is the ceiling of material knowledge, not a competitor. SigLIP and OpenCLIP see
a 224-pixel crop of the unmarked photo centred on the point.</p>""")

    # 7.9 ordered bands and heat capacity
    rows = []
    for c in cfgs:
        r = E["S1-P"]["configs"][c]
        tk, pk, h = r["thermal_clear_cut_kappa"], r["porosity_clear_cut_kappa"], r["heat_capacity_estimate"] or {}
        f2 = lambda x: "–" if x is None else f"{x + 0.0:.2f}".replace("-0.00", "0.00")
        rows.append([name(c), f2(tk.get("kappa")), pct(tk.get("off_by_one"), 0), pct(tk.get("two_off"), 0), f2(pk.get("kappa")),
                     pct(pk.get("off_by_one"), 0), f2(h.get("log10_error_median")), f2(h.get("log10_error_mean")),
                     pct((h.get("inside_range") or {}).get("value"), 0), f2(h.get("spearman_catalogue"))])
    H.append(f"""<h3>7.9 Ordered bands and the heat-capacity number (planned)</h3>
{table(["configuration", "thermal κ (quadratic)", "off by one band %", "off by two %", "porosity κ", "off by one %",
        "heat capacity: median log10 error", "mean log10 error", "inside the range %", "Spearman with the catalogue"], rows)}
<p class=note>κ: quadratic-weighted, clear-cut points, invalid or abstained answers maximally wrong. Off by one / two: share of
answers one or two bands from the key (porosity: semi-porous is one step from either end). Heat capacity: all 1,379 eligible points;
log10 error = distance to the published range (0 inside it).</p>""")
    return "<h2 class=pb>7. Additional analyses</h2>\n<p>Scoring only, from the same answers and keys. Items not in the frozen analysis plan are marked exploratory; nothing above this section changes.</p>\n" + "\n".join(H)


# ---------------------------------------------------------------- page
CSS = """
@page { size: A4; margin: 16mm 14mm 16mm 14mm; }
body { font-family: 'DejaVu Sans', Helvetica, Arial, sans-serif; color: #1f1f1e; font-size: 9.2pt; line-height: 1.42; background: #fff; }
h1 { font-size: 19pt; margin: 0 0 4pt; letter-spacing: -0.2pt; }
h2 { font-size: 12.5pt; margin: 18pt 0 6pt; padding-bottom: 3pt; border-bottom: 1.5px solid #1f1f1e; break-after: avoid; }
h3 { font-size: 10pt; margin: 12pt 0 4pt; break-after: avoid; }
.sub { color: #6b6b66; font-size: 9pt; margin-bottom: 10pt; }
table { border-collapse: collapse; width: 100%; font-size: 7.4pt; margin: 4pt 0 6pt; break-inside: auto; }
th { text-align: left; font-weight: 600; border-bottom: 1px solid #1f1f1e; padding: 3pt 4pt; vertical-align: bottom; }
td { border-bottom: 1px solid #e4e3df; padding: 2.4pt 4pt; vertical-align: top; }
tr { break-inside: avoid; }
td:first-child { white-space: nowrap; }
.ci { color: #6b6b66; font-size: 6.4pt; white-space: nowrap; }
.sigpos { color: #0b6b3a; font-weight: 600; } .signeg { color: #a82b2b; }
.cmp td { font-size: 7.2pt; }
figure { margin: 6pt 0 10pt; break-inside: avoid; }
figure svg { width: 100%; height: auto; }
figcaption { color: #6b6b66; font-size: 7.8pt; margin-top: 2pt; }
.note { color: #6b6b66; font-size: 7.6pt; }
.box { border-left: 3px solid #2a78d6; background: #f4f8fd; padding: 6pt 10pt; margin: 8pt 0; }
.box p { margin: 3pt 0; }
ul { margin: 3pt 0 6pt 14pt; padding: 0; } li { margin: 2pt 0; }
.pb { break-before: page; }
.kpis { display: flex; gap: 8pt; margin: 8pt 0 4pt; }
.kpi { flex: 1; border: 1px solid #e4e3df; padding: 6pt 8pt; }
.kpi .v { font-size: 16pt; font-weight: 600; } .kpi .l { font-size: 7.4pt; color: #6b6b66; }
"""


def build(scores_dir):
    global ORDER
    S = json.loads((scores_dir / "scores.json").read_text())
    xp = scores_dir / "review_additions.json"
    X = json.loads(xp.read_text()) if xp.exists() else None
    have = S["experiments"]["S1-A"]["configs"]
    ORDER = [c for c in CLOSED if c in have] + FROZEN
    closed = [c for c in CLOSED if c in have]
    HOLM.clear()
    HOLM.update({k: v for k, v in (X or {}).get("holm_display", {}).items() if v})
    F = figures(S)
    T = main_tables(S)
    E = S["experiments"]
    a = E["S1-A"]["configs"]
    p = E["S1-P"]["configs"]
    best = lambda cf, f, k: max(ORDER, key=lambda c: cf[c][f][k]["value"])
    bm, br = best(a, "material", "overall"), best(a, "reflectance", "balanced")
    bt, bp = best(p, "thermal_clear_cut", "balanced"), best(p, "porosity_clear_cut", "balanced")

    def kpi(v, l):
        return f"<div class=kpi><div class=v>{v}</div><div class=l>{l}</div></div>"
    kpis = ("<div class=kpis>"
            + kpi(pct(a[bm]["material"]["overall"]["value"]), f"material accuracy, best ({esc(name(bm))}); majority guess 38.9")
            + kpi(pct(a[br]["reflectance"]["balanced"]["value"]), f"reflectance balanced, best ({esc(name(br))}); majority guess 50")
            + kpi(pct(p[bt]["thermal_clear_cut"]["balanced"]["value"]), f"thermal mass balanced, best ({esc(name(bt))}); majority guess 33.3")
            + kpi(pct(p[bp]["porosity_clear_cut"]["balanced"]["value"]), f"porosity balanced, best ({esc(name(bp))}); majority guess 50 (two classes)")
            + "</div>")
    fig = lambda k, cap: f"<figure>{F[k]}<figcaption>{cap}</figcaption></figure>" if F.get(k) else ""
    ca = counts_line(S, "S1-A", [("material", "material", None), ("reflectance", "reflectance", None)])
    cp = counts_line(S, "S1-P", [("thermal clear-cut", "thermal_clear_cut", None), ("thermal all", "thermal_all", None),
                                 ("porosity clear-cut", "porosity_clear_cut", None)])
    ca2 = counts_line(S, "S1-A2", [("material", "material", None), ("reflectance", "reflectance", None)])
    cp2 = counts_line(S, "S1-P2", [("thermal clear-cut", "thermal_clear_cut", None), ("porosity clear-cut", "porosity_clear_cut", None)])
    parity = "".join(f"<h3>{esc(k)}</h3>{t}" for k, t in parity_table(S))
    n_material = E["S1-A"]["configs"][REF]["material"]["cells"]
    review = review_section(S, X)
    not_n = 8 if X else 7
    efforts = ", ".join(esc(BASE[c]) + " at reasoning effort " + EFFORT[c] for c in closed)
    closed_sub = (f" · plus {len(closed)} closed models ({efforts}; outside the frozen comparisons)") if closed else ""
    review_sub = "; additional analyses in section 7" if X else ""
    findings_scope = ": open models (the frozen comparisons)" if closed else ""
    holm_extra = (f"; the {len(closed)} closed models' {sum(1 for v in HOLM.values() if v['family'].startswith('added'))} comparisons are "
                  "Holm-corrected among themselves (added after the freeze; the frozen p-values are unchanged)") if closed else ""
    closed_line = (f"Closed models: {efforts}, provider batch API; outside the frozen comparisons." if closed else
                   "Closed models: GPT-6.2-Sol and GPT-6.2-Astra are in the companion report "
                   "<code>results/scores/reference/stage1_all</code>.")
    name_only_txt = consistency_txt = eyes_txt = eyes_a = eyes_a2 = rotation_txt = greedy_txt = ""
    if X:
        m8 = {c: X["name_only_balanced"][c] for c in FROZEN if c in X["name_only_balanced"]}
        up = {f: sum(v[f]["name_only"]["balanced"]["value"] > v[f]["main"]["balanced"]["value"] + 0.05 for v in m8.values())
              for f in ("thermal_mass", "porosity")}
        name_only_txt = (f": on balanced accuracy, {up['thermal_mass']} of {len(m8)} configurations gain more than 5 points on thermal mass "
                         f"and {up['porosity']} of {len(m8)} on porosity (section 7.3)")
        ic = {c: X["internal_consistency"][c] for c in FROZEN if c in X["internal_consistency"]}
        consistency_txt = (f" (thermal band consistent with their own material on {rng([v['thermal_mass']['consistent'] for v in ic.values()])}% "
                           "of points; section 7.5)")
        eo = X["eyes_off_counts"]
        m = eo["S1-A material"]
        eyes_txt = f": {m['eyes_off']:,} of {m['cells']:,} material points, {m['eyes_off_buildings']} buildings"
        r_ = eo["S1-A reflectance"]
        eyes_a = (f" (eyes-off: {m['eyes_off']:,} material and {r_['eyes_off']:,} reflectance points, {m['eyes_off_buildings']} and "
                  f"{r_['eyes_off_buildings']} buildings)")
        m2, r2 = eo.get("S1-A2 material"), eo.get("S1-A2 reflectance")
        if m2:
            eyes_a2 = (f" Eyes-off: only {m2['eyes_off']} material and {r2['eyes_off']} reflectance points ({m2['eyes_off_buildings']} and "
                       f"{r2['eyes_off_buildings']} buildings), too few to support a leakage check.")
        rn = {c: v for c, v in X["rotation_noise"].items() if c in FROZEN and thinks(c) and v.get("expected_noise_only") is not None}
        if rn:
            share = [min(1.0, (v["main_acc"] - v["expected_noise_only"]) / max(1e-9, v["main_acc"] - v["observed"]))
                     for v in rn.values() if v["main_acc"] - v["observed"] > 0.02]
            rotation_txt = (f"; for the thinking models sampling noise alone accounts for {rng(share)}% of the drop" if share else "")
        rg = {c: v for c, v in X["rotation_noise"].items() if c in FROZEN and not thinks(c) and v.get("expected_noise_only") is not None}
        gs = [max(0.0, min(1.0, (v["main_acc"] - v["expected_noise_only"]) / (v["main_acc"] - v["observed"])))
              for v in rg.values() if v["main_acc"] - v["observed"] > 0.02]
        if gs:
            rotation_txt += (f"; for the thinking-off models, whose greedy runs barely change, it accounts for {rng(gs)}%, "
                             "so most of their drop is order sensitivity")
        if rotation_txt:
            rotation_txt += " (section 7.6)"
        g = [X["reruns"][c]["S1-A"]["changed"] for c in FROZEN if X["reruns"].get(c, {}).get("S1-A")]
        if g:
            greedy_txt = f" almost exactly (a greedy repeat changes {rng(g, 1)}% of S1-A answers)"
    closed_box = ""
    if closed:
        def best_line(exp, f, k):
            cf = E[exp]["configs"]
            ob = max(FROZEN, key=lambda c: cf[c][f][k]["value"])
            return ", ".join(f"{esc(BASE[c])} {pct(cf[c][f][k]['value'])}" for c in closed) + f" (best open: {esc(name(ob))} {pct(cf[ob][f][k]['value'])})"
        closed_box = f"""<div class=box style="border-left-color:#eb6834;background:#fdf3ee">
<p><b>Closed models (added after the freeze)</b></p>
<ul>
<li>Material accuracy: {best_line("S1-A", "material", "overall")}.</li>
<li>Reflectance, balanced: {best_line("S1-A", "reflectance", "balanced")}.</li>
<li>Thermal mass, clear-cut, balanced: {best_line("S1-P", "thermal_clear_cut", "balanced")}.</li>
<li>Porosity, clear-cut, balanced: {best_line("S1-P", "porosity_clear_cut", "balanced")}.</li>
</ul>
<p class=note>Comparisons with the reference are in section 1 (their own Holm correction). Every analysis below includes them.</p>
</div>"""

    body = f"""
<h1>BLOCKMIND Stage 1 results</h1>
<div class=sub>Protocol final-20261209 · test split (84 buildings; dev buildings excluded) · 16 open-model configurations
(10 models, thinking off and on where the model allows){closed_sub} · scored with the frozen analysis plan
(<code>results/scores/reference/stage1_open16</code>){review_sub}</div>
{kpis}

{closed_box}
<div class=box>
<p><b>Main findings{findings_scope}</b></p>
<ul>
<li><b>Materials are mostly recognised, physics much less so.</b> The best models name the material at 80–82%
(majority guess 38.9%) and separate reflective from non-reflective surfaces at about 81% balanced accuracy. Thermal mass
on clear-cut points tops out at 67.7% balanced (majority guess 33.3%), porosity at 76.4% (majority guess 50%: the clear-cut
porosity points are only porous or non-porous, so a semi-porous answer is always wrong).</li>
<li><b>The top group is close together.</b> Against the pre-specified reference (MiniCPM-V-4.7 · think), only
Qwen3.6-27B without thinking is significantly better, and only on material (+4.1 points, Holm-corrected). No model is
significantly better on reflectance, thermal mass or porosity. Rank intervals overlap across the top five or six.</li>
<li><b>Common materials hide weak rare classes.</b> Balanced material accuracy is only about 50% for the best models:
plaster or drywall, textile and wood are at 80–97%, while brick (mostly 25–50%), plastic, laminate (mostly called
wood) and mineral fibre stay low. Laminate and mineral fibre are never right for any model.</li>
<li><b>Thinking helps the physics questions, not recognition.</b> Thinking changes material accuracy by a few points in
either direction but lifts thermal mass a lot for some models (Qwen3.6-27B: 37.0 → 66.4 balanced; InternVL3.5 34.0 → 41.2).</li>
<li><b>Most physics errors are not just wrong materials.</b> Even when a model names the material correctly, it gives
the right thermal-mass band only 57–66% of the time (the best models). Told the material as text with no photo, most models
do clearly better{name_only_txt}. So much of the gap is in going from the photo to
the material and from the material to its properties in one step: the models' physics answers often do not follow even their
own material answer{consistency_txt}.</li>
<li><b>The object name helps the weak models most.</b> Giving their object name adds 11–13 points of material accuracy for
Kimi-VL, LLaVA-OV and Molmo2, and 0–6 points for the strong models; reflectance barely moves.</li>
<li><b>Results are stable across wording and marker, less so across option order.</b> Six wordings move material
accuracy by about 1 point (SD); the alternative marker changes little. But requiring the right physics answer under every
option order (S1-P rotation) drops thinking models by 7–24 points, so their physics answers are partly order- and
sample-dependent{rotation_txt}.</li>
<li><b>No sign of tuning leakage.</b> On the eyes-off points (never seen by any model or prompt during development{eyes_txt}),
material accuracy matches the rest within about 2 points for every model but Molmo2 (4.6 points higher on them). The two-photo
sets have too few eyes-off points (15 material points in S1-A2) to judge.</li>
</ul>
</div>
<p class=note>All values are %. Brackets: 95% interval from a hierarchical model with a random effect per building
(the scorer also reports a two-stage cluster bootstrap). Not sure / cannot tell / invalid / missing / cut-off answers count
as wrong. Balanced = mean recall over the key's classes. Clear-cut = points whose catalogue range falls in one band (the
plaster-or-drywall group is borderline: either band accepted, so it sits outside the clear-cut sets).
Points inherited from Stage 2 markers are treated exactly like the original Stage 1 points.</p>

<h2 class=pb>1. Headline results</h2>
{fig("headline", "Figure 1. The four headline metrics (frozen H list: material and reflectance; thermal mass and porosity are the S1-P comparisons). Sorted by model family; orange = thinking on. Dashed line = the guess with no model.")}
<h3>Pre-specified comparisons with the reference (MiniCPM-V-4.7 · think)</h3>
{comparisons(S)}
<p class=note>Difference in points, configuration minus reference, paired on the same points. Intervals: 95% for each
comparison on its own, <b>not adjusted</b> for the number of comparisons, so an interval can exclude 0 while the Holm p-value is
above 0.05. p-values: Holm-corrected over the 60 pre-specified comparisons{holm_extra}. Green = significantly better than the
reference, red = significantly worse (Holm).</p>
<h3>Rank intervals (joint cluster bootstrap, 95%)</h3>
{ranks(S)}

<h2 class=pb>2. Full tables</h2>
<h3>S1-A: material and reflectance from one photo</h3>
{T["S1-A"]}
<p class=note>{ca}. Material: 15 merged options; majority guess 38.9, balanced 7.7. Reflectance: majority 79.9 (balanced 50).
Original key = their unmerged label; eyes-off = the points no model or prompt saw during development{eyes_a}.</p>
<h3>S1-P: thermal mass, porosity and heat capacity from one photo</h3>
{T["S1-P"]}
<p class=note>{cp}. Thermal majority guess 54.1 (balanced 33.3); porosity majority 68.8 (balanced 50). The clear-cut porosity
points hold only two classes (non-porous and porous, no semi-porous), so a uniform guess over the three options scores 33.3
balanced (section 7.1). Heat capacity in range = the model's own number inside the catalogue range of the keyed material.</p>
<h3>S1-A2: two photos (points inherited from Stage 2)</h3>
{T["S1-A2"]}
<p class=note>{ca2}.{eyes_a2}</p>
<h3>S1-P2: two photos</h3>
{T["S1-P2"]}
<p class=note>{cp2}. Small sets (23 buildings): wide intervals.</p>

<h2 class=pb>3. What the models get wrong</h2>
{fig("thinking", "Figure 2. Thinking off (blue) → on (orange) per model family. *Kimi-VL: the instruct and the Thinking-2506 checkpoints are different models.")}
<ul>
<li>Thinking moves material accuracy by at most about 6 points, in both directions (Qwen3.6-27B is 2 points worse with thinking).</li>
<li>On thermal mass, thinking matters most: Qwen3.6-27B goes from 37.0 to 66.4 and GLM-4.6V-Flash from 49.6 to 62.5. Without thinking,
Qwen3.6-27B is right on 99.6% of the plaster-or-drywall points (either of low/medium accepted) but on only 14.7% of the
clear-cut points: it leans to the lower bands.</li>
<li>Qwen3.6-35B-A3B without thinking is the odd case: strong on the clear-cut thermal points (66.8 balanced) but only 48.6% on all
points, because it rarely gives the borderline plaster-or-drywall points a low or medium band (12.6%).</li>
</ul>
{fig("perclass", f"Figure 3. Material recall by class (S1-A, %). n = test points of that class ({n_material:,} points in all). Classes are sorted alphabetically.")}
<ul>
<li>Every model is near-perfect on plaster or drywall (the most common class); textile and wood follow.</li>
<li>Laminate (mostly called wood) and mineral fibre are never recognised; plastic, brick (except Molmo2) and paper or wallpaper are weak.
Glass is 60–72% for the good models, with errors spread over metal, plaster and wood.</li>
</ul>
{fig("pk", "Figure 4. Perception vs knowledge: thermal-mass and porosity accuracy split by whether the same model named the material correctly on that point (S1-A answer).")}
<ul>
<li>For many models the property is not more often right when the material was named right, and sometimes less often
(e.g. Qwen3.6-35B-A3B thermal: 62% vs 71%; the thinking version shows the same). Points with a wrongly named material are mostly other
materials that often share a band (laminate called wood), so this split mixes classes; section 7.5 checks consistency directly.</li>
<li>The clearest link is in porosity for the thinking models (GLM-4.6V-Flash · think 86% vs 55%; Qwen3.6-35B-A3B · think 72% vs 43%).</li>
</ul>

<h2 class=pb>4. Exploratory ablations (outside the frozen comparisons)</h2>
{fig("arms", "Figure 5. Left: material with their object name in the prompt, robustness subset. Middle and right: physics from their material label as text, no photo (mean of 3 samples), clear-cut points. Grey = the main run on the same points.")}
{arms_table(S)}
<p class=note>Plain accuracy on the same points (not balanced). Difference with 95% paired interval.</p>
<ul>
<li><b>Object name:</b> strong models gain 0–6 points of material accuracy (two thinking models lose about 1); the weak models gain
11–13. Reflectance changes by −2 to +4 points.</li>
<li><b>Material name, no photo:</b> porosity becomes much easier for most models (Qwen3.6-35B-A3B · think 64.9 → 95.2, Ovis2.5 · think
45.7 → 91.5, InternVL3.5 42.7 → 87.8). Thermal mass improves less (best about 81%, most 45–74%), so even knowing the material
the models do not reliably know its thermal mass. Molmo2 gets worse on both without the photo.</li>
</ul>

<h2 class=pb>5. Robustness</h2>
{fig("robust", "Figure 6. Left: material accuracy across the main wording and five rewordings (robustness subset). Middle: share of S1-A answers that differ between a rerun and the main run. Right: S1-P accuracy in the main run vs being right under every option rotation.")}
{robust_table(S)}
<p class=note>Format and marker columns: accuracy difference from the main run in points on the same points (S1-A material).
Rerun change: share of S1-A answers that differ between a <b>sampled</b> rerun and the main run. The reruns sample on purpose with each
model card's recommended sampling (thinking configurations: their thinking sampling; thinking-off configurations: their
non-thinking sampling); the main runs of thinking-off configurations are greedy (section 7.7).</p>
<ul>
<li>Wording: SD 0.4–1.5 points for all models except Molmo2 (2.8). The model ranking is stable (mean Kendall τ between wordings 0.76).</li>
<li>Sampled with their card settings, thinking-off models change 3–7% of answers on a rerun. Molmo2 (41.5%) and LLaVA-OV
(19.7%) have no card recommendation and were sampled at temperature 1 with no truncation; this measures that sampling, not their
greedy main runs, which repeat{greedy_txt} (section 7.7).</li>
<li>Free-text and choice formats cost up to about 7 points (MiniCPM-V-4.7 · think, choice: −7.4); the alternative marker stays within about ±2 for
all but Kimi-VL-Instruct (−4.6) and Kimi-VL-Thinking (−2.3).</li>
<li>Option rotation: thinking models lose 7–24 points when they must be right under every option order (Ovis2.5 · think 63.3 → 39.1;
MiniCPM-V-4.7 · think 74.0 → 55.8); greedy models lose 0–13. For the thinking models part of this is sampling noise; for the greedy
models, whose repeats barely change, it is mostly order sensitivity (section 7.6).</li>
</ul>
<h3>Answers cut off at the token limit (only non-zero rows)</h3>
{cutoff_table(S)}

<h2 class=pb>6. Human-parity checks (exploratory)</h2>
<p>Scoring-only splits from the parity audit: like-for-like subsets of what the annotator had. They do not change any
number above.</p>
{fig("parity", "Figure 7. Thermal mass on all S1-P points, split into the plaster-or-drywall points (either band accepted) and the rest.")}
<ul>
<li><b>Glass:</b> leaving out glass-keyed points, reflectance balanced accuracy of the top models stays about the same or rises
(Qwen3.6-35B-A3B · think 82.7, Qwen3.6-27B · think 82.3); the ranking holds.</li>
<li><b>Plaster or drywall:</b> because either band is accepted there, a model that always says "low/medium" scores near 100% on these
points (InternVL3.5, Qwen3.6-27B without thinking, Kimi-VL-Instruct) but 64% on the rest. Read "thermal all" with this in mind; the
clear-cut metric excludes these points.</li>
</ul>
{parity}

{review}
<h2>{not_n}. What is not in this report</h2>
<ul>
<li>{closed_line}</li>
<li>Agreement between the three annotators, and of the models with them: results/agreement/.</li>
<li>Private photographs and a contamination check: none in this protocol (Matterport3D only; analysis plan sections 1 and 10).</li>
<li>Stage 2 and the question sets: results/scores/reference/stage2_all/.</li>
</ul>
"""
    page = f"<!doctype html><html><head><meta charset=utf-8><title>BLOCKMIND Stage 1 results</title><style>{CSS}</style></head><body>{body}</body></html>"
    out = scores_dir / "stage1_results.html"
    out.write_text(page)
    print(out)


def to_pdf(scores_dir):
    from playwright.sync_api import sync_playwright
    src = scores_dir / "stage1_results.html"
    dst = scores_dir / "stage1_results.pdf"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(src.resolve().as_uri())
        pg.pdf(path=str(dst), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template="<div style='font-size:7px;color:#6b6b66;width:100%;text-align:center'>BLOCKMIND Stage 1 results · "
                               "<span class=pageNumber></span> / <span class=totalPages></span></div>",
               margin={"top": "14mm", "bottom": "16mm", "left": "12mm", "right": "12mm"})
        b.close()
    print(dst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["html", "pdf"])
    ap.add_argument("--scores", type=Path, required=True)
    a = ap.parse_args()
    build(a.scores) if a.mode == "html" else to_pdf(a.scores)
