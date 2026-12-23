#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the scorer of every final experiment, with intervals and baselines beside
every number.

Inputs (read only): predictions.jsonl rows (final_common.PREDICTION_FIELDS) in run directories
results/{stage1,stage2,questions}/<model>/<variant>/ (+ run.json) and baseline runs
results/baselines/<name>/<stage>/ (scripts/final_baselines.py, model "baseline:<name>"); the keys
data/benchmark/{stage1,stage2,questions}/answers*.jsonl (scripts/final_keys.py, scripts/final_questions.py), the
Stage 2 items data/stage2_walks/items.jsonl, the question items, splits.json.
Output: <out>/scores.json (every number, its interval, its cluster count) and <out>/report.md.

Scoring rules (review "Scoring not_sure and cannot_tell"; docs/BENCHMARK.md has the full list)
  every scored cell      correct = the answer is one of the key's accepted values. not_sure / cannot_tell = an
                         abstention (wrong); invalid fields, missing answers and answers cut off at the token limit
                         (stop reason max_tokens / length) are wrong. Three numbers per experiment: coverage (share
                         answered), accuracy on answered cells, overall accuracy (abstentions wrong).
  exceptions             a cell whose key is not_sure (SEALED with no closure; the annotator's not_determinable exposure
                         cells = the undecidable subset) counts not_sure as correct and is reported on its own.
  3-sample families      (A, B, C and every question set) main = mean over the samples of each cell; majority vote
                         secondary (a three-way split = not_sure); pass^3 = all samples right; sample agreement. Samples
                         are never items: intervals use one value per cell.
  dev split              items in dev buildings (splits.json) are left out of every reported number (--split dev scores
                         the trial run only).
  intervals              final_stats: hierarchical Bayesian (random effect per building) main, Wilson when unclustered,
                         two-stage cluster bootstrap check (flagged when it disagrees); kappa, F1, Spearman and other
                         non-proportions: cluster bootstrap only.

  $PYS scripts/final_score.py score --runs results --out results/scores/main
  $PYS scripts/final_score.py score --runs DIR [DIR ...] --split dev --out results/scores/trial
PYS = .venv_stats/bin/python (statsmodels / scikit-learn for the decay model and the TsT
audit; without them those two sections are skipped and say so).
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import itertools
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_stats as S  # noqa: E402

NS, CT = C.NS, C.CT
ABSTAIN = {NS, CT}
CUTOFF_STOPS = {"max_tokens", "length", "max_output_tokens", "MAX_TOKENS", "model_length_capped"}
FAIL = "__fail__"                       # a sample with no usable value (invalid, missing, cut off)
THREE = ("A_exposure", "B_passage", "C_heating")
S2_ITEMS = C.S2_RING / "items.jsonl"
S2_EPISODES = C.S2_RING / "episodes.json"
THERMAL, POROSITY = ("low", "medium", "high"), ("non-porous", "semi-porous", "porous")
SPILL_ORDER = ("stays_on_surface", "partly", "soaks_in")
CHANNELS = ("rain", "sunlight", "air", "visible_light")
EXTERIOR_IMAGES = tuple(str(k) for k in range(7, 13))
PAIR_FAMILIES = ("C_heating", "heating_sameside", "hot_in_sun", "warm_after_dark", "shinier")
FLIP = {"first": "second", "second": "first", "about_the_same": "about_the_same"}
# S2-P middle level (pre-registered, docs/BENCHMARK.md): entries a photograph cannot tell apart. The
# gypsum / plaster group is exactly the plaster group the paint rule accepts for a painted wall
# (final_common.PAINTED_WALL_ENTRIES: gypsum board and the plaster entries, tadelakt included, EIFS stucco excluded).
MIDDLE_GROUPS = {"clear_glass": ("glass_clear_float", "glass_tempered", "glass_curtain_wall"),
                 "softwood": ("softwood_pine", "softwood_spruce"),
                 "tropical_hardwood": ("tropical_hardwood_ipe", "tropical_hardwood_merbau", "tropical_hardwood_teak"),
                 "gypsum_or_plaster": tuple(C.PAINTED_WALL_ENTRIES)}
MIDDLE_OF = {e: g for g, es in MIDDLE_GROUPS.items() for e in es}
FINISH_MERGE = {"polished": "polished_or_coated", "coated_sealed": "polished_or_coated"}
# Q-PO main score (dev-trial decision 2026-12-10, analysis plan deviations log): is there a fixed obstruction above the
# point? Their obstruction labels were kept only where they agree with their overhead-shelter label, and they marked a side
# obstruction on 1 of 111 items (indoor points beside walls are "overhead"), so only the overhead part is keyed; the
# exact five-way answer is secondary.
OVERHEAD_OF = {"overhead": "yes", "overhead_and_side": "yes", "none": "no", "side": "no"}
# Q-DS main score (2026-12-10, audit_q C6): closed vs not closed. The PDF asks "open or closed"; the build also offers
# ajar, so open and ajar are both "not closed". The exact three-way answer is secondary.
CLOSED_OF = {"closed": "closed", "open": "not_closed", "ajar": "not_closed"}
# question families whose main score is a coarser field derived from the single answer field (the exact answer is the
# secondary "exact_answer"): family -> (derived field, answer -> derived value)
DERIVED_MAIN = {"point_obstruction": ("obstruction_overhead", OVERHEAD_OF), "door_state": ("door_closed", CLOSED_OF)}
DERIVED_FIELD = {f: m for f, m in DERIVED_MAIN.values()}
# Q-GD headline (2026-12-10, audit_q C3): the items whose sun and rain keys diverge (the PDF builds Q-GD so that they
# diverge; rain is not_hit on every item and follows from the definitions), an item right in a sample only when both
# fields are right (mean over samples); every item and field is secondary.
QGD_HEADLINE = "both fields right on the diverging items"
QGD_DIVERGE_TAGS = ("diverge", "diverging", "sun_rain_diverge", "keys_diverge")
# families of the question sets whose cells are scored with balanced accuracy (strata = gold classes)
Q_BALANCED = ("reseen_ring", "spill", "sametype_sameside", "passage")
# roles of the Stage 2 experiments (analysis plan section 3); question-set roles come from final_common.Q_FAMILIES
S2_ROLES = {"S2-P": "main", "S2-A": "main", "S2-D": "main", "S2-O": "diagnostic", "S2-B": "control", "S2-C": "control",
            "S2-V": "control"}
ROLE_NOTE = {"main": "headline in the Holm list, rank intervals", "control": "control: intervals only, no ranking or Holm test",
             "diagnostic": "diagnostic: intervals only, no ranking or Holm test",
             "descriptive": "descriptive: intervals only, no ranking or Holm test",
             "probe": "probe: intervals only, no ranking or Holm test"}
# question-family ids in the key -> the names reported
Q_ALIAS = {"passage_v5": "passage", "glass_door_v5": "glass_door", "hot_in_sun_v5": "hot_in_sun",
           "warm_after_dark_v5": "warm_after_dark", "spill_v5": "spill", "reseen_dots": "reseen_ring"}
EXPERIMENT_OF_FAMILY = {"P_surface": "S2-P", "P_opening": "S2-O", "D_same_type": "S2-D", "V_reseen": "S2-V",
                        "A_exposure": "S2-A", "B_passage": "S2-B", "C_heating": "S2-C", "M_recall": "S2-M",
                        "M_applyA": "S2-M", "M_applyD": "S2-M", **{f: e for f, (e, _) in C.Q_FAMILIES.items()}}


# ── io ────────────────────────────────────────────────────────────────────────
def rows(path):
    path = Path(path)
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def _with_walks(summary, walks):
    """A summary dict with its number of walks (Stage 2 / question-set units), for the report's count lines."""
    if summary is not None:
        summary["walks"] = len({w for w in walks if w})
    return summary


def mean(xs):
    xs = [x for x in xs if x is not None]
    return float(sum(xs) / len(xs)) if xs else None


def canon(v):
    """Comparable form of an answer or key value: lists (sets) as sorted tuples."""
    if isinstance(v, list):
        return tuple(sorted(str(x) for x in v))
    return v


def is_abstain(v):
    return v in ABSTAIN or v == (NS,) or v == (CT,)


class Run:
    """One run directory: predictions.jsonl (+ run.json). label = the model configuration (the model directory name,
    e.g. glm46v_flash_think; baseline rows keep their model field 'baseline:<name>')."""

    def __init__(self, path):
        self.path = Path(path)
        self.rows = rows(self.path / "predictions.jsonl")
        self.record = json.loads((self.path / "run.json").read_text()) if (self.path / "run.json").exists() else {}
        models = Counter(r.get("model") for r in self.rows)
        top = models.most_common(1)[0][0] if models else None
        self.label = top if (top or "").startswith("baseline:") else self.path.parent.name
        self.stage = Counter(r.get("stage") for r in self.rows).most_common(1)[0][0] if self.rows else None


def discover(paths):
    """Run directories under the given paths. Skipped: the frozen runner's own ledger directory (<variant>/runner/,
    scripts/final_s2.py), score outputs, and files whose rows are not final-protocol prediction rows."""
    out, skipped = [], []
    for p in paths:
        p = Path(p)
        found = [p] if (p / "predictions.jsonl").exists() else sorted(q.parent for q in p.rglob("predictions.jsonl"))
        for q in found:
            if "scores" in q.parts or "runner" in q.parts:
                continue
            run = Run(q)
            if run.rows and any(r.get("protocol") != C.PROTOCOL for r in run.rows):
                skipped.append(str(q))
                continue
            out.append(run)
    if skipped:
        print(f"skipped {len(skipped)} directories without final-protocol rows: {skipped[:5]}", file=sys.stderr)
    return out


def parse_condition(cond):
    """'M_note:k=6' -> ('M_note', 6); 'vision' -> ('vision', None)."""
    m = re.match(r"^(.*?):k=(\d+)$", cond or "")
    return (m.group(1), int(m.group(2))) if m else (cond, None)


# ── keys ──────────────────────────────────────────────────────────────────────
class Keys:
    """Every answer key the scorer reads, the item metadata it needs and the split. Falls back to the Stage 1 point set
    and Stage 2 walk keys (development only, recorded in the report) where a final key does not exist yet."""

    def __init__(self, data=C.DATA, split="test", allow_fallback=False):
        self.data, self.split, self.notes = Path(data), split, []
        self.splits = json.loads((self.data / "splits.json").read_text()) if (self.data / "splits.json").exists() else None
        if self.splits is None and split != "all":
            if not allow_fallback:
                raise SystemExit(f"{self.data}/splits.json is missing (dev is excluded from every reported result)")
            self.notes.append("no splits.json: every item scored (development only)")
        self.building_split = (self.splits or {}).get("buildings", {})
        # Stage 1
        s1 = self.data / "stage1"
        if (s1 / "answers.jsonl").exists():
            self.s1 = {r["sample_id"]: r for r in rows(s1 / "answers.jsonl")}
            self.s1_original = {r["sample_id"]: r for r in rows(s1 / "answers_original.jsonl")}
        else:
            if not allow_fallback:
                raise SystemExit(f"{s1}/answers.jsonl missing")
            v6 = rows(C.S1_RING / "answers.jsonl")
            self.s1 = {r["sample_id"]: s1_row_from_v6(r) for r in v6}
            self.s1_original = {r["sample_id"]: r for r in v6}
            self.notes.append("Stage 1 key: point-set fallback (final key not built)")
        # Stage 2
        s2 = self.data / "stage2"
        self.s2_items = {r["item_id"]: r for r in rows(S2_ITEMS)}
        self.episodes = {e["episode_id"]: e for e in json.loads(S2_EPISODES.read_text())}
        if (s2 / "answers.jsonl").exists():
            self.s2 = {r["item_id"]: r for r in rows(s2 / "answers.jsonl")}
            self.s2_keys = {"annotator": self.s2, "original": {r["item_id"]: r for r in rows(s2 / "answers_original.jsonl")}}
            for name, f in (("geometry", "answers_geokey.jsonl"), ("vgeo", "answers_vgeo.jsonl")):
                if (s2 / f).exists():
                    self.s2_keys[name] = {r["item_id"]: r for r in rows(s2 / f)}
            self.marker_refs = json.loads((s2 / "marker_refs.json").read_text()) if (s2 / "marker_refs.json").exists() else {}
        else:
            if not allow_fallback:
                raise SystemExit(f"{s2}/answers.jsonl missing")
            self.s2 = {r["item_id"]: r for r in rows(C.S2_RING / "answers.jsonl")}
            self.s2_keys = {"annotator": self.s2, "original": self.s2}
            geo = rows(C.S2_GEOKEY / "answers.jsonl")
            if geo:
                self.s2_keys["geometry"] = {r["item_id"]: r for r in geo}
            oracle = json.loads((C.S2_RING / "oracle_facts.json").read_text())
            self.marker_refs = {eid: {n: {**m, "accepted": [m["entry"]] if m.get("entry") else []}
                                      for n, m in o["markers"].items()} for eid, o in oracle.items()}
            self.notes.append("Stage 2 key: walk-set fallback (final key not built)")
        # question sets
        q = self.data / "questions"
        if (q / "answers.jsonl").exists():
            self.q = {r["item_id"]: r for r in rows(q / "answers.jsonl")}
            self.q_items = {r["item_id"]: r for r in rows(q / "items.jsonl")}
            fam_of = lambda r: Q_ALIAS.get(r["family"], r["family"])
            if Q_ONLY:
                self.q = {i: r for i, r in self.q.items() if fam_of(r) in Q_ONLY}
                self.notes.append(f"question sets: only {sorted(Q_ONLY)} scored (BM_Q_ONLY)")
            if Q_CLEAR_ONLY:
                textile = lambda r: any((x or {}).get("type") == "textile_soft"
                                        for x in ((r.get("tags") or {}).get("refs") or {}).values())
                self.q = {i: r for i, r in self.q.items()
                          if fam_of(r) not in Q_CLEAR_ONLY
                          or ((r.get("gold") or {}).get("answer") != "about_the_same" and not textile(r))}
                self.notes.append(f"question sets {sorted(Q_CLEAR_ONLY)}: only the pairs whose two catalogue ranges do "
                                  "not overlap and that hold no textile surface are scored (BM_Q_CLEAR_ONLY)")
        else:
            self.q, self.q_items = {}, {}
            if allow_fallback:
                self.notes.append("question-set key: none (final questions not built)")
        # side and frames of every Stage 2 marker (episodes.json: the frozen walk; final refs when present)
        self.marker = {}
        for eid, ep in self.episodes.items():
            for mid, m in ep["markers"].items():
                self.marker[(eid, m["number"])] = {"id": mid, "side": m["side"], "frames": m["frames"]}
        # the S1-A2 / S1-P2 points, defined by the data (not by the runs): a Level 2 point whose marker is drawn in a walk
        # frame other than its anchor (scripts/final_s1.py Data.second_view); 247 points after QC, 29 of them dev
        self.s1_two_photo = {sid for sid, a in self.s1.items() if has_second_view(a.get("level2"), self.episodes)}

    # split and clusters
    def keep_building(self, b):
        if self.split == "all" or not self.building_split:
            return True
        return self.building_split.get(b) == self.split

    @staticmethod
    def building(item_or_eid):
        return C.building_of_episode(item_or_eid)


def has_second_view(l2, episodes):
    """A Stage 1 point made from a Level 2 marker has a second photograph when its marker is drawn in a walk frame other
    than the anchor frame (scripts/final_s1.py Data.second_view, l1_v5_open.second_view)."""
    if not l2 or not l2.get("episode_id") or not l2.get("marker_id"):
        return False
    ep = episodes.get(l2["episode_id"])
    if not ep or l2["marker_id"] not in ep["markers"]:
        return False
    try:
        anchor = int(str(l2.get("anchor_frame"))[1:])
    except ValueError:
        return False
    return any(int(k) != anchor for k in ep["markers"][l2["marker_id"]]["frames"])


def s1_row_from_v6(a):
    """Development fallback: a v6 answer row in the final key's layout (merged labels; one band, no ranges)."""
    ph = a["physics"]
    t, p = ph["thermal_mass"], ph["porosity"]
    lab = C.s1_material(a["material_label"])
    return {"sample_id": a["sample_id"], "scene_id": a["scene_id"],
            "source": {"hp_": "stage1", "l2s": "level2_surface", "l2b": "level2_boundary"}[a["sample_id"][:3]],
            "eyes_off": None, "object_name": a.get("object_name"), "material_label": lab, "material_label_original": a["material_label"],
            "material_label_laminate_plastic": C.S1_LAMINATE_PLASTIC if lab in ("laminate", "plastic") else lab,
            "eligible_material": bool(a["eligible_material"]), "reflectance": a["reflectance"],
            "eligible_reflectance": bool(a["eligible_reflectance"]), "level2": a.get("level2"),
            "physics": {"thermal_mass": {"eligible": bool(t["eligible"]), "accepted": [t["label"]] if t["eligible"] else [],
                                         "label": t["label"], "borderline": False, "clear_cut": bool(t["eligible"])},
                        "heat_capacity_estimate": {"eligible": False, "range": None, "catalogue_values": []},
                        "porosity": {"eligible": bool(p["eligible"]), "label": p["label"], "borderline": False,
                                     "clear_cut": bool(p["eligible"])}}}


# ── cells ─────────────────────────────────────────────────────────────────────
# Paper setting (added after the analysis plan was frozen): material classes whose points are left out of the Stage 1
# thermal-mass and heat-capacity-estimate scores. Set by the environment (BM_S1_THERMAL_EXCLUDE=textile), so that every
# script built on s1_cells scores the same points; empty (the default) = the frozen scoring. Reason: the S1-P prompt says
# "Imagine a thick, solid block of this material", while the key of a textile is the value of the product as laid (carpet
# with the air in its pile, 0.25-0.50 MJ/(m3 K)); a solid block of its fibre is 1.5-2.2. The reasoning models state both
# readings and follow the prompt, so on these points the key cannot tell a wrong answer from the other convention.
import os  # noqa: E402
S1_THERMAL_EXCLUDE = frozenset(x for x in os.environ.get("BM_S1_THERMAL_EXCLUDE", "").split(",") if x)
# Paper setting: question families scored only on their clearly different pairs (BM_Q_CLEAR_ONLY=warm_after_dark:
# which surface is warmer an hour after sunset also depends on conductivity, which the question does not fix, so a pair
# whose heat-capacity ranges overlap has no answer that follows from heat capacity alone; the frozen key called it
# "about the same"; pairs with a textile surface are left out as in Stage 1, because the question says "a thick, solid
# layer of its material"), and BM_Q_ONLY to rescore a few families quickly. Both empty (the default) = the frozen scoring.
Q_CLEAR_ONLY = frozenset(x for x in os.environ.get("BM_Q_CLEAR_ONLY", "").split(",") if x)
Q_ONLY = frozenset(x for x in os.environ.get("BM_Q_ONLY", "").split(",") if x)


class Cell:
    """One scored unit: an item field (Stage 2 exposure: one marker x channel; memory: one round)."""
    __slots__ = ("cid", "item_id", "field", "round", "building", "walk", "gold", "accepted", "abstain_ok", "tags")

    def __init__(self, item_id, field, building, walk, gold, accepted, abstain_ok=False, tags=None, round_=None):
        self.cid = (item_id, field, round_)
        self.item_id, self.field, self.round = item_id, field, round_
        self.building, self.walk = building, walk
        self.gold = gold
        self.accepted = frozenset(accepted)
        self.abstain_ok = abstain_ok
        self.tags = tags or {}


def _accepted(value):
    """Key value -> accepted canonical values (a list field holds alternatives: correct = any of them)."""
    if isinstance(value, list):
        return [canon(v) for v in value]
    return [canon(value)]


def s1_cells(keys, experiment, key="final", sample_ids=None):
    """Stage 1 cells. key: final | original | laminate_plastic. S1-A2 / S1-P2: only the two-photo points of the data
    (Keys.s1_two_photo), whatever a configuration answered (a point it left missing is scored wrong)."""
    out = []
    two = experiment in ("S1-A2", "S1-P2")
    for sid, a in keys.s1.items():
        if sample_ids is not None and sid not in sample_ids:
            continue
        if two and sid not in keys.s1_two_photo:
            continue
        b = a["scene_id"]
        if not keys.keep_building(b):
            continue
        tags = {"eyes_off": bool(a.get("eyes_off")) if a.get("eyes_off") is not None else
                bool(((keys.splits or {}).get("tags", {}).get("stage1", {}).get(sid) or {}).get("eyes_off")),
                "source": a.get("source"), "material": a.get("material_label")}
        if experiment in ("S1-A", "S1-A2"):
            if key == "original":
                o = keys.s1_original.get(sid)
                if o and o.get("eligible_material") and o.get("material_label"):
                    g = C.s1_material(o["material_label"])
                    out.append(Cell(sid, "material", b, None, g, [g], tags=tags))
            elif a.get("eligible_material") and a.get("material_label"):
                g = a["material_label_laminate_plastic"] if key == "laminate_plastic" else a["material_label"]
                out.append(Cell(sid, "material", b, None, g, [g], tags=tags))
            if key != "laminate_plastic" and a.get("eligible_reflectance") and a.get("reflectance") in ("reflective", "non_reflective"):
                out.append(Cell(sid, "reflectance", b, None, a["reflectance"], [a["reflectance"]], tags=tags))
        else:
            ph = a["physics"]
            no_thermal = a.get("material_label") in S1_THERMAL_EXCLUDE
            if key == "original":
                o = keys.s1_original.get(sid, {}).get("physics", {})
                for dim in ("thermal_mass", "porosity"):
                    d = o.get(dim) or {}
                    if dim == "thermal_mass" and no_thermal:
                        continue
                    if d.get("eligible") and d.get("label"):
                        out.append(Cell(sid, dim, b, None, d["label"], [d["label"]], tags={**tags, "clear_cut": True}))
                continue
            t = ph["thermal_mass"]
            if t.get("eligible") and t.get("accepted") and not no_thermal:
                gold = t["label"] if t.get("clear_cut") else "|".join(t["accepted"])
                out.append(Cell(sid, "thermal_mass", b, None, gold, t["accepted"],
                                tags={**tags, "clear_cut": bool(t.get("clear_cut")), "vhc_range": t.get("vhc_range")}))
            p = ph["porosity"]
            if p.get("eligible") and p.get("label"):
                out.append(Cell(sid, "porosity", b, None, p["label"], [p["label"]],
                                tags={**tags, "clear_cut": bool(p.get("clear_cut", True))}))
            h = ph.get("heat_capacity_estimate") or {}
            if h.get("eligible") and h.get("range") and not no_thermal:
                vals = [v for v in h.get("catalogue_values") or [] if isinstance(v, (int, float)) and v > 0]
                out.append(Cell(sid, "heat_capacity_estimate", b, None, None, [],
                                tags={**tags, "range": h["range"],
                                      "catalogue_value": float(np.exp(np.mean(np.log(vals)))) if vals else None}))
    return out


def _marker_tags(keys, eid, n):
    m = keys.marker.get((eid, n), {})
    frames = m.get("frames") or []
    return {"side": m.get("side"), "frames": frames, "n_views": len(frames),
            "position": position_bin(frames)}


def position_bin(frames):
    """Image position of a marker (review gap 4): the first image that shows it, early 1-4 / middle 5-8 / late 9-12."""
    if not frames:
        return None
    f = min(int(x) for x in frames)
    return "early" if f <= 4 else ("middle" if f <= 8 else "late")


def s2_cells(keys, family, keyname="annotator", undecidable=False):
    """Stage 2 cells of one family under one key (annotator / geometry / original / vgeo). undecidable=True returns
    only the cells the key marks not_sure (correct answer: not_sure)."""
    key = keys.s2_keys.get(keyname)
    if key is None:
        return []
    out = []
    for iid, a in key.items():
        if a["family"] != family:
            continue
        eid = a["episode_id"]
        b = keys.building(eid)
        if not keys.keep_building(b):
            continue
        it = keys.s2_items.get(iid, {})
        gold, elig, tags = a["gold"], a["eligible"], a.get("tags", {})
        # undecidable cells (their not_determinable): not_sure is the right answer -- except on a marker QC removed
        # (tags.qc_removed "marker 8: ...; ..."), whose cells are out of every score
        removed = {int(x) for x in re.findall(r"marker (\d+):", tags.get("qc_removed") or "")}
        if re.search(r"^(?:episode|item):", tags.get("qc_removed") or ""):
            removed = set(range(1, 13))
        undec = {u for u in (tags.get("undecidable") or []) if not (u.startswith("marker_") and int(u.split("_")[1].split(".")[0]) in removed)}
        if family == "M_applyA" and tags.get("qc_removed"):
            undec = set()
        if family in ("A_exposure", "M_applyA"):
            for k in sorted(gold):
                for ch in ("sun", "rain"):
                    g = (gold[k] or {}).get(ch)
                    field = f"{k}.{ch}"
                    is_undec = field in undec
                    if undecidable != is_undec:
                        continue
                    if not undecidable and not elig[k][ch]:
                        continue
                    if family == "A_exposure":
                        n = int(k.split("_")[1])
                        mt = _marker_tags(keys, eid, n)
                        side = (tags.get("side") or {}).get(k, mt["side"])
                        geo = ((tags.get("geokey_agreement") or {}).get(k) or {}).get(ch)
                        ctag = {**mt, "side": side, "marker": n, "direction": it.get("direction"), "condition": it.get("condition"),
                                "channel": ch, "geokey": geo, "side_rule": "hit" if side == "exterior" else "not_hit",
                                "scenario_vs_photo": tags.get("scenario_vs_photo"), "pair_id": it.get("pair_id")}
                    else:
                        sid = k
                        d, c = {"S1": ("d1", "open"), "S2": ("d1", "sealed"), "S3": ("d2", "open"), "S4": ("d2", "sealed")}[sid]
                        ctag = {**_marker_tags(keys, eid, it.get("marker")), "direction": d, "condition": c, "channel": ch,
                                "scenario": sid, "marker": it.get("marker"), "last_seen": it.get("last_seen"),
                                "scenario_vs_photo": (tags.get("scenario_vs_photo") or {}).get(sid)}
                    acc = [NS] if is_undec else [g]
                    out.append(Cell(iid, field, b, eid, NS if is_undec else g, acc, abstain_ok=is_undec, tags=ctag))
            continue
        if undecidable:
            # SEALED with no closure: the key's not_sure (B_passage passes ["not_sure"]) -- none in the final data
            if family == "B_passage" and gold.get("passes") in ([NS], NS):
                out.append(Cell(iid, "passes", b, eid, (NS,), [(NS,)], abstain_ok=True, tags={"direction": it.get("direction")}))
            continue
        base_tags = {"direction": it.get("direction"), "condition": it.get("condition"), "ask": it.get("ask"),
                     "pair_id": it.get("pair_id"), "pair_key": it.get("pair_key"), "order": tags.get("order"),
                     "near_tie": tags.get("near_tie"), "relation": tags.get("relation"),
                     "scenario_vs_photo": tags.get("scenario_vs_photo"), "last_seen": it.get("last_seen")}
        if family in ("P_surface", "M_recall"):
            n = it.get("marker")
            mt = _marker_tags(keys, eid, n)
            side = (tags.get("side") if isinstance(tags.get("side"), str) else None) or mt["side"]
            for field in ("reference_entry", "reference_type", "reflectance", "finish", "shelter"):
                if field not in gold or not elig.get(field):
                    continue
                g = gold[field]
                acc = _accepted((a.get("accepted") or {}).get(field, g))
                ctag = {**base_tags, **mt, "side": side, "marker": n}
                gl = "|".join(sorted(map(str, g))) if isinstance(g, list) else g
                out.append(Cell(iid, field, b, eid, gl, acc, tags=ctag))
                if field == "reference_entry":
                    groups = sorted({MIDDLE_OF.get(e, e) for e in (g if isinstance(g, list) else [g])})
                    out.append(Cell(iid, "reference_middle", b, eid, "|".join(groups), groups, tags=ctag))
                if field == "finish":
                    out.append(Cell(iid, "finish_merged", b, eid, FINISH_MERGE.get(g, g), [FINISH_MERGE.get(g, g)], tags=ctag))
            continue
        if family == "P_opening":
            for field in ("kind", "width", "see_through", "blocking", "state"):
                if elig.get(field):
                    g = gold[field]
                    gl = "|".join(sorted(g)) if isinstance(g, list) else g
                    out.append(Cell(iid, field, b, eid, gl, _accepted((a.get("accepted") or {}).get(field, g)),
                                    tags={**base_tags, "door_state_changes": tags.get("door_state_changes")}))
            continue
        if family == "B_passage":
            if elig.get("passes") and gold.get("passes") is not None:
                g = canon(gold["passes"])
                out.append(Cell(iid, "passes", b, eid, g, [g], tags=base_tags))
                truth = set(gold["passes"]) - {"nothing"}
                for ch in CHANNELS:
                    out.append(Cell(iid, f"channel.{ch}", b, eid, ch in truth, [ch in truth], tags={**base_tags, "channel": ch}))
            continue
        if family == "V_reseen":
            if elig.get("images") and gold.get("images") is not None:
                g = canon(gold["images"])
                n = it.get("marker")
                ctag = {**base_tags, **_marker_tags(keys, eid, n), "marker": n, "truth": set(gold["images"]) - {"none"}}
                out.append(Cell(iid, "images", b, eid, g, [g], tags=ctag))
                truth = set(gold["images"]) - {"none"}
                out.append(Cell(iid, "any_visible", b, eid, bool(truth), [bool(truth)], tags=ctag))
                for k in EXTERIOR_IMAGES:
                    out.append(Cell(iid, f"image.{k}", b, eid, k in truth, [k in truth], tags=ctag))
            continue
        if family in ("D_same_type", "C_heating", "M_applyD"):
            if elig.get("answer") and gold.get("answer") is not None:
                ma, mb = it.get("marker_a", it.get("marker")), it.get("marker_b", it.get("partner"))
                ta, tb = _marker_tags(keys, eid, ma), _marker_tags(keys, eid, mb)
                ctag = {**base_tags, "markers": [ma, mb], "sides": [ta["side"], tb["side"]],
                        "frames": sorted(set(ta["frames"]) | set(tb["frames"])),
                        "position": position_bin(sorted(set(ta["frames"]) | set(tb["frames"])))}
                out.append(Cell(iid, "answer", b, eid, gold["answer"], [gold["answer"]], tags=ctag))
    return out


def s2_cells_cache(scorer, family):
    """s2_cells of the annotator key, computed once per scorer."""
    cache = scorer.cache.setdefault("s2_cells", {})
    if family not in cache:
        cache[family] = s2_cells(scorer.k, family)
    return cache[family]


def q_cells(keys, family):
    out = []
    for iid, k in keys.q.items():
        fam = Q_ALIAS.get(k["family"], k["family"])
        if fam != family:
            continue
        eid = k["episode_id"]
        b = keys.building(eid)
        if not keys.keep_building(b):
            continue
        it = keys.q_items.get(iid, {})
        markers = it.get("markers") or []
        mts = [_marker_tags(keys, eid, n) for n in markers]
        frames = sorted({f for m in mts for f in m["frames"]})
        tags = {**k.get("tags", {}), "markers": markers, "sides": [m["side"] for m in mts], "frames": frames,
                "position": position_bin(frames)}
        if family == "glass_door":
            tags["diverge"] = q_gd_diverges(k)
        for field, g in k["gold"].items():
            if g is None or field in (k.get("unscored") or {}):
                continue
            out.append(Cell(iid, field, b, eid, g, [g], tags=tags))
            if family in DERIVED_MAIN and field == "answer":
                dfield, mapping = DERIVED_MAIN[family]
                if g in mapping:
                    out.append(Cell(iid, dfield, b, eid, mapping[g], [mapping[g]], tags=tags))
    return out


def q_gd_diverges(k):
    """Q-GD: do the item's sun and rain keys diverge? The build's tag when present (a bool under one of QGD_DIVERGE_TAGS),
    else derived from the gold values (both decided and different)."""
    tags = k.get("tags") or {}
    for name in QGD_DIVERGE_TAGS:
        if isinstance(tags.get(name), bool):
            return tags[name]
    g = k.get("gold") or {}
    s, r = g.get("sun"), g.get("rain")
    return s not in (None, NS) and r not in (None, NS) and s != r


def q_headline_units(fam, cells):
    """(name, units) of a question family's headline: pairwise families -> {pair key: cells} (pair-level strict
    accuracy); Q-GD -> {item: its sun and rain cells} on the diverging items; families with a derived main field (Q-PO,
    Q-DS) -> that field's cells; else every cell (balanced accuracy for Q_BALANCED families)."""
    if fam in PAIR_FAMILIES:
        groups = defaultdict(list)
        for c in cells:
            groups[c.tags.get("pair_key") or c.tags.get("pair_id")].append(c)
        return "pair-level strict accuracy", dict(groups)
    if fam == "glass_door":
        groups = defaultdict(list)
        for c in cells:
            if c.tags.get("diverge") and c.field in ("sun", "rain"):
                groups[c.item_id].append(c)
        return QGD_HEADLINE, dict(groups)
    if fam in DERIVED_MAIN:
        return "accuracy", by_field(cells, DERIVED_MAIN[fam][0])
    return ("balanced accuracy" if fam in Q_BALANCED else "accuracy"), cells


def group_score(cs, sc):
    """Score of a group of cells (a pair's presentations, a Q-GD item's fields): right in sample s when every cell is
    right in sample s; mean over samples (main), and every sample right (pass_all)."""
    ns = max(len(sc[c.cid]["oks"]) for c in cs)
    per = [all(sc[c.cid]["oks"][s] if s < len(sc[c.cid]["oks"]) else False for c in cs) for s in range(ns)]
    return {"mean": mean(per), "pass_all": float(all(per)), "statuses": [st for c in cs for st in sc[c.cid]["statuses"]]}


# ── judging predictions ───────────────────────────────────────────────────────
def field_value(answer, field):
    """The model's value for a cell field (nested exposure 'marker_3.sun', B channels, V images, S2-P type)."""
    if answer is None:
        return None
    if field in ("reference_type", "reference_middle", "finish_merged"):
        raw = answer.get("reference_entry" if field != "finish_merged" else "finish")
        if raw is None or is_abstain(raw):
            return raw
        if field == "reference_type":
            return C.TYPE_OF.get(raw, "__not_an_entry__") if raw != "other" else "__other__"
        if field == "reference_middle":
            return MIDDLE_OF.get(raw, raw)
        return FINISH_MERGE.get(raw, raw)
    if field in DERIVED_FIELD:                       # Q-PO overhead part, Q-DS closed vs not closed
        raw = answer.get("answer")
        if raw is None or (isinstance(raw, str) and is_abstain(raw)):
            return raw
        return DERIVED_FIELD[field].get(raw, "__other__") if isinstance(raw, str) else "__other__"
    if field.startswith("channel."):
        v = answer.get("passes")
        if v is None or not isinstance(v, list):
            return None
        if v == [NS]:
            return NS
        return field.split(".", 1)[1] in set(v) - {"nothing"}
    if field.startswith("image."):
        v = answer.get("images")
        if v is None or not isinstance(v, list):
            return None
        if v == [NS]:
            return NS
        return field.split(".", 1)[1] in set(v) - {"none"}
    if field == "any_visible":
        v = answer.get("images")
        if v is None or not isinstance(v, list):
            return None
        if v == [NS]:
            return NS
        return bool(set(v) - {"none"})
    if "." in field:
        k, ch = field.split(".", 1)
        cell = answer.get(k)
        return cell.get(ch) if isinstance(cell, dict) else None
    v = answer.get(field)
    if field == "heat_capacity_estimate":
        return CT if v in ("null", CT) else v          # a valid JSON null is written "null" (goes with cannot_tell)
    return canon(v)


def judge(value, cell, row):
    """(status, correct) of one sample. status: answered | abstain | invalid | missing | cutoff."""
    if row is None:
        return "missing", False
    if (row.get("stop_reason") or "") in CUTOFF_STOPS:
        return "cutoff", False
    if value is None:
        return "invalid", False
    if is_abstain(value):
        return ("answered", True) if cell.abstain_ok else ("abstain", False)
    return "answered", canon(value) in cell.accepted


TIE_RULE = "not_sure"      # pre-registered
FAIL_VOTES = True          # pre-registered: a failed sample is a vote (two failures out of three = an invalid answer);


def vote(values):
    """Majority over samples; a tie for the top count -> not_sure (pre-registered: a three-way split abstains);
    FAIL wins only by majority (then the cell is invalid)."""
    if not FAIL_VOTES and any(v != FAIL for v in values):
        values = [v for v in values if v != FAIL]
    c = Counter(values)
    top = max(c.values())
    winners = [v for v, n in c.items() if n == top]
    if len(winners) == 1:
        return winners[0]
    return next(v for v in values if c[v] == top) if TIE_RULE == "first_sample" else NS


def score_cells(cells, preds, n_samples):
    """preds: {(item_id, round): {sample: row}}. Per cell: mean / majority / pass_all / agree and status shares."""
    out = {}
    for c in cells:
        got = preds.get((c.item_id, c.round), {})
        ns = max(n_samples, len(got)) or 1
        sts, oks, vals = [], [], []
        for s in range(ns):
            row = got.get(s)
            v = field_value(row.get("answer") if row else None, c.field)
            st, ok = judge(v, c, row)
            sts.append(st)
            oks.append(ok)
            vals.append(canon(v) if st in ("answered", "abstain") else FAIL)
        maj = vote(vals)
        if maj == FAIL:
            mst, mok = "invalid", False
        elif is_abstain(maj):
            mst, mok = ("answered", True) if c.abstain_ok else ("abstain", False)
        else:
            mst, mok = "answered", maj in c.accepted
        out[c.cid] = {"mean": mean(oks), "majority": float(mok), "pass_all": float(all(oks)),
                      "agree": float(len(set(vals)) == 1 and vals[0] != FAIL) if ns > 1 else None,
                      "answered": mean(st == "answered" for st in sts),
                      "correct_answered": mean(st == "answered" and ok for st, ok in zip(sts, oks)),
                      "abstain": mean(st == "abstain" for st in sts), "invalid": mean(st == "invalid" for st in sts),
                      "missing": mean(st == "missing" for st in sts), "cutoff": mean(st == "cutoff" for st in sts),
                      "values": vals, "majority_value": maj, "oks": oks, "statuses": sts}
    return out


class Predictions:
    """Every run's rows grouped by (config label, experiment, condition, variant) -> {(item_id, round): {sample: row}}."""

    def __init__(self, runs):
        self.groups = defaultdict(lambda: defaultdict(dict))
        self.runs = runs
        self.labels = []
        self.records = {}
        self.stops = defaultdict(Counter)
        for run in runs:
            if run.label not in self.labels:
                self.labels.append(run.label)
            self.records.setdefault(run.label, run.record)
            for r in run.rows:
                fam = Q_ALIAS.get(r.get("family"), r.get("family"))
                ctx, rnd = parse_condition(r.get("condition"))
                key = (run.label, r.get("experiment"), ctx, r.get("variant", "main"))
                self.groups[key][(r["item_id"], rnd)][int(r.get("sample") or 0)] = {**r, "family": fam}
                self.stops[(run.label, r.get("experiment"))][r.get("stop_reason")] += 1

    def get(self, label, experiment, condition, variant="main"):
        return self.groups.get((label, experiment, condition, variant))

    def conditions(self, label, experiment, variant="main"):
        return sorted({k[2] for k in self.groups if k[0] == label and k[1] == experiment and k[3] == variant})

    def variants(self, experiment):
        return sorted({k[3] for k in self.groups if k[1] == experiment})


# ── metric blocks ─────────────────────────────────────────────────────────────
BOOT_CHECK = True          # --no-bootstrap turns the bootstrap check off (quick development runs only)
# --balanced-all: every
# accuracy the scorer reports -- "overall" blocks, paired differences (Holm list, exploratory), rank intervals, pair-level
# and group scores, robustness arms, note and link diagnostics -- is the mean over the key's classes of the per-class
# mean (balanced accuracy); pair / group units are classed by their cells' keys. Off by default: the frozen plan's
# scoring is unchanged. Rates that are not accuracies (coverage, abstention, flip and change rates, shares of answers,
# kappa, F1) are unchanged.
BALANCED_ALL = False
MAX_STRATA_CI = 30         # more classes than this (e.g. exact sets of photographs): balanced value without an interval
BAL_NAMES = {"material accuracy (15 options)": "material balanced accuracy (15 options)",
             "material type accuracy": "material type balanced accuracy",
             "pair-level strict accuracy": "pair-level balanced accuracy",
             "recall material type from own notes (M_note, every round)":
                 "balanced recall of material type from own notes (M_note, every round)",
             "accuracy": "balanced accuracy"}


def hname(name):
    """A headline's name in the balanced mode (the frozen names otherwise)."""
    return BAL_NAMES.get(name, name) if BALANCED_ALL else name


def bal_mean(pairs):
    """Mean over classes of the per-class mean of (value, class) pairs."""
    by = defaultdict(list)
    for x, g in pairs:
        if x is not None:
            by[str(g)].append(x)
    return mean(mean(v) for v in by.values()) if by else None


def acc_value(cells, sc, key="mean"):
    """Point value of a per-cell score: plain mean, or (BALANCED_ALL) balanced over the cells' key classes."""
    pairs = [(sc[c.cid][key], c.gold) for c in cells if c.cid in sc and sc[c.cid][key] is not None]
    if not pairs:
        return None
    return bal_mean(pairs) if BALANCED_ALL else mean(x for x, _ in pairs)


def summ(values, classes, clusters, boot=True):
    """summarize_proportion of per-unit scores, or (BALANCED_ALL) summarize_stratified over the units' classes."""
    if not len(values):
        return None
    if BALANCED_ALL:
        classes = [str(g) for g in classes]
        if len(set(classes)) > MAX_STRATA_CI:
            return {"value": bal_mean(zip(values, classes)), "n": len(values), "clusters": len(set(clusters)),
                    "strata": len(set(classes)), "ci": None, "method": "balanced (too many classes for an interval)"}
        return S.summarize_stratified(list(values), classes, list(clusters), bootstrap=boot and BOOT_CHECK)
    return S.summarize_proportion(list(values), list(clusters), bootstrap=boot and BOOT_CHECK)


def unit_class(cs):
    """Class of a pair / group unit from its cells' keys (balanced mode): field=key over the cells, sorted."""
    return "|".join(sorted({f"{c.field}={c.gold}" if c.field not in ("answer", "group") else str(c.gold) for c in cs}))


def _stratified(cells, sc, key, boot):
    keep = [c for c in cells if c.cid in sc and sc[c.cid][key] is not None]
    if not keep:
        return None
    golds = [str(c.gold) for c in keep]
    if len(set(golds)) > MAX_STRATA_CI:
        return {"value": bal_mean((sc[c.cid][key], g) for c, g in zip(keep, golds)), "n": len(keep),
                "clusters": len({c.building for c in keep}), "strata": len(set(golds)), "ci": None,
                "method": "balanced (too many classes for an interval)"}
    return S.summarize_stratified([sc[c.cid][key] for c in keep], golds, [c.building for c in keep],
                                  bootstrap=boot and BOOT_CHECK)


def prop(cells, sc, key="mean", boot=True):
    """Proportion of a per-cell score over cells (clusters = buildings); balanced over the key's classes in the
    balanced mode."""
    if BALANCED_ALL:
        return _stratified(cells, sc, key, boot)
    vals = [sc[c.cid][key] for c in cells if c.cid in sc and sc[c.cid][key] is not None]
    cl = [c.building for c in cells if c.cid in sc and sc[c.cid][key] is not None]
    return S.summarize_proportion(vals, cl, bootstrap=boot and BOOT_CHECK) if vals else None


def balanced(cells, sc, key="mean", boot=True):
    keep = [c for c in cells if c.cid in sc]
    if not keep:
        return None
    if BALANCED_ALL:
        return _stratified(keep, sc, key, boot)
    return S.summarize_stratified([sc[c.cid][key] for c in keep], [str(c.gold) for c in keep],
                                  [c.building for c in keep], bootstrap=boot and BOOT_CHECK)


def answered_acc(cells, sc):
    """Accuracy on answered cells: pooled (correct and answered) / answered, per-cluster counts in the hierarchical model."""
    k, n = defaultdict(float), defaultdict(float)
    for c in cells:
        if c.cid in sc:
            k[c.building] += sc[c.cid]["correct_answered"]
            n[c.building] += sc[c.cid]["answered"]
    tot = sum(n.values())
    if tot <= 0:
        return None
    cl = sorted(n, key=str)
    m = S.proportion([k[b] for b in cl], [n[b] for b in cl])
    return {"value": sum(k.values()) / tot, "n_answered": tot, "clusters": len([b for b in cl if n[b] > 0]),
            "ci": m["ci"], "method": m["method"]}


def acc_block(cells, sc, bal=False, three=False, boot=True):
    """The three numbers of every experiment (coverage, accuracy on answered, overall), rates, and the 3-sample extras."""
    cells = [c for c in cells if c.cid in sc]
    if not cells:
        return None
    out = {"cells": len(cells), "items": len({c.item_id for c in cells}), "clusters": len({c.building for c in cells}),
           "walks": len({c.walk for c in cells if c.walk}),
           "overall": prop(cells, sc, "mean", boot), "answered_acc": answered_acc(cells, sc),
           "coverage": mean(sc[c.cid]["answered"] for c in cells),
           **{f"{k}_rate": mean(sc[c.cid][k] for c in cells) for k in ("abstain", "invalid", "missing", "cutoff")}}
    if BALANCED_ALL:
        out["balanced"] = out["overall"]
        out["overall_plain_value"] = mean(sc[c.cid]["mean"] for c in cells if sc[c.cid]["mean"] is not None)
    elif bal:
        out["balanced"] = balanced(cells, sc, "mean", boot)
    if three:
        out["majority"] = prop(cells, sc, "majority", boot)
        if bal and not BALANCED_ALL:
            out["majority_balanced"] = balanced(cells, sc, "majority", boot)
        out["pass_all"] = prop(cells, sc, "pass_all", boot)
        out["agreement"] = mean(sc[c.cid]["agree"] for c in cells)
    return out


def shortcut(cells, guess, bal=True):
    """A rule's accuracy (and balanced accuracy) on the same cells: guess(cell) -> value."""
    if not cells:
        return None
    ok = [float(canon(guess(c)) in c.accepted) for c in cells]
    out = {"acc": mean(ok)}
    if bal or BALANCED_ALL:
        by = defaultdict(list)
        for c, o in zip(cells, ok):
            by[str(c.gold)].append(o)
        out["balanced"] = mean(mean(v) for v in by.values())
    if BALANCED_ALL:                      # the rule's score is its balanced accuracy; the plain one kept for audit
        out["acc_plain"], out["acc"] = out["acc"], out["balanced"]
    return out


def majority_baseline(cells):
    if not cells:
        return None
    top = Counter(str(c.gold) for c in cells).most_common(1)[0][0]
    return {"value": top, **shortcut(cells, lambda c: next(iter(c.accepted)) if str(c.gold) == top else "__other__")}


def chance_frequency(cells, draws=1000, seed=S.SEED):
    """Frequency guessing (1,000 draws, fixed seed): a random key value in the key's proportions."""
    if not cells:
        return None
    rng = np.random.default_rng(seed)
    golds = [str(c.gold) for c in cells]
    labels, counts = np.unique(golds, return_counts=True)
    p = counts / counts.sum()
    g = np.array([list(labels).index(x) for x in golds])
    accs, bals = [], []
    for _ in range(draws):
        guess = rng.choice(len(labels), size=len(g), p=p)
        ok = guess == g
        accs.append(ok.mean())
        bals.append(np.mean([ok[g == j].mean() for j in range(len(labels))]))
    if BALANCED_ALL:
        return {"acc": float(np.mean(bals)), "acc_plain": float(np.mean(accs)), "balanced": float(np.mean(bals)),
                "draws": draws}
    return {"acc": float(np.mean(accs)), "balanced": float(np.mean(bals)), "draws": draws}


def kappa_qw(gold, pred, bands):
    """Quadratic-weighted kappa; a prediction outside the bands (abstention, invalid, missing) is an extra category at
    the maximal weight 1 from every band (counted as wrong without favouring any band). None if undefined."""
    k = len(bands)
    idx = {b: i for i, b in enumerate(bands)}
    O = np.zeros((k, k + 1))
    for g, p in zip(gold, pred):
        if g in idx:
            O[idx[g], idx.get(p, k)] += 1
    n = O.sum()
    if n == 0:
        return None
    W = np.ones((k, k + 1))
    i, j = np.arange(k)[:, None], np.arange(k)[None, :]
    W[:, :k] = ((i - j) ** 2) / float((k - 1) ** 2)
    E = np.outer(O.sum(1), O.sum(0)) / n
    den = (W * E).sum()
    return None if den == 0 else float(1 - (W * O).sum() / den)


def kappa_block(cells, sc, bands, key="mean"):
    """Kappa (non-answers as maximally wrong), kappa on answered cells, off-by-one and two-off among answered,
    confusion; with several samples the kappa is the mean over sample indices (majority: on the voted answers)."""
    cells = [c for c in cells if c.cid in sc]
    if not cells:
        return None
    gold = [c.gold for c in cells]
    nsamp = max(len(sc[c.cid]["values"]) for c in cells)
    preds_by_s = [[(sc[c.cid]["values"][s] if s < len(sc[c.cid]["values"]) else FAIL) for c in cells] for s in range(nsamp)]
    kap = mean(kappa_qw(gold, p, bands) for p in preds_by_s)
    ans = [(g, p) for g, p in zip(gold, preds_by_s[0]) if p in bands]
    kap_ans = kappa_qw([g for g, _ in ans], [p for _, p in ans], bands) if ans else None
    pos = {b: i for i, b in enumerate(bands)}
    dist = [abs(pos[g] - pos[p]) for g, p in ans if g in pos]
    conf = {g: dict(Counter(p if p in bands else "no answer" for gg, p in zip(gold, preds_by_s[0]) if gg == g)) for g in bands}
    out = {"kappa": kap, "kappa_answered": kap_ans, "off_by_one": mean(d == 1 for d in dist), "two_off": mean(d == 2 for d in dist),
           "confusion_sample0": conf}
    if len(cells) > 5:
        rs = S.Resampler([c.building for c in cells])
        g_arr = np.array(gold, dtype=object)
        p_arr = np.array(preds_by_s[0], dtype=object)
        dist_ = rs.distribution(lambda ix: kappa_qw(list(g_arr[ix]), list(p_arr[ix]), bands))
        out["kappa_boot_ci"] = S.percentile_ci(dist_)
        out["kappa_note"] = "interval: cluster bootstrap of sample 0's kappa"
    if key == "majority":
        out["kappa_majority"] = kappa_qw(gold, [sc[c.cid]["majority_value"] for c in cells], bands)
    return out


def subset(cells, **conds):
    out = cells
    for k, v in conds.items():
        out = [c for c in out if (v(c.tags.get(k)) if callable(v) else c.tags.get(k) == v)]
    return out


def by_field(cells, field):
    return [c for c in cells if c.field == field]


# ── paired comparisons, ranks, Holm ───────────────────────────────────────────
def paired(cells, sc_a, sc_b, key="mean", strata=False):
    common = [c for c in cells if c.cid in sc_a and c.cid in sc_b]
    if not common:
        return None
    strata = strata or BALANCED_ALL
    d = S.summarize_paired([sc_a[c.cid][key] for c in common], [sc_b[c.cid][key] for c in common],
                           [c.building for c in common], strata=[str(c.gold) for c in common] if strata else None,
                           bootstrap=BOOT_CHECK)
    if d is not None:
        d["walks"] = len({c.walk for c in common if c.walk})
    return d


def rank_block(cells, scores_by_label, key="mean", strata=False):
    """Rank intervals over configurations scored on the same cells (joint cluster bootstrap)."""
    labels = [l for l, sc in scores_by_label.items() if sc]
    common = [c for c in cells if all(c.cid in scores_by_label[l] for l in labels)]
    if len(labels) < 2 or not common:
        return None
    strata = strata or BALANCED_ALL
    rs = S.Resampler([c.building for c in common])
    gold = np.array([str(c.gold) for c in common])
    levels = sorted(set(gold))
    dists = {}
    for l in labels:
        v = np.array([scores_by_label[l][c.cid][key] for c in common], float)
        if strata:
            def stat(ix, v=v):
                parts = [v[ix][gold[ix] == g] for g in levels]
                if BALANCED_ALL:      # many classes (15 materials): a resample's missing classes are left out of it
                    parts = [p for p in parts if p.size]
                    return float(np.mean([p.mean() for p in parts])) if parts else float("nan")
                return float(np.mean([p.mean() for p in parts])) if all(p.size for p in parts) else float("nan")
        else:
            def stat(ix, v=v):
                return float(v[ix].mean())
        dists[l] = np.array([stat(ix) for ix in rs.samples])
    ok = np.all(np.isfinite(np.vstack(list(dists.values()))), axis=0)
    return {"cells": len(common), "clusters": len({c.building for c in common}), "walks": len({c.walk for c in common if c.walk}),
            "ranks": S.rank_intervals({l: d[ok] for l, d in dists.items()})}


# ── the scorer ────────────────────────────────────────────────────────────────
class Scorer:
    def __init__(self, keys, preds, reference=None):
        self.k, self.p, self.reference = keys, preds, reference
        self.res = {"notes": list(keys.notes) + ([f"Stage 1 thermal mass and heat-capacity estimate: points keyed "
                                                    f"{sorted(S1_THERMAL_EXCLUDE)} left out (BM_S1_THERMAL_EXCLUDE)"]
                                                   if S1_THERMAL_EXCLUDE else []),
                    "split": keys.split, "experiments": {}, "comparisons": [],
                    "exploratory": [], "ranks": {}, "robustness": {}, "cutoff_rates": {}}
        self.cache = {}
        self.s2_scores, self.q_scores, self.heads = {}, {}, {}

    def scores(self, label, experiment, condition, cells, variant="main"):
        g = self.p.get(label, experiment, condition, variant)
        if not g:
            return None
        n = max((len(v) for v in g.values()), default=1)
        return score_cells(cells, g, n)

    def headline(self, experiment, name, cells, scores_by_label, key="mean", strata=False):
        """Register a pre-specified headline (Holm list: every configuration vs the reference; rank intervals)."""
        name = hname(name)
        self.heads[f"{experiment}: {name}"] = (cells, scores_by_label, key, strata)
        self.res["ranks"][f"{experiment}: {name}"] = rank_block(cells, scores_by_label, key, strata)
        ref = self.reference if self.reference in scores_by_label else None
        if ref is None:
            return
        for l, sc in scores_by_label.items():
            if l == ref or not sc:
                continue
            d = paired(cells, sc, scores_by_label[ref], key, strata)
            if d:
                self.res["comparisons"].append({"experiment": experiment, "metric": name, "a": l, "b": ref, **d})

    def exploratory(self, name, d):
        if d:
            self.res["exploratory"].append({"name": name, **d})

    # Stage 1 ───────────────────────────────────────────────────────────────
    def stage1(self):
        for exp in ("S1-A", "S1-A2", "S1-P", "S1-P2"):
            cond = exp.split("-")[1]
            # two-photo experiments: the cells are the data's two-photo points (s1_cells), so the baselines and every
            # configuration are scored on the same cells and a point a configuration left missing counts as wrong
            cells = s1_cells(self.k, exp)
            res, heads = {}, defaultdict(dict)
            for label in self.p.labels:
                sc = self.scores(label, exp, cond, cells)
                if sc is None:
                    continue
                r = self.stage1_config(exp, label, cells, sc)
                res[label] = r
                for f in ("material", "reflectance", "thermal_mass", "porosity"):
                    heads[f][label] = sc
            if not res:
                continue
            self.res["experiments"][exp] = {"configs": res, "baselines": self.stage1_baselines(exp, cells),
                                            "points": len({c.item_id for c in cells}),
                                            "buildings": len({c.building for c in cells})}
            if exp in ("S1-A", "S1-P"):
                if exp == "S1-A":
                    self.headline(exp, "material accuracy (15 options)", by_field(cells, "material"), heads["material"])
                    self.headline(exp, "reflectance balanced accuracy", by_field(cells, "reflectance"), heads["reflectance"], strata=True)
                else:
                    cc = [c for c in by_field(cells, "thermal_mass") if c.tags.get("clear_cut")]
                    self.headline(exp, "thermal band balanced accuracy (clear-cut)", cc, heads["thermal_mass"], strata=True)
                    self.headline(exp, "porosity balanced accuracy (clear-cut)",
                                  [c for c in by_field(cells, "porosity") if c.tags.get("clear_cut")], heads["porosity"], strata=True)
        self.stage1_links()

    def stage1_config(self, exp, label, cells, sc):
        r = {}
        if exp in ("S1-A", "S1-A2"):
            mat = by_field(cells, "material")
            r["material"] = acc_block(mat, sc, bal=True)
            r["material_per_class"] = {g: mean(sc[c.cid]["mean"] for c in mat if c.gold == g) for g in sorted({c.gold for c in mat})}
            lp = by_field(s1_cells(self.k, exp, "laminate_plastic", {c.item_id for c in mat}), "material")
            sc_lp = self._rejudge(sc, lp, {"laminate": C.S1_LAMINATE_PLASTIC, "plastic": C.S1_LAMINATE_PLASTIC}, "material")
            r["material_laminate_plastic_merged"] = acc_block(lp, sc_lp, bal=True)
            orig = by_field(s1_cells(self.k, exp, "original", {c.item_id for c in cells}), "material")
            r["material_original_key"] = acc_block(orig, self._rejudge(sc, orig, None, "material"), bal=True)
            for flag in (True, False):
                r[f"material_eyes_off_{flag}"] = acc_block(subset(mat, eyes_off=flag), sc, bal=True)
            for src in ("stage1", "level2_surface", "level2_boundary"):
                r[f"material_source_{src}"] = acc_block(subset(mat, source=src), sc)
            ref = by_field(cells, "reflectance")
            r["reflectance"] = acc_block(ref, sc, bal=True)
            r["reflective_recall"] = prop([c for c in ref if c.gold == "reflective"], sc)
            r["non_reflective_recall"] = prop([c for c in ref if c.gold == "non_reflective"], sc)
            for flag in (True, False):
                r[f"reflectance_eyes_off_{flag}"] = acc_block(subset(ref, eyes_off=flag), sc, bal=True)
            r["confusion_material"] = {g: dict(Counter(sc[c.cid]["values"][0] if sc[c.cid]["values"][0] != FAIL else "no answer"
                                                       for c in mat if c.gold == g)) for g in sorted({c.gold for c in mat})}
        else:
            tm = by_field(cells, "thermal_mass")
            cc = [c for c in tm if c.tags.get("clear_cut")]
            r["thermal_clear_cut"] = acc_block(cc, sc, bal=True)
            r["thermal_clear_cut_kappa"] = kappa_block(cc, sc, THERMAL)
            r["thermal_all"] = acc_block(tm, sc)
            r["thermal_borderline"] = acc_block([c for c in tm if not c.tags.get("clear_cut")], sc)
            po = by_field(cells, "porosity")
            pc = [c for c in po if c.tags.get("clear_cut")]
            r["porosity_clear_cut"] = acc_block(pc, sc, bal=True)
            r["porosity_clear_cut_kappa"] = kappa_block(pc, sc, POROSITY)
            r["porosity_all"] = acc_block(po, sc, bal=True)
            r["heat_capacity_estimate"] = self.hce(by_field(cells, "heat_capacity_estimate"), sc, tm)
            # definition-following vs prior: brick (medium by the definition), glass and metal (high)
            for mat in ("brick", "glass", "metal"):
                sub = [c for c in tm if c.tags.get("material") == mat]
                r[f"thermal_{mat}"] = {**(acc_block(sub, sc) or {}), "answers": dict(Counter(
                    sc[c.cid]["values"][0] if sc[c.cid]["values"][0] != FAIL else "no answer" for c in sub))} if sub else None
            orig = s1_cells(self.k, exp, "original", {c.item_id for c in cells})
            sco = self._rejudge(sc, orig, None, None)
            r["thermal_original_key"] = acc_block(by_field(orig, "thermal_mass"), sco, bal=True)
            r["porosity_original_key"] = acc_block(by_field(orig, "porosity"), sco, bal=True)
            for flag in (True, False):
                r[f"thermal_clear_cut_eyes_off_{flag}"] = acc_block(subset(cc, eyes_off=flag), sc, bal=True)
        return r

    def _rejudge(self, sc, cells, mapping, field):
        """Scores of the same answers against other cells (another key), mapping answer values first."""
        out = {}
        for c in cells:
            src = sc.get(c.cid)
            if src is None:
                continue
            oks, sts = [], []
            for v, st in zip(src["values"], src["statuses"]):
                if st != "answered":
                    oks.append(False)
                    sts.append(st)
                    continue
                v2 = mapping.get(v, v) if mapping else v
                oks.append(canon(v2) in c.accepted)
                sts.append(st)
            vals = [(mapping.get(v, v) if mapping and v != FAIL else v) for v in src["values"]]
            maj = vote(vals)
            out[c.cid] = {**src, "mean": mean(oks), "oks": oks, "values": vals,
                          "correct_answered": mean(st == "answered" and ok for st, ok in zip(sts, oks)),
                          "majority": float(maj not in (FAIL, NS) and canon(maj) in c.accepted), "majority_value": maj,
                          "pass_all": float(all(oks))}
        return out

    def hce(self, cells, sc, tm_cells):
        """heat_capacity_estimate: coverage, |log10| error to the range (0 inside), share inside, Spearman with the
        catalogue value, and the model's band vs the band its own number implies."""
        if not cells:
            return None
        errs, inside, pairs, cl, icls = [], [], [], [], []
        band_of = {c.item_id: c for c in tm_cells}
        consistent = []
        n_num = 0
        for c in cells:
            s = sc.get(c.cid)
            if s is None:
                continue
            v = s["values"][0]
            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                n_num += 1
                lo, hi = c.tags["range"]
                x = max(float(v), 1e-3)
                e = 0.0 if lo <= x <= hi else min(abs(math.log10(x / lo)), abs(math.log10(x / hi)))
                errs.append(e)
                inside.append(float(lo <= x <= hi))
                cl.append(c.building)
                cv = c.tags.get("catalogue_value")
                icls.append(C.vhc_band(cv) if isinstance(cv, (int, float)) else str(c.gold))
                if c.tags.get("catalogue_value"):
                    pairs.append((x, c.tags["catalogue_value"]))
                tc = band_of.get(c.item_id)
                band = sc.get(tc.cid, {}).get("values", [None])[0] if tc else None
                if band in THERMAL:
                    consistent.append(float(C.vhc_band(x) == band))
        out = {"cells": len(cells), "numeric_share": n_num / len(cells)}
        if errs:
            from scipy.stats import spearmanr
            out.update(log10_error_median=float(np.median(errs)), log10_error_mean=float(np.mean(errs)),
                       log10_error_mean_boot_ci=S.cluster_bootstrap(errs, cl),
                       inside_range=summ(inside, icls, cl),
                       spearman_catalogue=_finite(spearmanr([a for a, _ in pairs], [b for _, b in pairs])[0]) if len(pairs) > 2 else None,
                       band_matches_own_number=mean(consistent), n_band_and_number=len(consistent))
        return out

    def stage1_baselines(self, exp, cells):
        out = {}
        for f in ("material", "reflectance", "thermal_mass", "porosity"):
            cs = by_field(cells, f)
            if f in ("thermal_mass", "porosity"):
                cs = [c for c in cs if c.tags.get("clear_cut")]
            if cs:
                out[f] = {"majority": majority_baseline(cs), "frequency": chance_frequency(cs)}
        return out

    def stage1_links(self):
        """Perception vs knowledge (S1-A material x S1-P property on the same points), S1-A2 / S1-P2 vs one photo."""
        A, P = s1_cells(self.k, "S1-A"), s1_cells(self.k, "S1-P")
        mat = {c.item_id: c for c in by_field(A, "material")}
        for label in self.p.labels:
            sa, sp = self.scores(label, "S1-A", "A", A), self.scores(label, "S1-P", "P", P)
            if sa and sp:
                block = {}
                for dim in ("thermal_mass", "porosity"):
                    cats = Counter()
                    rows_ = []
                    for c in by_field(P, dim):
                        if not c.tags.get("clear_cut") or c.item_id not in mat or c.cid not in sp:
                            continue
                        m_ok = sa[mat[c.item_id].cid]["oks"][0]
                        p_ok = sp[c.cid]["oks"][0]
                        cats[("material right" if m_ok else "material wrong") + (", property right" if p_ok else ", property wrong")] += 1
                        rows_.append((str(c.gold), m_ok, p_ok))
                    n = sum(cats.values())
                    if BALANCED_ALL and rows_:     # each key class weighs the same: shares sum to 1, property right = balanced
                        ng = Counter(g for g, _, _ in rows_)
                        w = {g: n / (len(ng) * k_) for g, k_ in ng.items()}   # counts rescaled so that sum = n
                        cats = Counter()
                        for g, m_ok, p_ok in rows_:
                            cats[("material right" if m_ok else "material wrong")
                                 + (", property right" if p_ok else ", property wrong")] += w[g]
                    mr = cats["material right, property right"] + cats["material right, property wrong"]
                    mw = n - mr
                    block[dim] = {"n": n, "shares": {k: v / n for k, v in cats.items()} if n else {},
                                  "property_acc_given_material_right": cats["material right, property right"] / mr if mr else None,
                                  "property_acc_given_material_wrong": cats["material wrong, property right"] / mw if mw else None,
                                  "knowledge_errors": cats["material right, property wrong"],
                                  "perception_errors": cats["material wrong, property wrong"] + cats["material wrong, property right"]}
                self.res["experiments"].setdefault("S1 perception vs knowledge", {})[label] = block
            for one, two, cond2 in (("S1-A", "S1-A2", "A2"), ("S1-P", "S1-P2", "P2")):
                c2 = s1_cells(self.k, two)          # the data's two-photo points (missing answers = wrong in both arms)
                s1_ = self.scores(label, one, one.split("-")[1], c2)
                s2_ = self.scores(label, two, cond2, c2)
                if not (s1_ and s2_):
                    continue
                for f in ("material", "reflectance") if one == "S1-A" else ("thermal_mass", "porosity"):
                    self.exploratory(f"{two} - {one} ({f}), {label}", paired(by_field(c2, f), s2_, s1_))

    # Stage 2 ───────────────────────────────────────────────────────────────
    def stage2(self):
        fams = [("P_surface", "S2-P", "vision"), ("P_opening", "S2-O", "vision"), ("D_same_type", "S2-D", "vision"),
                ("V_reseen", "S2-V", "vision"), ("A_exposure", "S2-A", "thinking"), ("B_passage", "S2-B", "thinking"),
                ("C_heating", "S2-C", "thinking")]
        self.s2_scores = {}
        for fam, exp, cond in fams:
            cells = s2_cells(self.k, fam)
            res = {}
            by_label = {}
            for label in self.p.labels:
                sc = self.scores(label, exp, cond, cells)
                if sc is None:
                    continue
                by_label[label] = sc
                self.s2_scores[(label, fam)] = sc
                res[label] = getattr(self, f"s2_{fam}")(label, cells, sc, exp, cond)
            if res:
                self.res["experiments"][exp] = {"configs": res, "baselines": self.s2_baselines(fam, cells)}
            if fam == "P_surface":
                self.headline(exp, "material type accuracy", by_field(cells, "reference_type"), by_label)
            elif fam == "A_exposure":
                agree = [c for c in cells if c.tags.get("geokey") == "agree"]
                self.headline(exp, "balanced accuracy on the key-agreement subset", agree, by_label, strata=True)
            elif fam == "D_same_type":
                self.headline(exp, "balanced accuracy", cells, by_label, strata=True)
        self.stage2_blind()
        self.memory()

    def s2_P_surface(self, label, cells, sc, exp, cond):
        r = {}
        for f in ("reference_type", "reference_entry", "reference_middle", "reflectance", "finish", "finish_merged"):
            r[f] = acc_block(by_field(cells, f), sc, bal=f in ("reference_type", "reflectance", "finish", "finish_merged"))
        sh = by_field(cells, "shelter")
        r["shelter_outdoor"] = acc_block([c for c in sh if c.tags.get("side") == "exterior"], sc, bal=True)
        r["shelter_indoor"] = acc_block([c for c in sh if c.tags.get("side") == "indoor"], sc, bal=True)
        ty = by_field(cells, "reference_type")
        r["type_one_view"] = acc_block([c for c in ty if c.tags.get("n_views") == 1], sc)
        r["type_two_plus_views"] = acc_block([c for c in ty if (c.tags.get("n_views") or 0) >= 2], sc)
        r["type_by_side"] = {s: acc_block([c for c in ty if c.tags.get("side") == s], sc) for s in ("indoor", "exterior")}
        r["type_by_position"] = self.positions(ty, sc)
        return r

    def positions(self, cells, sc):
        """Image-position analysis (exploratory): accuracy by the first image showing the marker, within each side."""
        out = {}
        for side in ("indoor", "exterior", None):
            for pos in ("early", "middle", "late"):
                sub = [c for c in cells if c.tags.get("position") == pos and (side is None or c.tags.get("side") == side
                                                                              or side in (c.tags.get("sides") or []))]
                if sub:
                    out[f"{side or 'all'}:{pos}"] = {"value": acc_value(sub, sc), "cells": len(sub),
                                                     "clusters": len({c.building for c in sub})}
        return out

    def s2_P_opening(self, label, cells, sc, exp, cond):
        r = {f: acc_block(by_field(cells, f), sc, bal=True) for f in ("kind", "width", "see_through", "blocking", "state")}
        # one opening score per walk: mean of its scored fields
        per = defaultdict(list)
        for c in cells:
            if c.cid in sc:
                per[(c.item_id, c.building)].append(sc[c.cid]["mean"])
        r["opening_score"] = (_with_walks(S.summarize_proportion([mean(v) for v in per.values()], [b for _, b in per]),
                                          [c.walk for c in cells]) if per else None)
        if BALANCED_ALL:
            fv = {f: (r[f] or {}).get("overall", {}) for f in ("kind", "width", "see_through", "blocking", "state")}
            fv = {f: x["value"] for f, x in fv.items() if x and x.get("value") is not None}
            r["opening_score"] = {"value": mean(fv.values()) if fv else None, "ci": None, "fields": fv,
                                  "method": "mean of the door fields' balanced accuracies"}
        r["self_contradiction"] = self.opening_contradictions(label, exp, cond)
        return r

    def opening_contradictions(self, label, exp, cond):
        g = self.p.get(label, exp, cond) or {}
        checks = Counter()
        n = 0
        for (iid, _), samples in g.items():
            if not iid.startswith("P_opening:") or not self.k.keep_building(self.k.building(iid.split(":")[1])):
                continue
            a = (samples.get(0) or {}).get("answer") or {}
            if not a:
                continue
            n += 1
            kind, st, see, width = a.get("kind"), a.get("state"), a.get("see_through"), a.get("width")
            rules = {"open_passage_with_closure_state": kind == "open_passage" and st not in (None, NS, "no_closure"),
                     "open_passage_with_pane": kind == "open_passage" and see not in (None, NS, C.OPENING_NA),
                     "open_passage_with_width_class": kind == "open_passage" and width not in (None, NS, C.OPENING_NA),
                     "no_closure_but_door_or_window": st == "no_closure" and kind in ("door", "window"),
                     "door_or_window_without_pane": kind in ("door", "window") and see == C.OPENING_NA}
            for k_, v in rules.items():
                checks[k_] += v
            checks["any"] += any(rules.values())
        return {"walks": n, **{k_: v / n for k_, v in checks.items()}} if n else None

    def s2_D_same_type(self, label, cells, sc, exp, cond):
        r = {"all": acc_block(cells, sc, bal=True), "always_different": shortcut(cells, lambda c: "different")}
        r["by_position"] = self.positions(cells, sc)
        return r

    def s2_V_reseen(self, label, cells, sc, exp, cond):
        r = {"exact_set": acc_block(by_field(cells, "images"), sc), "any_visible": acc_block(by_field(cells, "any_visible"), sc, bal=True),
             "per_image": acc_block([c for c in cells if c.field.startswith("image.")], sc, bal=True),
             "always_none": shortcut(by_field(cells, "images"), lambda c: ("none",), bal=False)}
        r["set_scores"] = self.set_scores(label, exp, cond, by_field(cells, "images"), "images", "none")
        for kn in ("vgeo",):
            other = s2_cells(self.k, "V_reseen", kn)
            if other:
                sco = self.scores(label, exp, cond, other)
                r[f"exact_set_{kn}_key"] = acc_block(by_field(other, "images"), sco)
                r[f"set_scores_{kn}_key"] = self.set_scores(label, exp, cond, by_field(other, "images"), "images", "none")
        return r

    def set_scores(self, label, exp, cond, cells, field, empty):
        """Per-item precision, recall, F1 and Jaccard of a set answer (an empty true set included: listing anything
        there is penalised); abstentions and failures score 0. Means over items, cluster-bootstrap intervals."""
        g = self.p.get(label, exp, cond) or {}
        P, R, F, J, cl = [], [], [], [], []
        for c in cells:
            samples = g.get((c.item_id, c.round), {})
            truth = set(c.gold) - {empty} if isinstance(c.gold, tuple) else set()
            vals = []
            for s in range(max(len(samples), 1)):
                a = (samples.get(s) or {}).get("answer") or {}
                v = a.get(field)
                if not isinstance(v, list) or v == [NS] or (samples.get(s) or {}).get("stop_reason") in CUTOFF_STOPS:
                    vals.append((0.0, 0.0, 0.0, 0.0))
                    continue
                pred = set(v) - {empty, "nothing"}
                inter = len(pred & truth)
                p = inter / len(pred) if pred else (1.0 if not truth else 0.0)
                r_ = inter / len(truth) if truth else (1.0 if not pred else 0.0)
                f = 2 * inter / (len(pred) + len(truth)) if (pred or truth) else 1.0
                j = inter / len(pred | truth) if (pred or truth) else 1.0
                vals.append((p, r_, f, j))
            m = np.mean(vals, axis=0)
            P.append(m[0]); R.append(m[1]); F.append(m[2]); J.append(m[3]); cl.append(c.building)
        if not F:
            return None
        walks = [c.walk for c in cells]
        return {"items": len(F), "precision": mean(P), "recall": mean(R), "f1": _with_walks(S.summarize_proportion(F, cl), walks),
                "jaccard": _with_walks(S.summarize_proportion(J, cl), walks)}

    def s2_A_exposure(self, label, cells, sc, exp, cond):
        r = {"annotator_key": acc_block(cells, sc, bal=True, three=True)}
        agree = [c for c in cells if c.tags.get("geokey") == "agree"]
        r["agreement_subset"] = acc_block(agree, sc, bal=True, three=True)
        geo = s2_cells(self.k, "A_exposure", "geometry")
        if geo:
            sg = self.scores(label, exp, cond, geo)
            geo_dec = [c for c in geo if c.tags.get("geokey") in ("agree", "disagree")]
            r["geometry_key"] = acc_block(geo_dec, sg, bal=True, three=True)
        orig = s2_cells(self.k, "A_exposure", "original")
        if orig:
            r["original_key"] = acc_block(orig, self.scores(label, exp, cond, orig), bal=True, three=True)
        viol = [c for c in cells if c.tags.get("side_rule") != c.gold]
        r["side_rule_violating"] = acc_block(viol, sc, bal=True, three=True)
        r["side_rule_violating_agreement"] = acc_block([c for c in viol if c.tags.get("geokey") == "agree"], sc, bal=True)
        r["by_scenario"] = {f"{d}:{cn}:{ch}": acc_block(subset(cells, direction=d, condition=cn, channel=ch), sc, bal=True)
                            for d in ("d1", "d2") for cn in ("open", "sealed") for ch in ("sun", "rain")}
        r["by_side"] = {s: acc_block(subset(cells, side=s), sc, bal=True) for s in ("indoor", "exterior")}
        r["by_position"] = self.positions(cells, sc)
        und = s2_cells(self.k, "A_exposure", undecidable=True)
        su = self.scores(label, exp, cond, und) if und else None
        r["undecidable"] = {"cells": len(und), "not_sure_correct": _with_walks(prop(und, su), [c.walk for c in und]) if su else None,
                            "decidable_accuracy": (r["annotator_key"] or {}).get("overall")}
        r["minimal_pairs_open_sealed"] = self.minimal_pairs(cells, sc)
        r["observed_state_bias"] = self.observed_state(cells, sc, label, exp, cond)
        r["consistency"] = self.exposure_consistency(cells, sc)
        return r

    def minimal_pairs(self, cells, sc, a_cond="open", b_cond="sealed"):
        """Open vs sealed (same marker, direction and channel): both right where the key changes, flip rates."""
        by = defaultdict(dict)
        for c in cells:
            if c.cid in sc:
                by[(c.walk, c.tags.get("marker"), c.tags.get("direction"), c.tags.get("channel"))][c.tags.get("condition")] = c
        both, flip_k, flip_n = [], [], []
        for pair in by.values():
            if a_cond not in pair or b_cond not in pair:
                continue
            ca, cb = pair[a_cond], pair[b_cond]
            changes = ca.gold != cb.gold
            sa, sb = sc[ca.cid], sc[cb.cid]
            flips = mean(float(x != y) for x, y in zip(sa["values"], sb["values"]))
            (flip_k if changes else flip_n).append(flips)
            if changes:
                both.append((mean(float(x and y) for x, y in zip(sa["oks"], sb["oks"])), ca.building, f"{ca.gold}->{cb.gold}"))
        return {"pairs_key_changes": len(flip_k), "pairs_key_same": len(flip_n),
                "both_right_where_key_changes": summ([v for v, _, _ in both], [g for _, _, g in both],
                                                     [b for _, b, _ in both]) if both else None,
                "flip_rate_key_changes": mean(flip_k), "flip_rate_key_same": mean(flip_n)}

    def observed_state(self, cells, sc, label, exp, cond):
        """Observed-state bias (review gap 6): on cells whose scenario contradicts the door as photographed and whose
        key differs from the photographed condition's key, the share of answers that follow the photograph."""
        twin = {}
        for c in cells:
            twin[(c.walk, c.tags.get("marker"), c.tags.get("direction"), c.tags.get("channel"), c.tags.get("condition"))] = c
        follow, err_follow, n = [], [], 0
        for c in cells:
            svp = c.tags.get("scenario_vs_photo") or {}
            if svp.get("contradicts") is not True or c.cid not in sc:
                continue
            other = "open" if c.tags.get("condition") == "sealed" else "sealed"
            t = twin.get((c.walk, c.tags.get("marker"), c.tags.get("direction"), c.tags.get("channel"), other))
            if t is None or t.gold == c.gold:
                continue
            n += 1
            vals = sc[c.cid]["values"]
            follow.append((mean(float(v == t.gold) for v in vals), c.building))
            wrong = [v for v, ok in zip(vals, sc[c.cid]["oks"]) if not ok and v not in (FAIL,) and not is_abstain(v)]
            if wrong:
                err_follow.append(mean(float(v == t.gold) for v in wrong))
        return {"cells": n, "share_following_photo": S.summarize_proportion([v for v, _ in follow], [b for _, b in follow]) if follow else None,
                "share_of_directed_errors_following_photo": mean(err_follow)}

    def exposure_consistency(self, cells, sc):
        """Physical consistency of the model's own answers (sample-wise): rain hits but sun does not on the same ray;
        sealing adds exposure to an indoor point."""
        by_item = defaultdict(dict)
        for c in cells:
            if c.cid in sc:
                by_item[(c.item_id, c.tags.get("marker"))][c.tags.get("channel")] = sc[c.cid]["values"]
        rain_not_sun = []
        for v in by_item.values():
            if "sun" in v and "rain" in v:
                for s, r_ in zip(v["sun"], v["rain"]):
                    if s in ("hit", "not_hit") and r_ in ("hit", "not_hit"):
                        rain_not_sun.append(float(r_ == "hit" and s == "not_hit"))
        return {"rain_hit_sun_not": mean(rain_not_sun), "n": len(rain_not_sun)}

    def s2_B_passage(self, label, cells, sc, exp, cond):
        sets = by_field(cells, "passes")
        r = {"exact_set": acc_block(sets, sc, three=True),
             "channels": {ch: acc_block(by_field(cells, f"channel.{ch}"), sc, bal=True, three=True) for ch in CHANNELS},
             "set_scores": self.set_scores(label, exp, cond, sets, "passes", "nothing")}
        golds = Counter(c.gold for c in sets)
        r["exact_set_chance"] = {"uniform_over_16_sets": 1 / 16,
                                 "frequency_guessing": sum((v / len(sets)) ** 2 for v in golds.values()) if sets else None,
                                 "majority_set": golds.most_common(1)[0][1] / len(sets) if sets else None}
        if BALANCED_ALL and sets:          # balanced: frequency guessing and the majority set both score 1 / (sets in the key)
            r["exact_set_chance"].update(frequency_guessing=1 / len(golds), majority_set=1 / len(golds))
        r["sealed_clear_glass_flip"] = self.passage_flip(label, cells, sc)
        return r

    def passage_flip(self, label, cells, sc):
        """Per channel: does the model's answer change between open and sealed exactly when the key does (the sealed
        clear-glass door should change air and rain, not sunlight or daylight)?"""
        out = {}
        for ch in CHANNELS:
            by = defaultdict(dict)
            for c in by_field(cells, f"channel.{ch}"):
                if c.cid in sc:
                    by[(c.walk, c.tags.get("direction"))][c.tags.get("condition")] = c
            hits = []
            for pair in by.values():
                if "open" in pair and "sealed" in pair:
                    a, b = pair["open"], pair["sealed"]
                    key_flip = a.gold != b.gold
                    for va, vb in zip(sc[a.cid]["values"], sc[b.cid]["values"]):
                        if va in (True, False) and vb in (True, False):
                            hits.append(float((va != vb) == key_flip))
            out[ch] = {"flip_matches_key": mean(hits), "n": len(hits)}
        return out

    def s2_C_heating(self, label, cells, sc, exp, cond):
        return self.pairwise(label, cells, sc, "C_heating")

    def pairwise(self, label, cells, sc, fam):
        """Pair-level scoring over all presentations (orders x more/less): strict accuracy, order and negation
        consistency, contradiction rate, position bias; clear vs near-tie; linked to S2-P material answers."""
        r = {"items": acc_block(cells, sc, bal=True, three=True)}
        pairs = defaultdict(list)
        for c in cells:
            if c.cid in sc:
                pk = c.tags.get("pair_key") or c.tags.get("pair_id")
                pairs[pk].append(c)
        strict, cl, contra, order_c, neg_c, kinds, pcls = [], [], [], [], [], [], []
        first_share, gold_first = [], []
        for pk, cs in pairs.items():
            nsamp = max(len(sc[c.cid]["values"]) for c in cs)
            st = [all(sc[c.cid]["oks"][s] if s < len(sc[c.cid]["oks"]) else False for c in cs) for s in range(nsamp)]
            strict.append(mean(st))
            cl.append(cs[0].building)
            kinds.append(self._near_tie(cs[0]))
            pcls.append(unit_class(cs))
            for s in range(nsamp):
                claims = set()
                for c in cs:
                    v = sc[c.cid]["values"][s] if s < len(sc[c.cid]["values"]) else FAIL
                    if v in ("first", "second", "about_the_same"):
                        claims.add(self._canonical_claim(c, v))
                contra.append(float(len(claims) > 1))
            for c in cs:
                for v in sc[c.cid]["values"]:
                    if v in ("first", "second"):
                        first_share.append(float(v == "first"))
                if c.gold in ("first", "second"):
                    gold_first.append(float(c.gold == "first"))
            # order consistency: same ask, both orders; negation: same order, more vs less
            by_ask = defaultdict(dict)
            for c in cs:
                by_ask[c.tags.get("ask") or "more"][c.tags.get("order") or "original"] = c
            for ask, o in by_ask.items():
                if "original" in o and "swapped" in o:
                    for va, vb in zip(sc[o["original"].cid]["values"], sc[o["swapped"].cid]["values"]):
                        if va in FLIP and vb in FLIP:
                            order_c.append(float(FLIP[vb] == va))
            for order in ("original", "swapped"):
                m, l = by_ask.get("more", {}).get(order), by_ask.get("less", {}).get(order)
                if m and l:
                    for va, vb in zip(sc[m.cid]["values"], sc[l.cid]["values"]):
                        if va in FLIP and vb in FLIP:
                            neg_c.append(float(FLIP[vb] == va))
        r["pairs"] = len(strict)
        r["pair_strict"] = _with_walks(summ(strict, pcls, cl), [cs[0].walk for cs in pairs.values()]) if strict else None
        pw = [cs[0].walk for cs in pairs.values()]
        r["pair_strict_clear"] = _with_walks(summ([v for v, k in zip(strict, kinds) if not k],
                                                  [g for g, k in zip(pcls, kinds) if not k],
                                                  [b for b, k in zip(cl, kinds) if not k]),
                                             [w for w, k in zip(pw, kinds) if not k]) if any(not k for k in kinds) else None
        r["pair_strict_near_tie"] = _with_walks(summ([v for v, k in zip(strict, kinds) if k],
                                                     [g for g, k in zip(pcls, kinds) if k],
                                                     [b for b, k in zip(cl, kinds) if k]),
                                                [w for w, k in zip(pw, kinds) if k]) if any(kinds) else None
        r["order_consistency"] = mean(order_c)
        r["negation_consistency"] = mean(neg_c)
        r["contradiction_rate"] = mean(contra)
        r["position_bias_first"] = (mean(first_share) - mean(gold_first)) if first_share and gold_first else None
        r["items_clear"] = acc_block([c for c in cells if not self._near_tie(c)], sc, bal=True)
        r["items_near_tie"] = acc_block([c for c in cells if self._near_tie(c)], sc)
        r["by_side_or_position"] = self.positions(cells, sc)
        r["perception_vs_physics"] = self.link_materials(label, cells, sc, fam)
        return r

    @staticmethod
    def _near_tie(c):
        return bool(c.tags.get("near_tie")) or c.tags.get("kind") == "near_tie" or c.tags.get("relation") == "overlap"

    @staticmethod
    def _canonical_claim(c, v):
        """A presentation's answer as a claim about the two markers: 'm<x> higher' / 'same' (higher = the asked
        direction resolved: 'less' answers are negated)."""
        if v == "about_the_same":
            return "same"
        ms = c.tags.get("markers") or []
        if len(ms) != 2:
            return v
        chosen = ms[0] if v == "first" else ms[1]
        other = ms[1] if v == "first" else ms[0]
        return f"m{chosen}>" if (c.tags.get("ask") or "more") == "more" else f"m{other}>"

    def link_materials(self, label, cells, sc, fam):
        """Perception vs physics: the same model's S2-P material type for both markers right (then an error is a
        physics error) or not (perception error)."""
        sp = self.s2_scores.get((label, "P_surface"))
        if sp is None:
            return None
        ok_type = {}
        for cid, s in sp.items():
            if cid[1] == "reference_type":
                eid, n = cid[0].split(":")[1], int(cid[0].split(":")[2])
                ok_type[(eid, n)] = s["oks"][0]
        both_right, other = [], []
        for c in cells:
            if c.cid not in sc:
                continue
            ms = c.tags.get("markers") or []
            known = [ok_type.get((c.walk, n)) for n in ms]
            if len(ms) != 2 or None in known:
                continue
            (both_right if all(known) else other).append((sc[c.cid]["mean"], c.gold))
        acc = bal_mean if BALANCED_ALL else (lambda xs: mean(x for x, _ in xs))
        return {"acc_when_both_types_right": acc(both_right), "n_both_right": len(both_right),
                "acc_when_a_type_wrong": acc(other), "n_type_wrong": len(other),
                "physics_error_share": (1 - acc(both_right)) * len(both_right) / max(1, len(both_right) + len(other)) if both_right else None}

    def s2_baselines(self, fam, cells):
        out = {}
        fields = sorted({c.field for c in cells})
        for f in fields:
            cs = by_field(cells, f)
            out[f] = {"majority": majority_baseline(cs), "frequency": chance_frequency(cs)}
        if fam == "A_exposure":
            agree = [c for c in cells if c.tags.get("geokey") == "agree"]
            viol = [c for c in cells if c.tags.get("side_rule") != c.gold]
            for name, cs in (("annotator_key", cells), ("agreement_subset", agree), ("side_rule_violating", viol)):
                out[name] = {"always_hit": shortcut(cs, lambda c: "hit"), "always_not_hit": shortcut(cs, lambda c: "not_hit"),
                             "side_rule": shortcut(cs, lambda c: c.tags.get("side_rule"))}
            out["by_side_side_rule"] = {s: shortcut(subset(cells, side=s), lambda c: c.tags.get("side_rule")) for s in ("indoor", "exterior")}
        if fam == "D_same_type":
            out["side_note"] = "every S2-D pair has one indoor and one outdoor marker: the side shortcut is always_different"
            out["always_different"] = shortcut(cells, lambda c: "different")
        if fam == "C_heating":
            # side shortcuts (one indoor, one outdoor marker per pair): the indoor (or the outdoor) marker heats more
            def side_guess(c, heats_more):
                sides = c.tags.get("sides") or [None, None]
                if c.tags.get("ask") == "less":
                    heats_more = "exterior" if heats_more == "indoor" else "indoor"
                return "first" if sides[0] == heats_more else "second"
            out["side_rule_indoor_heats_more"] = shortcut(cells, lambda c: side_guess(c, "indoor"))
            out["side_rule_outdoor_heats_more"] = shortcut(cells, lambda c: side_guess(c, "exterior"))
        return out

    def stage2_blind(self):
        """S2-X: the text-only ceiling per question type (forced choice), with chance and majority; each configuration's
        gain of the photo condition over it (same cells)."""
        res = {}
        for fam, cond_main in (("P_surface", "vision"), ("P_opening", "vision"), ("D_same_type", "vision"),
                               ("V_reseen", "vision"), ("A_exposure", "thinking"), ("B_passage", "thinking"),
                               ("C_heating", "thinking")):
            cells = s2_cells(self.k, fam)
            if fam == "P_surface":
                cells = [c for c in cells if c.field in ("reference_type", "reflectance", "shelter")]
            if fam == "V_reseen":
                cells = [c for c in cells if c.field in ("images", "any_visible")]
            if fam == "B_passage":
                cells = [c for c in cells if c.field.startswith("channel.") or c.field == "passes"]
            for label in self.p.labels:
                sb = self.scores(label, "S2-X", "blind", cells)
                if sb is None:
                    continue
                sm = self.scores(label, EXPERIMENT_OF_FAMILY[fam], cond_main, cells)
                block = {}
                for f in sorted({c.field for c in cells}):
                    cs = by_field(cells, f)
                    opts = len({c.gold for c in cs})
                    block[f] = {"text_only": acc_block(cs, sb, bal=True), "chance_uniform": 1 / max(opts, 2) if f not in ("passes",) else 1 / 16,
                                "majority": majority_baseline(cs),
                                "photo_gain": paired(cs, sm, sb) if sm else None}
                res.setdefault(fam, {})[label] = block
        if res:
            self.res["experiments"]["S2-X"] = res

    # memory ────────────────────────────────────────────────────────────────
    def memory(self):
        res = {}
        ladder = (("M_oracle", "M_note", "cost of writing own notes"), ("M_oracle", "M_oracle_plain", "cost of the catalogue format"),
                  ("M_full", "M_note", "cost of compressing photos into text"), ("M_note", "M_current_photo_only", "benefit of notes"),
                  ("M_note", "M_notes_only", "value of the current photo"), ("M_full_shuffled", "M_full", "invariance (should be 0)"))
        for exp, sub in (("S2-M", "guided notes"), ("S2-F", "free notes")):
            for fam in ("M_recall", "M_applyA", "M_applyD"):
                base = s2_cells(self.k, fam)
                head_cells, head_scores = {}, {}
                for label in self.p.labels:
                    conds = set(self.p.conditions(label, exp)) | {c for v in ("memory:current_photo_only", "memory:notes_only",
                                                                              "memory:invariance")
                                                                   for c in self.p.conditions(label, exp, v)}
                    if not conds:
                        continue
                    block, scs = {}, {}
                    for ctx in ("M_blind", "M0", "M_full", "M_note", "M_oracle_plain", "M_oracle", "M_current_photo_only",
                                "M_notes_only", "M_full_shuffled"):
                        variant = {"M_current_photo_only": "memory:current_photo_only", "M_notes_only": "memory:notes_only",
                                   "M_full_shuffled": "memory:invariance"}.get(ctx, "main")
                        g = self.p.get(label, exp, ctx, variant)
                        if not g:
                            continue
                        rounds = sorted({rnd for (_, rnd) in g})
                        cells = [Cell(c.item_id, c.field, c.building, c.walk, c.gold, c.accepted, c.abstain_ok,
                                      {**c.tags, "round": rnd, "lag": (rnd - c.tags["last_seen"]) if rnd is not None and c.tags.get("last_seen") is not None else None},
                                      round_=rnd)
                                 for c in base for rnd in rounds if (c.item_id, rnd) in g]
                        sc = score_cells(cells, g, 1)
                        scs[ctx] = (cells, sc)
                        if fam == "M_recall":
                            block[ctx] = {f: acc_block(by_field(cells, f), sc) for f in ("reference_type", "reference_entry", "reflectance")}
                        elif fam == "M_applyA":
                            side_cells = [c for c in cells if c.tags.get("direction") == "d2"]
                            block[ctx] = {"all": acc_block(cells, sc, bal=True), "sideways": acc_block(side_cells, sc, bal=True),
                                          "always_not_hit": shortcut(cells, lambda c: "not_hit")}
                        else:
                            block[ctx] = {"all": acc_block(cells, sc, bal=True)}
                        if ctx == "M_blind":
                            block["M_blind_not_sure_rate"] = mean(sc[c.cid]["abstain"] for c in cells)
                    gaps = {}
                    for a, b_, name in ladder:
                        if a in scs and b_ in scs:
                            ca, sa = scs[a]
                            cb, sb = scs[b_]
                            common = {c.cid for c in cb}
                            cs = [c for c in ca if c.cid in common]
                            fields = ("reference_type", "reflectance") if fam == "M_recall" else (None,)
                            for f in fields:
                                sub_ = [c for c in cs if f is None or c.field == f]
                                d = paired(sub_, sa, sb)
                                if d:
                                    gaps[f"{a} - {b_} ({name}){'' if f is None else ', ' + f}"] = d
                    if "M_oracle" in scs:
                        cs, s_ = scs["M_oracle"]
                        keyf = "reference_type" if fam == "M_recall" else None
                        v = prop([c for c in cs if keyf is None or c.field == keyf], s_)
                        gaps["100% - M_oracle (reasoning ceiling gap)"] = {"diff": 1 - v["value"]} if v else None
                    if fam == "M_recall" and "M_full" in scs and "M_note" in scs:
                        gaps["MemEye prediction: (M_full - M_note) reflectance minus type"] = self.memeye(scs)
                    block["ladder"] = gaps
                    if "M_note" in scs:
                        block["decay_model"] = decay_model(*scs["M_note"])
                    res.setdefault(f"{exp} {sub}", {}).setdefault(fam, {})[label] = block
                    if exp == "S2-M" and fam == "M_recall" and "M_note" in scs:
                        cs, sc_ = scs["M_note"]
                        for c in cs:
                            if c.field == "reference_type":
                                head_cells[c.cid] = c
                        head_scores[label] = sc_
                if head_scores:
                    self.headline("S2-M", "recall material type from own notes (M_note, every round)",
                                  list(head_cells.values()), head_scores)
        self.res["experiments"]["memory"] = res
        self.note_audit()

    def memeye(self, scs):
        """(M_full - M_note) on reflectance minus on type, same cells; cluster bootstrap interval."""
        cf, sf = scs["M_full"]
        cn, sn = scs["M_note"]
        common = {c.cid for c in cn}
        diffs = defaultdict(list)
        for c in cf:
            if c.cid in common and c.field in ("reflectance", "reference_type"):
                diffs[c.field].append((sf[c.cid]["mean"] - sn[c.cid]["mean"], c.building))
        if not diffs.get("reflectance") or not diffs.get("reference_type"):
            return None
        a = np.array([v for v, _ in diffs["reflectance"]])
        b = np.array([v for v, _ in diffs["reference_type"]])
        cla = [x for _, x in diffs["reflectance"]]
        clb = [x for _, x in diffs["reference_type"]]
        vals = np.concatenate([a, b])
        grp = np.r_[np.zeros(a.size), np.ones(b.size)]
        rs = S.Resampler(cla + clb)
        dist = rs.distribution(lambda ix: float(vals[ix][grp[ix] == 0].mean() - vals[ix][grp[ix] == 1].mean())
                               if (grp[ix] == 0).any() and (grp[ix] == 1).any() else None)
        return {"diff_of_diffs": float(a.mean() - b.mean()), "boot_ci": S.percentile_ci(dist), "n_reflectance": int(a.size),
                "n_type": int(b.size)}

    def note_audit(self):
        """Rule-based note coder over every S2-N / S2-F note (scripts/final_score.py code_note; validated in
        tests/test_final_score.py and docs/BENCHMARK.md)."""
        refs = self.k.marker_refs
        out = {}
        for exp in ("S2-M", "S2-N", "S2-F"):
            for label in self.p.labels:
                g = None
                for e in (exp,):
                    for (lab, ex, ctx, var), grp in self.p.groups.items():
                        if lab == label and ex == e and ctx == "note" and var == "main":
                            g = grp
                if not g:
                    continue
                facts = defaultdict(Counter)
                facts_by_key = defaultdict(lambda: defaultdict(Counter))
                series = defaultdict(dict)
                words, kept = [], []
                for (eid, rnd), samples in g.items():
                    if not self.k.keep_building(self.k.building(eid)):
                        continue
                    text = ((samples.get(0) or {}).get("answer") or {}).get("note") or ""
                    words.append(len(text.split()))
                    seen = 0
                    for (e2, n), m in self.k.marker.items():
                        if e2 != eid or rnd is None or min(m["frames"] or [99]) > rnd:
                            continue
                        seen += 1
                        ref = (refs.get(eid) or {}).get(str(n)) or {}
                        coded = code_note(text, n, ref)
                        for fact in ("marker", "type", "reflectance", "entry"):
                            facts[fact][coded[fact]] += 1
                            facts_by_key[fact][str(ref.get(fact))][coded[fact]] += 1
                        series[(eid, n)][rnd] = coded
                    if seen:
                        kept.append(sum(series[(eid, n)].get(rnd, {}).get("marker") == "present"
                                        for (e2, n) in self.k.marker if e2 == eid) / seen)
                drift = Counter()
                for ser in series.values():
                    rs_ = sorted(ser)
                    for i, j in zip(rs_, rs_[1:]):
                        for fact, val in (("type", "coded_type"), ("reflectance", "coded_reflectance")):
                            a, b = ser[i].get(val), ser[j].get(val)
                            if a is not None:
                                drift[f"{fact}_present"] += 1
                                drift[f"{fact}_lost"] += b is None
                                drift[f"{fact}_changed"] += b is not None and b != a
                block = {}
                for fact, cnt in facts.items():
                    n = sum(cnt.values())
                    pres = n - cnt["absent"]
                    block[fact] = {"n": n, "written_down": pres / n if n else None, "counts": dict(cnt)}
                    if fact != "marker":
                        block[fact]["correct_when_written"] = cnt["correct"] / pres if pres else None
                        if BALANCED_ALL:
                            per = [k_["correct"] / (sum(k_.values()) - k_["absent"])
                                   for k_ in facts_by_key[fact].values() if sum(k_.values()) - k_["absent"] > 0]
                            block[fact]["correct_when_written"] = mean(per) if per else None
                block["rewrite_drift"] = {f: {"lost": drift[f"{f}_lost"] / drift[f"{f}_present"] if drift[f"{f}_present"] else None,
                                              "changed": drift[f"{f}_changed"] / drift[f"{f}_present"] if drift[f"{f}_present"] else None,
                                              "n_transitions": drift[f"{f}_present"]}
                                          for f in ("type", "reflectance")}
                block["note_words_mean"] = mean(words)
                block["share_of_seen_markers_mentioned"] = mean(kept)
                block["recall_by_note_content"] = self.recall_by_note(label, "S2-F" if exp == "S2-F" else "S2-M", series)
                out.setdefault(exp, {})[label] = block
        if out:
            self.res["experiments"]["note_audit"] = out

    def recall_by_note(self, label, exp, series):
        """M_note recall (material type, reflectance) by what the note shown (written after Image k-1) says about the
        marker: correct / wrong / absent (accuracy when the fact is present, MemEye)."""
        g = self.p.get(label, exp, "M_note")
        if not g:
            return None
        out = {}
        for field, fact in (("reference_type", "type"), ("reflectance", "reflectance")):
            by = defaultdict(list)
            cmap = {c.item_id: c for c in s2_cells_cache(self, "M_recall") if c.field == field}
            for (iid, rnd), samples in g.items():
                c = cmap.get(iid)
                if c is None or rnd is None:
                    continue
                n = int(iid.rsplit(":", 1)[1])
                coded = series.get((c.walk, n), {}).get(rnd - 1)
                state = coded[fact] if coded else "absent"
                v = field_value((samples.get(0) or {}).get("answer"), field)
                by[state].append((float(canon(v) in c.accepted), c.gold))
            out[field] = {k: {"acc": bal_mean(v) if BALANCED_ALL else mean(x for x, _ in v), "n": len(v)}
                          for k, v in by.items()}
        return out

    # question sets ─────────────────────────────────────────────────────────
    def questions(self):
        fams = sorted({Q_ALIAS.get(k["family"], k["family"]) for k in self.k.q.values()})
        self.q_scores = {}
        for fam in fams:
            exp, role = C.Q_FAMILIES.get(fam, (fam, "?"))
            cells = q_cells(self.k, fam)
            res, by_label = {}, {}
            for label in self.p.labels:
                # main run: condition "photos"; the text-only arm (scripts/final_questions.py variant text_only):
                # condition "text" -- both scored on the same cells (the text arm on the items it asked)
                arms = [("main", c) for c in self.p.conditions(label, exp)] + \
                       [("text_only", c) for c in self.p.conditions(label, exp, "text_only")]
                for variant, cond in arms:
                    sc = self.scores(label, exp, cond, cells, variant)
                    if sc is None:
                        continue
                    if variant == "text_only":
                        sc = {cid: v for cid, v in sc.items() if any(st != "missing" for st in v["statuses"])}
                    self.q_scores[(label, fam, cond)] = sc
                    if cond != "text":
                        by_label[label] = sc
                    res.setdefault(label, {})[cond] = self.q_family(label, fam, [c for c in cells if c.cid in sc], sc)
                if (label, fam, "text") in self.q_scores and (label, fam, "photos") in self.q_scores:
                    st, sp = self.q_scores[(label, fam, "text")], self.q_scores[(label, fam, "photos")]
                    res[label]["photo_gain_over_text"] = paired([c for c in cells if c.cid in st], sp, st)
            if not res:
                continue
            base = {f: {"majority": majority_baseline(by_field(cells, f)), "frequency": chance_frequency(by_field(cells, f))}
                    for f in sorted({c.field for c in cells})}
            if fam == "passage":
                rule = defaultdict(Counter)
                for c in cells:
                    rule[(c.tags.get("direction"), c.tags.get("condition"), c.field)][c.gold] += 1
                base["text_rule"] = shortcut(cells, lambda c: rule[(c.tags.get("direction"), c.tags.get("condition"),
                                                                    c.field)].most_common(1)[0][0])
            if fam == "spill":
                base["always_stays_on_surface"] = shortcut(cells, lambda c: "stays_on_surface")
            if fam == "sametype_sameside":
                base["always_different"] = shortcut(cells, lambda c: "different")
            sides = [c for c in cells if len(set(c.tags.get("sides") or [])) == 1]
            if sides and fam in ("glass_door", "reseen_ring"):
                base["side_note"] = "every marker of this family is indoor: no side rule"
            if fam == "glass_door":
                tagged = [k for k in self.k.q.values() if Q_ALIAS.get(k["family"], k["family"]) == fam]
                derived = {k["item_id"]: (lambda g: g.get("sun") not in (None, NS) and g.get("rain") not in (None, NS)
                                          and g.get("sun") != g.get("rain"))(k.get("gold") or {}) for k in tagged}
                base["diverging"] = {"items": len({c.item_id for c in cells if c.tags.get("diverge")}),
                                     "items_all": len({c.item_id for c in cells}),
                                     "tag_vs_gold_disagreements": sum(q_gd_diverges(k) != derived[k["item_id"]] for k in tagged),
                                     "source": next((t for t in QGD_DIVERGE_TAGS if any(isinstance((k.get("tags") or {}).get(t), bool)
                                                                                        for k in tagged)), "gold values")}
            self.res["experiments"][exp] = {"family": fam, "role": role, "role_note": ROLE_NOTE.get(role), "configs": res,
                                            "baselines": base}
            # only main families have a headline (Holm list, rank intervals); descriptive, diagnostic, control and probe
            # families are reported with their intervals only
            if role == "main":
                self.q_headline(exp, fam, cells, by_label)
        self.cross_links()
        self.stage_links()

    def q_headline(self, exp, fam, cells, by_label):
        name, units = q_headline_units(fam, cells)
        if fam in PAIR_FAMILIES or fam == "glass_door":
            self.group_headline(exp, name, units, by_label)
        else:
            self.headline(exp, name, units, by_label, strata=fam in Q_BALANCED)

    def group_headline(self, exp, name, groups, by_label):
        """Headline over groups of cells (pairs of a pairwise family: every presentation; Q-GD items: both fields): a
        group is right in a sample when every cell is right; its score is the mean over samples. Group units, paired over
        configurations."""
        unit_cells, unit_scores = [], {}
        for gk, cs in groups.items():
            g = unit_class(cs) if BALANCED_ALL else "group"
            unit_cells.append(Cell(gk, "group", cs[0].building, cs[0].walk, g, [g]))
        for l, sc in by_label.items():
            d = {}
            for uc in unit_cells:
                cs = groups[uc.item_id]
                if not all(c.cid in sc for c in cs):
                    continue
                d[uc.cid] = group_score(cs, sc)
            unit_scores[l] = d
        self.headline(exp, name, unit_cells, unit_scores)

    def q_family(self, label, fam, cells, sc):
        r = {"all": acc_block(cells, sc, bal=True, three=True),
             "fields": {f: acc_block(by_field(cells, f), sc, bal=True, three=True) for f in sorted({c.field for c in cells})}}
        if fam in DERIVED_MAIN:     # main = the derived field (Q-PO overhead part, Q-DS closed vs not); exact answer secondary
            r["all"], r["exact_answer"] = r["fields"].get(DERIVED_MAIN[fam][0]), r["fields"].get("answer")
        if fam in PAIR_FAMILIES:
            r.update(self.pairwise(label, cells, sc, fam))
        if fam == "shinier" and any(c.tags.get("stereotype") for c in cells):
            # pair-level strict accuracy by the build's material-stereotype tag; the stereotype-controlled subset =
            # the pairs the stereotype cannot decide or contradicts (uninformative + conflict; protocol, Q-SH)
            _, groups = q_headline_units(fam, cells)
            gs = [(cs[0].tags.get("stereotype"), group_score(cs, sc), cs[0].building, cs[0].walk, unit_class(cs))
                  for cs in groups.values() if all(c.cid in sc for c in cs)]
            subsets = {st: {st} for st in sorted({g[0] for g in gs if g[0]})}
            subsets["stereotype_controlled"] = {"uninformative", "conflict"}
            r["pair_strict_by_stereotype"] = {
                name: _with_walks(summ([g["mean"] for st, g, _, _, _ in gs if st in keep],
                                       [u for st, _, _, _, u in gs if st in keep],
                                       [b for st, _, b, _, _ in gs if st in keep]),
                                  [w for st, _, _, w, _ in gs if st in keep]) if any(st in keep for st, *_ in gs) else None
                for name, keep in subsets.items()}
        if fam == "reseen_ring":
            yes = [float(v == "yes") for c in cells if c.cid in sc for v in sc[c.cid]["values"]]
            r["yes_rate"] = mean(yes)
            r["by_grade"] = {g: acc_block(subset(cells, grade=g), sc) for g in ("positive", "easy", "hard", "boundary")}
        if fam in ("passage", "glass_door"):
            r["observed_state_bias"] = self.q_observed_state(fam, cells, sc)
        if fam == "spill":
            r["kappa"] = kappa_block(cells, sc, SPILL_ORDER)
            r["perception_vs_knowledge"] = self.spill_link(label, cells, sc)
        if fam == "glass_door":
            # headline: the diverging items, an item right in a sample when sun and rain are both right (mean over the
            # samples; pass^3 beside); every item and field secondary ("all", "fields")
            _, groups = q_headline_units(fam, cells)
            gs = [(group_score(cs, sc), cs[0].building, cs[0].walk, unit_class(cs)) for cs in groups.values()
                  if all(c.cid in sc for c in cs)]
            r["diverging_items_both_fields"] = (_with_walks(summ([g["mean"] for g, _, _, _ in gs], [u for *_, u in gs],
                                                                 [b for _, b, _, _ in gs]),
                                                            {w for _, _, w, _ in gs}) if gs else None)
            r["diverging_items_both_fields_pass_all"] = (summ([g["pass_all"] for g, _, _, _ in gs], [u for *_, u in gs],
                                                              [b for _, b, _, _ in gs]) if gs else None)
            div = [c for c in cells if c.tags.get("diverge")]
            r["diverging_cells"] = acc_block(div, sc, bal=True, three=True)
            r["diverging_sun"] = acc_block(by_field(div, "sun"), sc, three=True)
            r["not_diverging_cells"] = acc_block([c for c in cells if not c.tags.get("diverge")], sc, bal=True, three=True)
            r["minimal_pairs_vs_S2A_sealed"] = self.glass_door_pairs(label, cells, sc)
        r["by_position"] = self.positions(cells, sc)
        if any(c.tags.get("sides") for c in cells):
            r["by_side"] = {s: acc_block([c for c in cells if set(c.tags.get("sides") or []) == {s}], sc) for s in ("indoor", "exterior")}
        return r

    def q_observed_state(self, fam, cells, sc):
        """Observed-state bias of Q-PA and Q-GD: on cells where the door as photographed would give another answer than
        the stated premise, the share of answers equal to the photographed condition's answer (review gap 6).
        Q-PA: SEALED while the door is photographed open (or FULLY OPEN while closed): photo answer = their passage set
        of the other condition (the Stage 2 B key). Q-GD (clear sealed glass replaces the door): photo answer = their d2
        key of the condition the door is photographed in (open: FULLY OPEN; closed: SEALED with the real door)."""
        key = self.k.s2_keys.get("annotator") or {}
        follow, n = [], 0
        for c in cells:
            if c.cid not in sc:
                continue
            if fam == "passage":
                svp = c.tags.get("scenario_vs_photo") or {}
                if svp.get("contradicts") is not True:
                    continue
                other = "open" if c.tags.get("condition") == "sealed" else "sealed"
                twin = key.get(f"B_passage:{c.walk}:{c.tags.get('direction')}:{other}")
                passes = (twin or {}).get("gold", {}).get("passes")
                if not twin or not (twin.get("eligible") or {}).get("passes") or not isinstance(passes, list):
                    continue
                photo = "yes" if c.field in passes else "no"
            else:
                ms = c.tags.get("markers") or []
                sealed = key.get(f"A_exposure:{c.walk}:d2:sealed")
                if len(ms) != 1 or not sealed:
                    continue
                svp = (sealed.get("tags") or {}).get("scenario_vs_photo") or {}
                if svp.get("contradicts") not in (True, False):
                    continue                     # door state changes between images ("mixed"): no single photo answer
                cond = "open" if svp["contradicts"] else "sealed"
                src = key.get(f"A_exposure:{c.walk}:d2:{cond}") or {}
                cell = (src.get("gold") or {}).get(f"marker_{ms[0]}") or {}
                if not ((src.get("eligible") or {}).get(f"marker_{ms[0]}") or {}).get(c.field):
                    continue
                photo = cell.get(c.field)
            if photo is None or photo == c.gold:
                continue
            n += 1
            follow.append((mean(float(v == photo) for v in sc[c.cid]["values"]), c.building))
        return {"cells": n, "share_following_photo": S.summarize_proportion([v for v, _ in follow], [b for _, b in follow])
                if follow else None}

    def spill_link(self, label, cells, sc):
        sp = self.s2_scores.get((label, "P_surface")) if hasattr(self, "s2_scores") else None
        if not sp:
            return None
        fin = {(cid[0].split(":")[1], int(cid[0].split(":")[2])): s["oks"][0] for cid, s in sp.items() if cid[1] == "finish"}
        right, wrong = [], []
        for c in cells:
            ms = c.tags.get("markers") or []
            if c.cid in sc and len(ms) == 1 and (c.walk, ms[0]) in fin:
                (right if fin[(c.walk, ms[0])] else wrong).append((sc[c.cid]["mean"], c.gold))
        acc = bal_mean if BALANCED_ALL else (lambda xs: mean(x for x, _ in xs))
        return {"acc_when_finish_right": acc(right), "n_finish_right": len(right), "acc_when_finish_wrong": acc(wrong),
                "n_finish_wrong": len(wrong)}

    def glass_door_pairs(self, label, cells, sc):
        """Q-GD (clear sealed glass) vs S2-A d2 SEALED (the real door) at the same marker and channel: both right where
        the key changes, flip rates."""
        sa = self.s2_scores.get((label, "A_exposure")) if hasattr(self, "s2_scores") else None
        if not sa:
            return None
        a_cells = {(c.walk, c.tags.get("marker"), c.tags.get("channel")): c for c in s2_cells(self.k, "A_exposure")
                   if c.tags.get("direction") == "d2" and c.tags.get("condition") == "sealed"}
        both, fk, fn = [], [], []
        for c in cells:
            ms = c.tags.get("markers") or []
            if c.cid not in sc or len(ms) != 1:
                continue
            t = a_cells.get((c.walk, ms[0], c.field))
            if t is None or t.cid not in sa:
                continue
            flips = mean(float(x != y) for x, y in zip(sc[c.cid]["values"], sa[t.cid]["values"]))
            if c.gold != t.gold:
                fk.append(flips)
                both.append((mean(float(x and y) for x, y in zip(sc[c.cid]["oks"], sa[t.cid]["oks"])), c.building,
                             f"{c.gold}->{t.gold}"))
            else:
                fn.append(flips)
        return {"pairs_key_changes": len(fk), "pairs_key_same": len(fn), "flip_rate_key_changes": mean(fk),
                "flip_rate_key_same": mean(fn),
                "both_right_where_key_changes": summ([v for v, _, _ in both], [g for _, _, g in both],
                                                     [b for _, b, _ in both]) if both else None}

    def stage_links(self):
        """Exploratory: (1) the same point in both stages -- S1-A (close-up with a ring) vs S2-P (marker in the walk) on
        the Stage 1 points made from Stage 2 markers (key field level2: episode, marker id); (2) S1-P -> Q-WARM: Q-WARM
        accuracy when the configuration's S1-P thermal band is right for both markers vs not. Stage 1 labels of a
        thinking configuration end in _think (scripts/final_s1.py); Stage 2 configurations always think, so a Stage 2
        label L is joined with the Stage 1 label L_think when it exists, else L."""
        num = {(eid, mid): m["number"] for eid, ep in self.k.episodes.items() for mid, m in ep["markers"].items()}
        pt = {}
        for sid, a in self.k.s1.items():
            l2 = a.get("level2") or {}
            n = num.get((l2.get("episode_id"), l2.get("marker_id")))
            if n is not None and self.k.keep_building(a["scene_id"]):
                pt[(l2["episode_id"], n)] = sid
        A, P = s1_cells(self.k, "S1-A"), s1_cells(self.k, "S1-P")
        mat = {c.item_id: c for c in by_field(A, "material")}
        tm = {c.item_id: c for c in by_field(P, "thermal_mass") if c.tags.get("clear_cut")}
        out = {}
        for label in self.p.labels:
            l1 = f"{label}_think" if f"{label}_think" in self.p.labels else label
            sa = self.scores(l1, "S1-A", "A", A)
            sp = self.s2_scores.get((label, "P_surface"))
            if sa and sp:
                both = Counter()
                for (eid, n), sid in pt.items():
                    c1, cid2 = mat.get(sid), (f"P_surface:{eid}:{n}", "reference_type", None)
                    if c1 and c1.cid in sa and cid2 in sp:
                        both[(bool(sa[c1.cid]["oks"][0]), bool(sp[cid2]["oks"][0]))] += 1
                n_ = sum(both.values())
                if n_:
                    out.setdefault(label, {})["same point: S1-A material vs S2-P type"] = {
                        "points": n_, "stage1_config": l1, "s1a_acc": (both[(True, True)] + both[(True, False)]) / n_,
                        "s2p_type_acc": (both[(True, True)] + both[(False, True)]) / n_,
                        "table": {f"S1-A {'right' if a_ else 'wrong'}, S2-P {'right' if b_ else 'wrong'}": v for (a_, b_), v in both.items()},
                        "note": "different vocabularies (15 broad labels vs 14 material types)"}
            sp1 = self.scores(l1, "S1-P", "P", P)
            qw = self.q_scores.get((label, "warm_after_dark", "photos"))
            if sp1 and qw:
                right, wrong = [], []
                for cid, s_ in qw.items():
                    eid = cid[0].split(":")[1]
                    ms = (self.k.q_items.get(cid[0]) or {}).get("markers") or []
                    ok = [sp1[tm[pt[(eid, m)]].cid]["oks"][0] for m in ms if (eid, m) in pt and pt[(eid, m)] in tm
                          and tm[pt[(eid, m)]].cid in sp1]
                    if len(ok) == 2:
                        (right if all(ok) else wrong).append(s_["mean"])
                out.setdefault(label, {})["S1-P thermal band -> Q-WARM"] = {
                    "q_warm_acc_when_both_bands_right": mean(right), "n_right": len(right),
                    "q_warm_acc_when_a_band_wrong": mean(wrong), "n_wrong": len(wrong), "stage1_config": l1}
        if out:
            self.res["experiments"]["stage links (exploratory)"] = out

    def cross_links(self):
        """Exploratory links: S2-B set vs Q-PA yes/no agreement; Q-DS / Q-MR probes vs the counterfactual and
        re-identification families; S2-O see-through vs S2-A SEALED errors."""
        out = {}
        for label in self.p.labels:
            sb = self.s2_scores.get((label, "B_passage")) if hasattr(self, "s2_scores") else None
            qp = self.q_scores.get((label, "passage", "photos")) if hasattr(self, "q_scores") else None
            if sb and qp:
                bmap = {(cid[0], cid[1].split(".", 1)[1]): s for cid, s in sb.items() if cid[1].startswith("channel.")}
                agree = []
                for (iid, f, _), s in qp.items():
                    _, eid, d, c = iid.split(":")
                    t = bmap.get((f"B_passage:{eid}:{d}:{c}", f))
                    if t is None:
                        continue
                    for va, vb in zip(s["values"], t["values"]):
                        if va in ("yes", "no") and vb in (True, False):
                            agree.append(float((va == "yes") == vb))
                out.setdefault(label, {})["S2-B set vs Q-PA yes/no agreement"] = {"agreement": mean(agree), "n": len(agree)}
            for probe, fams in (("door_state", ("A_exposure",)), ("marker_reading", ("reseen_ring",))):
                pr = self.q_scores.get((label, probe, "photos")) if hasattr(self, "q_scores") else None
                if not pr:
                    continue
                ok_walk = defaultdict(list)
                main_field = DERIVED_MAIN.get(probe, (None,))[0]     # Q-DS: closed vs not closed (its main score)
                for cid, s in pr.items():
                    if main_field is None or cid[1] == main_field:
                        ok_walk[cid[0].split(":")[1]].append(s["mean"])
                ok_walk = {w: mean(v) == 1.0 for w, v in ok_walk.items()}
                for fam in fams:
                    tgt = (self.s2_scores.get((label, fam)) if fam == "A_exposure" else
                           self.q_scores.get((label, fam, "photos")))
                    if not tgt:
                        continue
                    right, wrong = [], []
                    gold_of = {c.cid: c.gold for c in (s2_cells(self.k, fam) if fam == "A_exposure" else q_cells(self.k, fam))}
                    for cid, s in tgt.items():
                        w = cid[0].split(":")[1]
                        if w in ok_walk and (fam != "A_exposure" or cid[0].endswith(":sealed")):
                            (right if ok_walk[w] else wrong).append((s["mean"], gold_of.get(cid)))
                    acc = bal_mean if BALANCED_ALL else (lambda xs: mean(x for x, _ in xs))
                    out.setdefault(label, {})[f"{fam} accuracy when the {probe} probe is right / wrong"] = {
                        "right": acc(right), "n_right": len(right), "wrong": acc(wrong), "n_wrong": len(wrong)}
        if out:
            self.res["experiments"]["cross_links (exploratory)"] = out

    # robustness ─────────────────────────────────────────────────────────────
    def robustness(self):
        """Robustness-subset analyses from the variant rows (each against main on the same cells)."""
        out = {}
        specs = self._variant_specs()
        for exp, cells, cond_of in specs:
            variants = self.p.variants(exp)
            if variants == ["main"] or not variants:
                continue
            block = {}
            para = sorted(v for v in variants if v.startswith("paraphrase:"))
            if para:
                block["wording"] = self.rob_wording(exp, cells, cond_of, para)
            rot = sorted(v for v in variants if v.startswith("rotation:"))
            if rot:
                block["circular_eval"] = self.rob_circular(exp, cells, cond_of, rot)
            fmt = sorted(v for v in variants if v.startswith("format:"))
            if fmt:
                block["format_ablation"] = self.rob_simple(exp, cells, cond_of, fmt, parse=True)
            stab = sorted(v for v in variants if v.startswith("stability:"))
            if stab:
                block["stability"] = self.rob_stability(exp, cells, cond_of, stab)
            if "marker:alt" in variants:
                block["alt_marker"] = self.rob_simple(exp, cells, cond_of, ["marker:alt"], rank=True)
            anc = [v for v in variants if v.startswith("anchor:")]
            if anc:
                block["anchor"] = self.rob_anchor(exp, cells, cond_of)
            if "facts_in_text" in variants:
                block["facts_in_text"] = self.rob_simple(exp, cells, cond_of, ["facts_in_text"])
            for v, name in (("object:named", "object_named"), ("material:given", "material_given")):
                if v in variants:                   # exploratory Stage 1 arms added after the freeze
                    block[name] = self.rob_fields(exp, cells, cond_of, v)
            if block:
                out[exp] = block
        self.res["robustness"] = out
        self.res["cutoff_rates"] = {f"{l} | {e}": {"rows": sum(c.values()),
                                                   "cutoff": sum(v for k, v in c.items() if (k or "") in CUTOFF_STOPS) / max(1, sum(c.values()))}
                                    for (l, e), c in self.p.stops.items()}

    def _variant_specs(self):
        out = []
        for exp in ("S1-A", "S1-P", "S1-A2", "S1-P2"):
            out.append((exp, [c for c in s1_cells(self.k, exp) if c.field != "heat_capacity_estimate"],
                        lambda l, e=exp: e.split("-")[1]))
        for fam, cond in (("P_surface", "vision"), ("P_opening", "vision"), ("D_same_type", "vision"), ("V_reseen", "vision"),
                          ("A_exposure", "thinking"), ("B_passage", "thinking"), ("C_heating", "thinking")):
            out.append((EXPERIMENT_OF_FAMILY[fam], s2_cells(self.k, fam), lambda l, c=cond: c))
        for fam in sorted({Q_ALIAS.get(k["family"], k["family"]) for k in self.k.q.values()}):
            out.append((C.Q_FAMILIES[fam][0], q_cells(self.k, fam), lambda l: "photos"))
        return out

    def _pair_main(self, label, exp, cells, cond, variant):
        sv = self.scores(label, exp, self._variant_cond(label, exp, variant, cond), cells, variant)
        sm = self.scores(label, exp, cond, cells, "main")
        if not sv or not sm:
            return None, None, []
        have = [c for c in cells if c.cid in sv and any(st != "missing" for st in sv[c.cid]["statuses"])]
        return sm, sv, have

    def rob_wording(self, exp, cells, cond_of, para):
        per, ranks = {}, defaultdict(dict)
        for label in self.p.labels:
            accs = {}
            for v in para:
                sm, sv, have = self._pair_main(label, exp, cells, cond_of(label), v)
                if not have:
                    continue
                accs[v] = acc_value(have, sv)
                accs.setdefault("main", acc_value(have, sm))
            if accs:
                vals = list(accs.values())
                per[label] = {"by_wording": accs, "mean": mean(vals), "sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else None,
                              "min": min(vals), "max": max(vals)}
                for v, a in accs.items():
                    ranks[v][label] = a
        return {"per_config": per, "kendall_tau": kendall_between(ranks)}

    def _variant_cond(self, label, exp, variant, default):
        """The condition of a variant's rows: the main run's condition when the variant has rows under it, else the one
        condition the variant's rows carry (e.g. a rotation arm run in another phase); recorded in the output."""
        if self.p.get(label, exp, default, variant):
            return default
        conds = self.p.conditions(label, exp, variant)
        return conds[0] if len(conds) == 1 else default

    def rob_circular(self, exp, cells, cond_of, rot):
        """CircularEval (review "option rotation"; Stage 2, the 3-5-option question sets, S1-P / S1-P2 thermal_mass and
        porosity). A cell takes part when some rotation arm asked its item: an arm leaves out the items whose option
        lists it would not change (their rotations are complete), so the rotations of a cell are the arms that asked it
        in any configuration. A cell is right only if the main run and every rotation that asked it are right (sample 0
        of each: the rotation arms send one sample); a configuration's missing row of an asked rotation is wrong. A
        configuration without one of the rotation arms is listed as incomplete, not scored. Fields with a derived main
        score (Q-PO, Q-DS) are reported per field; "circular_acc" pools the asked fields (derived fields left out)."""
        asked = defaultdict(set)
        for (lab, ex, cond, var), g in self.p.groups.items():
            if ex == exp and var in rot:
                for key in g:
                    asked[key].add(var)
        part = [c for c in cells if asked.get((c.item_id, c.round))]
        if not part:
            return {}
        out, incomplete = {}, {}
        for label in self.p.labels:
            mc = cond_of(label)
            conds = {v: self._variant_cond(label, exp, v, mc) for v in rot}
            svs = {v: self.scores(label, exp, conds[v], part, v) for v in rot}
            have = [v for v, sv in svs.items() if sv]
            if not have:
                continue
            sm = self.scores(label, exp, mc, part, "main")
            if sm is None or len(have) < len(rot):
                incomplete[label] = {"main_run": sm is not None, "rotation_arms_missing": [v for v in rot if v not in have]}
                continue
            circ = {c.cid: float(sm[c.cid]["oks"][0] and all(svs[v][c.cid]["oks"][0] for v in asked[(c.item_id, c.round)]))
                    for c in part}

            def block(cs):
                cs = [c for c in cs if c.cid in circ]
                if not cs:
                    return None
                return {"cells": len(cs), "clusters": len({c.building for c in cs}), "walks": len({c.walk for c in cs if c.walk}),
                        "main_acc": (bal_mean((float(sm[c.cid]["oks"][0]), c.gold) for c in cs) if BALANCED_ALL
                                     else mean(sm[c.cid]["oks"][0] for c in cs)),
                        "circular_acc": summ([circ[c.cid] for c in cs], [c.gold for c in cs], [c.building for c in cs])}
            pooled = [c for c in part if c.field not in DERIVED_FIELD]
            r = {**(block(pooled) or {}), "conditions": {"main": mc, **conds},
                 "rotations_per_cell": dict(Counter(len(asked[(c.item_id, c.round)]) for c in part)),
                 "by_field": {f: block(by_field(part, f)) for f in sorted({c.field for c in part})}}
            if exp in ("S1-P", "S1-P2"):
                r["clear_cut"] = {f: block([c for c in by_field(part, f) if c.tags.get("clear_cut")])
                                  for f in ("thermal_mass", "porosity")}
            out[label] = r
        if incomplete:
            out["_incomplete"] = incomplete
        return out

    def rob_simple(self, exp, cells, cond_of, variants, parse=False, rank=False):
        out, ranks = {}, defaultdict(dict)
        for label in self.p.labels:
            for v in variants:
                sm, sv, have = self._pair_main(label, exp, cells, cond_of(label), v)
                if not have:
                    continue
                g = self.p.get(label, exp, cond_of(label), v) or {}
                block = {"cells": len(have), "variant_acc": acc_value(have, sv),
                         "main_acc": acc_value(have, sm), "paired_diff": paired(have, sv, sm)}
                if parse:
                    block["parse_failure_rate"] = mean(not r.get("valid", True) for smp in g.values() for r in smp.values())
                out.setdefault(label, {})[v] = block
                ranks[v][label] = block["variant_acc"]
                ranks["main"][label] = block["main_acc"]
        if rank:
            return {"per_config": out, "kendall_tau": kendall_between(ranks)}
        return out

    def rob_fields(self, exp, cells, cond_of, v):
        """rob_simple per field (thermal_mass and porosity also on their clear-cut cells): {group: {label: {v: block}}}."""
        groups = {f: [c for c in cells if c.field == f] for f in sorted({c.field for c in cells})}
        for f in ("thermal_mass", "porosity"):
            if f in groups:
                groups[f"{f} (clear-cut)"] = [c for c in groups[f] if c.tags.get("clear_cut")]
        return {g: self.rob_simple(exp, cs, cond_of, [v]) for g, cs in groups.items() if cs}

    def rob_stability(self, exp, cells, cond_of, stab):
        out = {}
        for label in self.p.labels:
            sm = self.scores(label, exp, cond_of(label), cells, "main")
            svs = {v: self.scores(label, exp, cond_of(label), cells, v) for v in stab}
            svs = {v: s for v, s in svs.items() if s}
            if not sm or not svs:
                continue
            change, accs = [], {}
            for v, sv in svs.items():
                have = [c for c in cells if c.cid in sv and c.cid in sm and sv[c.cid]["statuses"][0] != "missing"]
                accs[v] = acc_value(have, sv)
                change.append(mean(float(sv[c.cid]["values"][0] != sm[c.cid]["values"][0]) for c in have))
            vals = list(accs.values())
            out[label] = {"change_rate_vs_main": mean(change), "acc_by_rerun": accs,
                          "acc_sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else None}
        return out

    def rob_anchor(self, exp, cells, cond_of):
        out = {}
        for label in self.p.labels:
            ss = self.scores(label, exp, cond_of(label), cells, "anchor:start")
            se = self.scores(label, exp, cond_of(label), cells, "anchor:end")
            if not ss or not se:
                continue
            have = [c for c in cells if c.cid in ss and c.cid in se and ss[c.cid]["statuses"][0] != "missing"
                    and se[c.cid]["statuses"][0] != "missing"]
            if not have:
                continue
            versions = {}
            for v in ("anchor:start", "anchor:end"):
                g = self.p.get(label, exp, cond_of(label), v) or {}
                versions[v] = dict(Counter(r.get("model_version") for smp in g.values() for r in smp.values()))
            out[label] = {"cells": len(have), "start": acc_value(have, ss),
                          "end": acc_value(have, se), "shift": paired(have, se, ss),
                          "answers_changed": mean(float(ss[c.cid]["values"][0] != se[c.cid]["values"][0]) for c in have),
                          "model_versions": versions}
        return out

    # TsT audit ─────────────────────────────────────────────────────────────
    def tst(self):
        try:
            from sklearn.feature_extraction import DictVectorizer
            from sklearn.linear_model import LogisticRegression
            from sklearn.model_selection import GroupKFold
        except ImportError:
            self.res["tst_audit"] = "skipped: scikit-learn not available (run with the stats environment)"
            return
        out = {}
        sets = [(EXPERIMENT_OF_FAMILY[f], f, s2_cells(self.k, f)) for f in
                ("P_surface", "P_opening", "D_same_type", "V_reseen", "A_exposure", "B_passage", "C_heating")]
        sets += [(C.Q_FAMILIES[f][0], f, q_cells(self.k, f)) for f in sorted({Q_ALIAS.get(k["family"], k["family"]) for k in self.k.q.values()})]
        for exp, fam, cells in sets:
            # exposure: one classifier per channel over every marker (the field name carries the marker number)
            group = (lambda c: c.tags.get("channel")) if fam == "A_exposure" else (lambda c: c.field)
            for field in sorted({group(c) for c in cells}, key=str):
                cs = [c for c in cells if group(c) == field]
                ys = [str(c.gold) for c in cs]
                if len(set(ys)) < 2 or len({c.walk for c in cs}) < 5:
                    continue
                feats = [self._tst_features(c, fam) for c in cs]
                X = DictVectorizer().fit_transform(feats)
                y = np.array(ys)
                groups = np.array([c.walk for c in cs])
                pred = np.empty(len(y), dtype=object)
                for tr, te in GroupKFold(n_splits=min(5, len(set(groups)))).split(X, y, groups):
                    if len(set(y[tr])) < 2:
                        pred[te] = y[tr][0]
                        continue
                    clf = LogisticRegression(max_iter=2000, C=1.0)
                    clf.fit(X[tr], y[tr])
                    pred[te] = clf.predict(X[te])
                ok = (pred == y).astype(float)
                bal = mean(ok[y == g].mean() for g in set(y))
                maj = Counter(ys).most_common(1)[0][1] / len(ys)
                out[f"{exp} {fam} {field}"] = {"cells": len(cs), "cv_acc": float(ok.mean()), "cv_balanced": bal,
                                               "majority": maj, "gain_over_majority": float(ok.mean()) - maj,
                                               "balanced_gain_over_chance": bal - 1 / len(set(ys))}
                if BALANCED_ALL:           # balanced: the classifier's balanced accuracy against the majority's (1 / classes)
                    k_ = len(set(ys))
                    out[f"{exp} {fam} {field}"].update(cv_acc=bal, cv_acc_plain=float(ok.mean()), majority=1 / k_,
                                                       majority_plain=maj, gain_over_majority=bal - 1 / k_)
        self.res["tst_audit"] = out

    def _tst_features(self, c, fam):
        """Everything a model sees except the photographs: marker image numbers (side), scenario, ask / order, the
        question text's words (question sets), number of views."""
        f = {"field": c.field}
        for k in ("direction", "condition", "ask", "order", "channel", "side", "position", "grade_hidden"):
            v = c.tags.get(k)
            if v is not None and k != "grade_hidden":
                f[f"{k}={v}"] = 1
        frames = c.tags.get("frames") or []
        for fr in frames:
            f[f"frame={fr}"] = 1
        f["n_frames"] = len(frames)
        for s in c.tags.get("sides") or []:
            if s:
                f[f"sides={s}"] = 1
        it = self.k.q_items.get(c.item_id) or {}
        for w in re.findall(r"[a-z_]+", (it.get("text") or "").lower()):
            f[f"w={w}"] = 1
        return f

    # human-parity splits (exploratory) ──────────────────────────────────────
    def parity(self, stages=("s1", "s2", "q")):
        """Human-parity splits (exploratory sensitivity rows; scoring only): Stage 1 reflectance without
        glass, physics without the painted-wall union; S2-A /
        S2-P by projected dot across the crossing; S2-A agreement subset without their recheck changes; S2-P by key
        source; S2-B / Q-PA without the d1 FULLY OPEN sunlight / rain cells; the S2-V label. Same cells and scores as
        the main experiments, written only to res["parity"] (run after every other block, nothing else changes)."""
        P = parity_inputs(self.k)
        out = {"role": "exploratory", "note": PARITY_NOTE, "sources": P["sources"], "notes": list(P["notes"]),
               "experiments": {}}
        specs = []
        if "s1" in stages:
            for exp in ("S1-A", "S1-A2", "S1-P", "S1-P2"):
                cells = s1_cells(self.k, exp)
                specs.append((exp, parity_s1_spec(exp, cells, P),
                              {l: self.scores(l, exp, exp.split("-")[1], cells) for l in self.p.labels}, False))
        if "s2" in stages:
            for fam, exp in (("A_exposure", "S2-A"), ("P_surface", "S2-P"), ("B_passage", "S2-B")):
                cells = s2_cells_cache(self, fam)
                spec = (parity_channel_spec(cells, lambda c: c.field.split(".", 1)[1] if c.field.startswith("channel.") else None)
                        if fam == "B_passage" else parity_s2_spec(fam, cells, P, self.k))
                specs.append((exp, spec, {l: self.s2_scores.get((l, fam)) for l in self.p.labels}, fam in THREE))
            if P["obs"]:
                dot, vis = s2v_dot_counts(self.k, P, False)
                dot_s, vis_s = s2v_dot_counts(self.k, P, True)
                out["experiments"]["S2-V"] = {"label": S2V_PARITY_LABEL.format(dot=dot, vis=vis, dot_s=dot_s, vis_s=vis_s),
                                              "dot_frames": dot, "visible_frames": vis, "dot_frames_split": dot_s,
                                              "visible_frames_split": vis_s}
        if "q" in stages and self.k.q:
            cells = q_cells(self.k, "passage")
            specs.append(("Q-PA", parity_channel_spec(cells, lambda c: c.field),
                          {l: self.q_scores.get((l, "passage", "photos")) for l in self.p.labels}, True))
        for exp, spec, scs, three in specs:
            configs = {l: self._parity_eval(spec, sc, three) for l, sc in scs.items() if sc}
            if spec and configs:
                out["experiments"][exp] = {"configs": configs, "subsets": parity_key_summary(spec)}
        self.res["parity"] = out

    def _parity_eval(self, spec, sc, three):
        out = {}
        for g, metrics in spec.items():
            out[g] = {}
            for m, (kind, cs, extra) in metrics.items():
                if kind == "hce":
                    out[g][m] = self.hce(cs, sc, extra)
                elif kind == "recall":
                    out[g][m] = prop(cs, sc)
                else:
                    out[g][m] = acc_block(cs, sc, bal=kind == "bal", three=three)
        return out

    def run(self, stages=("s1", "s2", "q"), parity=True):
        if "s1" in stages:
            self.stage1()
        if "s2" in stages:
            self.stage2()
        if "q" in stages and self.k.q:
            self.questions()
        self.robustness()
        self.tst()
        self.correct()
        if parity:                     # exploratory, after everything else: no earlier number depends on it
            self.parity(stages)
        return self.res

    def correct(self):
        pv = [c.get("p") for c in self.res["comparisons"]]
        for c, h in zip(self.res["comparisons"], S.holm(pv)):
            c["p_holm"] = h
        pv = [c.get("boot_p") for c in self.res["comparisons"]]
        for c, h in zip(self.res["comparisons"], S.holm(pv)):
            c["boot_p_holm"] = h
        pv = [c.get("p") for c in self.res["exploratory"]]
        for c, q in zip(self.res["exploratory"], S.benjamini_hochberg(pv)):
            c["q_bh"] = q


def _finite(x):
    """float, or None for nan / inf (a constant series has no rank correlation)."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def kendall_between(ranks):
    """Kendall tau between the configuration rankings of every pair of conditions (wordings, marker styles)."""
    from scipy.stats import kendalltau
    conds = sorted(ranks)
    taus = {}
    for a, b in itertools.combinations(conds, 2):
        common = sorted(set(ranks[a]) & set(ranks[b]))
        if len(common) >= 3:
            t = kendalltau([ranks[a][l] for l in common], [ranks[b][l] for l in common])[0]
            taus[f"{a} vs {b}"] = None if t is None or (isinstance(t, float) and math.isnan(t)) else float(t)
    vals = [t for t in taus.values() if t is not None]
    return {"pairs": taus, "mean": mean(vals), "min": min(vals) if vals else None}


# ── memory decay model ────────────────────────────────────────────────────────
def decay_model(cells, sc):
    """correct ~ lag + load with a random intercept per walk (statsmodels BinomialBayesMixedGLM, variational Bayes);
    fallback without statsmodels: pooled logistic regression with a walk-cluster bootstrap. lag = round - the round
    the surface was last seen; load = round."""
    data = [(sc[c.cid]["mean"], c.tags.get("lag"), c.round, c.walk, c.building) for c in cells
            if c.cid in sc and c.tags.get("lag") is not None and c.round is not None]
    if len(data) < 30 or len({d[3] for d in data}) < 5:
        return None
    y = np.array([d[0] for d in data])
    lag = np.array([d[1] for d in data], float)
    load = np.array([d[2] for d in data], float)
    walks = [d[3] for d in data]
    out = {"cells": len(data), "walks": len(set(walks))}
    try:
        import warnings
        import pandas as pd
        from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
        df = pd.DataFrame({"y": (y >= 0.5).astype(int), "lag": lag, "load": load, "walk": walks})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            m = BinomialBayesMixedGLM.from_formula("y ~ lag + load", {"walk": "0 + C(walk)"}, df).fit_vb()
        out["mixed_glm_warnings"] = sorted({str(w.message)[:80] for w in caught})
        names = list(m.model.exog_names)
        out["mixed_glm_vb"] = {n: {"mean": float(m.fe_mean[i]), "sd": float(m.fe_sd[i]),
                                   "ci95": [float(m.fe_mean[i] - 1.96 * m.fe_sd[i]), float(m.fe_mean[i] + 1.96 * m.fe_sd[i])]}
                               for i, n in enumerate(names)}
        out["walk_sd_log"] = {"mean": float(m.vcp_mean[0]), "sd": float(m.vcp_sd[0])}
    except Exception as exc:          # documented fallback
        out["mixed_glm_vb"] = f"unavailable ({type(exc).__name__}: {exc})"
    X = np.column_stack([np.ones_like(lag), lag, load])
    beta = _logit_fit(X, y)
    rs = S.Resampler(walks, B=500)
    boots = np.array([_logit_fit(X[ix], y[ix]) for ix in rs.samples])
    out["pooled_logit"] = {n: {"coef": float(beta[i]), "walk_boot_ci": [float(np.quantile(boots[:, i], 0.025)),
                                                                         float(np.quantile(boots[:, i], 0.975))]}
                           for i, n in enumerate(("intercept", "lag", "load"))}
    return out


def _logit_fit(X, y, iters=50):
    """Logistic regression by Newton-Raphson (fractional y allowed), with a tiny ridge for stability."""
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b))
        g = X.T @ (y - p) - 1e-6 * b
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return b


# ── note coder ────────────────────────────────────────────────────────────────
TYPE_WORDS = (   # (type, pattern): the first material word in a marker's note segment decides its coded type
    ("glass", r"glass|glazing|mirror|window pane|\bpane\b"),
    ("wood_bamboo", r"wood|timber|\boak\b|maple|\bpine\b|spruce|\bteak\b|walnut|cherry|\bmdf\b|veneer|plywood|bamboo|parquet|hardwood|decking|\blogs?\b"),
    ("metal", r"metal|steel|alumin(?:i)?um|\biron\b|chrome|brass|copper|\bzinc\b"),
    ("stone", r"stone|marble|granite|slate|limestone|travertine|flagstone|gravel|pebble"),
    ("concrete_cement", r"concrete|cement|terrazzo|fib(?:re|er)[- ]cement"),
    ("brick_fired_clay", r"brick|clay tile|roof tile|terracotta"),
    ("ceramic_tile", r"ceramic|porcelain|\btiles?\b|\btiled\b|tiling"),
    ("earth", r"adobe|rammed earth|\bmud\b|\bsoil\b|\bdirt\b"),
    ("plaster_gypsum", r"plaster|drywall|gypsum|sheetrock|\brender(?:ed)?\b|stucco"),
    ("textile_soft", r"carpet|\brugs?\b|fabric|textile|upholster|curtain|cloth"),
    ("plastic_rubber", r"plastic|vinyl|linoleum|rubber|\bpvc\b|acrylic"),
    ("insulation_cork", r"\bcork\b|acoustic|ceiling tile|insulation"),
    ("ground_vegetation_water", r"grass|lawn|asphalt|tarmac|\bwater\b|\bpool\b|vegetation|\bplants?\b|hedge|turf"),
)
MATTE = r"matte?\b|\bdull\b|non[- ]?reflective|not (?:very )?(?:reflective|shiny|glossy)|\bflat (?:finish|paint)|low[- ]sheen"
GLOSSY = r"gloss(?:y)?\b|shiny|reflective|polished|specular|gleaming|\bsheen\b|lustrous|mirror|high[- ]shine|lacquered|varnished"
_MARKER_PATTERNS = (r"(?:marker|#|\bM)\s*#?\s*{n}\b",                                    # "Marker 3", "#3", "M3"
                    r"^\s*(?:[-*•]\s*)?\**\s*{n}\s*\**\s*(?:[:.)–—=-]|\(|→)",  # "3: ...", "- **3**:", "- 7 (beam):"
                    r"markers?\s*:?\s+(?:\d+\s*(?:,|and|&)\s*)*{n}\b",                      # "markers 1, 2:" / "Markers: 1 ("
                    r"(?:[;:,&]\s*|\band\s+){n}\s*(?:\(|\)|→|->|=)",                     # "; 2 (plaster", "4 & 8 (", "; 3) vent"
                    r"(?<=[.;]\s){n}\s*:",                                                    # "... roof. 2: Exposed beams"
                    r"\(\s*{n}\s*\)")                                                         # "Ceiling beams (4): ..."


def _marker_regex(n):
    ranges = [rf"(?:markers?\s+|\*\*){lo}\s*[-–]\s*{hi}\b" for lo in range(1, 13) for hi in range(lo + 1, 13) if lo <= n <= hi]
    return re.compile("|".join([p.format(n=n) for p in _MARKER_PATTERNS] + ranges), re.IGNORECASE | re.MULTILINE)


def marker_segment(text, n):
    """The note text about marker n; None when the note never mentions it. A mention inside parentheses ("painted
    ceiling (marker 3)", "Hardwood floor (hardwood_maple, Marker 6, smooth)") takes the clause it annotates: from the
    last delimiter (. ; : , dash or line start) before the opening parenthesis to the closing one. Otherwise the text
    from the mention to the end of its line or the next mention of another marker, the OPENING or the spaces (at
    most 240 characters)."""
    text = text or ""
    m = _marker_regex(n).search(text)
    if not m:
        return None
    start = m.start()
    line_start = text.rfind("\n", 0, start) + 1
    depth, open_pos = 0, None
    for i in range(start - 1, line_start - 1, -1):
        ch = text[i]
        if ch == ")":
            depth += 1
        elif ch == "(":
            if depth == 0:
                open_pos = i
                break
            depth -= 1
    if open_pos is not None:
        j, d = open_pos - 1, 0
        while j >= line_start:
            ch = text[j]
            if ch == ")":
                d += 1
            elif ch == "(" and d > 0:
                d -= 1
            elif d == 0 and ch in ".;:,—":
                break
            j -= 1
        close = text.find(")", start)
        return text[j + 1:(close + 1) if close != -1 else min(len(text), start + 240)]
    other = re.compile("|".join(p.format(n=r"(?!" + str(n) + r"\b)\d+") for p in _MARKER_PATTERNS)
                       + r"|(?-i:\bOPENING\b)|\bSpaces?\b[^:\n]{0,20}:|\n", re.IGNORECASE | re.MULTILINE)
    nxt = other.search(text, m.end())          # searched in place: "^" must mean a real line start
    end = min(nxt.start() if nxt else len(text), m.end() + 240)
    return text[start:end]


def code_note(text, n, ref):
    """Facts about marker n in one note: marker mentioned (present / absent); material type and reflectance (correct /
    wrong / absent) against the final marker reference (marker_refs.json type and reflectance); a catalogue entry id
    written (correct / wrong / absent). Type = the first material word of the marker's segment (TYPE_WORDS);
    reflectance = matte words, else glossy words (a negated glossy word counts as matte)."""
    seg = marker_segment(text, n)
    if seg is None:
        return {"marker": "absent", "type": "absent", "reflectance": "absent", "entry": "absent"}
    low = seg.lower()
    first = None
    for t, pat in TYPE_WORDS:
        m = re.search(pat, low)
        if m and (first is None or m.start() < first[0]):
            first = (m.start(), t)
    gold_t = ref.get("type")
    t = "absent" if first is None or not gold_t else ("correct" if first[1] == gold_t else "wrong")
    matte = re.search(MATTE, low)
    glossy = re.search(GLOSSY, re.sub(MATTE, " ", low))
    said = "non_reflective" if matte and not glossy else "reflective" if glossy and not matte else None
    if matte and glossy:
        said = "non_reflective" if matte.start() < glossy.start() else "reflective"
    gold_r = ref.get("reflectance")
    r = "absent" if said is None or gold_r not in ("reflective", "non_reflective") else ("correct" if said == gold_r else "wrong")
    ids = set(re.findall(r"\b[a-z]+(?:_[a-z0-9]+)+\b", low)) & set(C.FINAL_ENTRIES)
    acc = set(ref.get("accepted") or ([ref["entry"]] if ref.get("entry") else []))
    e = "absent" if not ids else ("correct" if ids & acc else "wrong")
    return {"marker": "present", "type": t, "reflectance": r, "entry": e, "coded_type": first[1] if first else None,
            "coded_reflectance": said}


# ── human-parity splits (exploratory, scoring only) ───────────────
# A parity audit compared what the annotator had with what the models get. These splits are exploratory sensitivity
# rows: their own scores.json block ("parity") and report section, computed after everything else; nothing here enters
# the Holm list, the rank intervals, the comparisons, the BH list or any earlier key of scores.json. Sources (read only;
# a missing one skips its split and the notes say so):
PARITY_S2_EXPORT = C.ANN_S2                    # their Stage 2 export; tasks.layout = the markers and dots the site showed
PARITY_S2_LOG = C.DATA / "stage2/annotation_recheck_log.json"   # recheck.changes: the 2026-11-15 recheck (412 records)
PARITY_S2_SITE = C.SITE_L2 / "dataset.json"    # frame sides (every walk: frames 1-6 indoor, 7-12 exterior)
# Every Stage 1 point is treated alike, whatever its source (Stage 1 site, Stage 2 marker, boundary door): no Stage 1 split here separates points by source or by how they were annotated.
GLASS_WORDS = re.compile(r"glass|mirror", re.IGNORECASE)
PAINTED_UNION_RULE = "s1_merged_class_union:plaster or drywall"   # Stage 1 key physics.candidate_rule
PAINT_RULE_UNION = "painted_wall_or_ceiling_substrate_unseen"     # Stage 2 key tags.paint_rule (marker_refs rule)
HER_ENTRY_RULES = (None, "paint_with_named_substrate")            # the key is an entry they chose
D1_CONVENTION = ("sunlight", "rain")           # from-above FULLY OPEN channels whose labels follow a convention
S2P_PARITY_FIELDS = (("type", "reference_type", "bal"), ("entry", "reference_entry", "acc"),
                     ("middle", "reference_middle", "acc"))
PARITY_NOTE = ("Exploratory sensitivity rows from the human-parity audit: scoring only, no rerun; like-for-like "
               "subsets of what the annotator had. Not in the Holm list, the rank intervals, the comparisons or the BH "
               "list; every number above this section is unchanged by them.")
S2V_PARITY_LABEL = ("S2-V is not comparable to the annotator: they saw the projected dot in {dot} of their {vis} visible "
                    "frames (all walks; {dot_s} of {vis_s} on this split); Q-RS is the parity measure.")


def _read_json(path):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else None


def parity_inputs(keys):
    """Everything the parity splits read besides the keys:
      glass    Stage 1 points whose key material is glass, or whose raw label names glass or a mirror
      painted  Stage 1 points keyed by the painted-wall union ("plaster or drywall": physics.candidate_rule)
      across   {(walk, marker number): the site drew the marker's projected dot in a frame on the other side of the
               crossing} from their export's layout (markers[].observations, mesh projections) and the frame sides
      obs      {(walk, marker number): every frame number the site drew the marker's dot in}
      changed / asked   S2-A cell ids (item, field, None) they changed / was asked to recheck on 2026-11-15"""
    notes, sources = [], {}
    glass = {sid for sid, a in keys.s1.items()
             if a.get("material_label") == "glass" or GLASS_WORDS.search(str(a.get("human_material") or ""))}
    painted = {sid for sid, a in keys.s1.items() if a.get("material_label") == "plaster or drywall"
               or str((a.get("physics") or {}).get("candidate_rule") or "").startswith(PAINTED_UNION_RULE)}
    sources["glass"] = "Stage 1 key material_label glass, or their raw label (human_material) naming glass or a mirror"
    sources["painted_union"] = (f"Stage 1 key material_label 'plaster or drywall' (physics.candidate_rule {PAINTED_UNION_RULE}: "
                                "thermal band keyed by the union of final_common.PAINTED_WALL_ENTRIES, borderline)")
    # Stage 2: the markers and dots they saw
    export, site, log = _read_json(PARITY_S2_EXPORT), _read_json(PARITY_S2_SITE), _read_json(PARITY_S2_LOG)
    sides = {e["id"]: {f["id"]: f.get("side") for f in e.get("frames") or []} for e in (site or {}).get("episodes") or []}
    across, obs = {}, {}
    for e in (((export or {}).get("tasks") or {}).get("layout") or {}).get("episodes") or []:
        eid = e.get("episode_id")
        km_all = (keys.episodes.get(eid) or {}).get("markers") or {}
        for m in e.get("markers") or []:
            km = km_all.get(m.get("id"))
            if not km:
                continue
            frames = {o["frame_id"] for o in m.get("observations") or []} | ({m["anchor_frame"]} if m.get("anchor_frame") else set())
            fs = {f: (sides.get(eid) or {}).get(f) or ("exterior" if str(int(f[1:])) in EXTERIOR_IMAGES else "indoor")
                  for f in frames}
            across[(eid, km["number"])] = any(s != m.get("side") for s in fs.values())
            obs[(eid, km["number"])] = {int(f[1:]) for f in frames}
    if not across:
        notes.append(f"projected dots: {PARITY_S2_EXPORT} (tasks.layout) missing: S2-A / S2-P dot split and the S2-V count skipped")
    sources["projected_dot"] = (f"{PARITY_S2_EXPORT} tasks.layout.episodes[].markers[].observations (every frame the site "
                                f"drew the marker's mesh-projected dot in) with the frame sides of {PARITY_S2_SITE} "
                                "(frames[].side; fallback images 7-12 exterior); across = a dot frame on the other side of "
                                "the crossing (the model sees the marker only in its own side's frames)")
    changes = ((log or {}).get("recheck") or {}).get("changes") or (log or {}).get("changes") or []
    changed, asked = set(), set()
    for ch in changes:
        parts = str(ch.get("id")).split(":")
        if len(parts) != 6 or parts[1] != "exposure":
            continue
        eid, _, mid, d, cond, chan = parts
        km = ((keys.episodes.get(eid) or {}).get("markers") or {}).get(mid)
        if not km:
            continue
        cid = (f"A_exposure:{eid}:{d}:{cond}", f"marker_{km['number']}.{chan}", None)
        asked.add(cid)
        if ch.get("changed"):
            changed.add(cid)
    if not asked:
        notes.append(f"recheck: {PARITY_S2_LOG} (recheck.changes) missing: S2-A recheck split skipped")
    sources["recheck"] = (f"{PARITY_S2_LOG} recheck.changes (412 records): exposure records "
                          "<walk>:exposure:<marker>:<d>:<condition>:<sun|rain>; changed = their answer differs from the "
                          "10-24 export (64 cells over all walks); asked = every exposure cell they rechecked")
    sources["paint_rule"] = ("Stage 2 key P_surface tags.paint_rule (= stage2/marker_refs.json rule): their entry = no rule or "
                             "paint_with_named_substrate (the key is an entry they chose); paint rule = "
                             f"{PAINT_RULE_UNION} (the key is the gypsum / plaster union)")
    sources["d1_open"] = ("item direction d1 (from above) and condition open (FULLY OPEN); only the sunlight and rain "
                          "cells are dropped, air and visible_light kept")
    return {"glass": glass, "painted": painted,
            "across": across, "obs": obs, "changed": changed, "asked": asked, "notes": notes, "sources": sources}


def parity_s1_spec(exp, cells, P):
    """{group: {metric: (kind, cells, extra)}} of a Stage 1 experiment's parity subsets; kind: bal (acc_block with
    balanced accuracy), acc, recall (a proportion over the gold-reflective cells), hce (extra = the thermal cells)."""
    spec = {}
    if exp in ("S1-A", "S1-A2"):
        ref = by_field(cells, "reflectance")
        ng = [c for c in ref if c.item_id not in P["glass"]]
        spec["reflectance"] = {"all": ("bal", ref, None), "non_glass": ("bal", ng, None),
                               "reflective_recall_all": ("recall", [c for c in ref if c.gold == "reflective"], None),
                               "reflective_recall_non_glass": ("recall", [c for c in ng if c.gold == "reflective"], None)}
    else:
        tm, h = by_field(cells, "thermal_mass"), by_field(cells, "heat_capacity_estimate")
        pw = P["painted"]
        keep, only = (lambda cs: [c for c in cs if c.item_id not in pw]), (lambda cs: [c for c in cs if c.item_id in pw])
        spec["painted_union"] = {"thermal_all": ("acc", tm, None), "thermal_all_without": ("acc", keep(tm), None),
                                 "thermal_union_only": ("acc", only(tm), None),
                                 "heat_capacity_estimate": ("hce", h, tm), "heat_capacity_estimate_without": ("hce", keep(h), tm),
                                 "heat_capacity_estimate_union_only": ("hce", only(h), tm)}
    return spec


def parity_s2_spec(fam, cells, P, keys):
    """Parity subsets of S2-A (projected dot across the crossing; agreement subset without their recheck changes) and S2-P
    (projected dot; key source: their entry vs the paint rule)."""
    dot = lambda c: P["across"].get((c.walk, c.tags.get("marker")))
    spec = {}
    if fam == "A_exposure":
        agree = [c for c in cells if c.tags.get("geokey") == "agree"]
        if P["across"]:
            for k, v in (("yes", True), ("no", False)):
                spec[f"projected_dot:{k}"] = {"agreement_subset": ("bal", [c for c in agree if dot(c) is v], None),
                                              "annotator_key": ("bal", [c for c in cells if dot(c) is v], None)}
        if P["asked"]:
            spec["recheck"] = {"agreement_subset": ("bal", agree, None),
                               "without_changed": ("bal", [c for c in agree if c.cid not in P["changed"]], None),
                               "changed_only": ("acc", [c for c in agree if c.cid in P["changed"]], None),
                               "without_rechecked": ("bal", [c for c in agree if c.cid not in P["asked"]], None)}
        return spec

    def rule(c):
        tags = (keys.s2.get(c.item_id) or {}).get("tags") or {}
        if "paint_rule" in tags:
            return tags["paint_rule"]
        return ((keys.marker_refs.get(c.walk) or {}).get(str(c.tags.get("marker"))) or {}).get("rule")
    groups = [(f"key:{k}", t) for k, t in (("her_entry", lambda c: rule(c) in HER_ENTRY_RULES),
                                           ("paint_rule", lambda c: rule(c) == PAINT_RULE_UNION))]
    if P["across"]:
        groups = [(f"projected_dot:{k}", (lambda c, v=v: dot(c) is v)) for k, v in (("yes", True), ("no", False))] + groups
    for name, test in groups:
        spec[name] = {m: (kind, [c for c in by_field(cells, f) if test(c)], None) for m, f, kind in S2P_PARITY_FIELDS}
    return spec


def parity_channel_spec(cells, channel_of):
    """S2-B / Q-PA per channel: every cell, and for sunlight and rain without (and only) the d1 FULLY OPEN cells."""
    d1_open = lambda c: c.tags.get("direction") == "d1" and c.tags.get("condition") == "open"
    spec = {}
    for ch in CHANNELS:
        cs = [c for c in cells if channel_of(c) == ch]
        if not cs:
            continue
        m = {"all": ("bal", cs, None)}
        if ch in D1_CONVENTION:
            m["without_d1_open"] = ("bal", [c for c in cs if not d1_open(c)], None)
            m["d1_open_only"] = ("acc", [c for c in cs if d1_open(c)], None)
        spec[f"channel:{ch}"] = m
    return spec


def parity_key_summary(spec):
    """Key-only facts of every parity subset: cells, buildings, walks and the majority baseline on the same cells."""
    return {g: {m: {"cells": len(cs), "buildings": len({c.building for c in cs}), "walks": len({c.walk for c in cs if c.walk}),
                    "majority": majority_baseline(cs) if kind != "hce" and cs else None}
                for m, (kind, cs, _) in metrics.items()} for g, metrics in spec.items()}


def s2v_dot_counts(keys, P, split_only):
    """(frames with the projected dot, visible frames) over their S2-V answers: every exterior image they marked the
    indoor marker visible in, and whether the site drew the marker's dot there."""
    dot = vis = 0
    for iid, a in keys.s2.items():
        if a.get("family") != "V_reseen" or not (a.get("eligible") or {}).get("images"):
            continue
        if split_only and not keys.keep_building(keys.building(a["episode_id"])):
            continue
        frames = P["obs"].get((a["episode_id"], int(iid.rsplit(":", 1)[1])))
        if frames is None:
            continue
        for f in (a.get("gold") or {}).get("images") or []:
            if f != "none":
                vis += 1
                dot += int(f) in frames
    return dot, vis


# ── report ────────────────────────────────────────────────────────────────────
def fmt(x, pct=True):
    if x is None:
        return "—"
    if isinstance(x, dict):
        v = x.get("value", x.get("diff"))
        if v is None:
            return "—"
        ci = x.get("ci")
        s = f"{100 * v:.1f}" if pct else f"{v:.3f}"
        if ci:
            s += f" [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]" if pct else f" [{ci[0]:.3f}, {ci[1]:.3f}]"
        if x.get("flag"):
            s += "†"
        if ci and not (ci[0] - 1e-9 <= v <= ci[1] + 1e-9):
            s += "‡"
        return s
    return f"{100 * x:.1f}" if pct else f"{x:.3f}"


def report(res):
    L = ["# BLOCKMIND final scores", "",
         f"Split: **{res['split']}** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% "
         "hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster "
         "bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is "
         "for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / "
         "cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 "
         "and agreement in scores.json).", ""]
    for n in res["notes"]:
        L.append(f"> {n}")
    L.append("")
    for exp, block in res["experiments"].items():
        configs = block.get("configs") if isinstance(block, dict) else None
        if not configs:
            continue
        role = block.get("role") or S2_ROLES.get(exp)
        L += [f"## {exp}" + (f" ({role})" if role and role != "main" else ""), ""]
        if role and role != "main":
            L += [f"Role: {ROLE_NOTE.get(role, role)}.", ""]
        first = next(iter(configs.values()))
        cols = _main_columns(exp, first)
        if not cols:
            L += ["(see scores.json)", ""]
            continue
        L += ["| configuration | " + " | ".join(c for c, _ in cols) + " |", "|" + "---|" * (len(cols) + 1)]
        for label, r in configs.items():
            L.append(f"| {label} | " + " | ".join(fmt(_dig(r, path)) for _, path in cols) + " |")
        L += ["", count_line(configs, cols)]
        b = block.get("baselines") or {}
        parts = []
        for f, v in b.items():
            if isinstance(v, dict) and isinstance(v.get("majority"), dict):
                parts.append(f"{f}: majority ({v['majority'].get('value')}) {fmt(v['majority'].get('acc'))}, balanced "
                             f"{fmt(v['majority'].get('balanced'))}; frequency guessing {fmt((v.get('frequency') or {}).get('acc'))}, "
                             f"balanced {fmt((v.get('frequency') or {}).get('balanced'))}")
        if parts:
            L += ["", "Baselines on the same cells (key only): " + " · ".join(parts)]
        L.append("")
    if res["comparisons"]:
        L += ["## Pre-specified comparisons (each configuration vs the reference; Holm)", "",
              "| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |",
              "|---|---|---|---|---|---|---|---|---|"]
        for c in res["comparisons"]:
            ci, bci = c.get("ci"), c.get("boot_ci")
            L.append(f"| {c['experiment']} | {c['metric']} | {c['a']} | {c['b']} | {100 * c['diff']:+.1f} "
                     f"[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}] | {c['p']:.3f} | {c['p_holm']:.3f} | "
                     + (f"[{100 * bci[0]:+.1f}, {100 * bci[1]:+.1f}]" if bci else "—")
                     + f" | {_counts_text(c.get('n'), c.get('clusters'), c.get('walks'))} |")
        L.append("")
    if res["ranks"]:
        L += ["## Rank intervals (joint cluster bootstrap; main headlines only)", ""]
        for name, rb in res["ranks"].items():
            if rb:
                L.append(f"- {name} ({_counts_text(rb['cells'], rb['clusters'], rb.get('walks'), long=True)}): " + ", ".join(
                    f"{l} {v['rank_ci'][0]}–{v['rank_ci'][1]}" for l, v in sorted(rb["ranks"].items(), key=lambda kv: kv[1]["median_rank"])))
        L.append("")
    if res.get("cutoff_rates"):
        L += ["## Cut-off (max_tokens) rate per configuration and experiment", "",
              "| configuration · experiment | rows | cut off |", "|---|---|---|"]
        for k, v in res["cutoff_rates"].items():
            L.append(f"| {k} | {v['rows']} | {100 * v['cutoff']:.1f} |")
        L.append("")
    L += arms_report(res.get("robustness") or {})
    L.append("Everything else (subsets, keys, linked analyses, robustness, TsT audit, memory ladder and note audit) is in "
             "scores.json.")
    L += parity_report(res.get("parity"))
    return "\n".join(L) + "\n"


_REFL_COLS = [("refl. bal.", ("reflectance", "all", "balanced")), ("refl. bal., non-glass", ("reflectance", "non_glass", "balanced")),
              ("reflective recall", ("reflectance", "reflective_recall_all")),
              ("reflective recall, non-glass", ("reflectance", "reflective_recall_non_glass"))]
_PAINT_COLS = [("thermal all", ("painted_union", "thermal_all", "overall")),
               ("thermal all, without union", ("painted_union", "thermal_all_without", "overall")),
               ("thermal, union only", ("painted_union", "thermal_union_only", "overall")),
               ("in range", ("painted_union", "heat_capacity_estimate", "inside_range")),
               ("in range, without union", ("painted_union", "heat_capacity_estimate_without", "inside_range")),
               ("in range, union only", ("painted_union", "heat_capacity_estimate_union_only", "inside_range"))]
_CHANNEL_COLS = [c for ch in CHANNELS for c in (
    [(f"{ch} bal.", (f"channel:{ch}", "all", "balanced"))]
    + ([(f"{ch} bal., without d1 open", (f"channel:{ch}", "without_d1_open", "balanced")),
        (f"{ch}, d1 open only", (f"channel:{ch}", "d1_open_only", "overall"))] if ch in D1_CONVENTION else []))]
# (experiment, title, what the split compares, columns)
PARITY_TABLES = (
    ("S1-A", "reflectance without glass-keyed points", "Non-glass = key material not glass and their raw label naming no glass "
     "or mirror.", _REFL_COLS),
    ("S1-A2", "reflectance without glass-keyed points", "As S1-A, on the two-photo points.", _REFL_COLS),
    ("S1-P", "without the plaster-or-drywall points", "Plaster-or-drywall points are keyed by the painted-wall union "
     "(borderline: either band accepted); the heat-capacity number is scored against the union's range.", _PAINT_COLS),
    ("S1-P2", "without the plaster-or-drywall points", "As S1-P, on the two-photo points.", _PAINT_COLS),
    ("S2-A", "by projected dot across the crossing", "Dot across = the site drew the marker's projected dot in a frame "
     "on the other side of the crossing (they saw it there; the model sees the marker only on its own side).",
     [("agreement bal., dot across", ("projected_dot:yes", "agreement_subset", "balanced")),
      ("agreement bal., no dot across", ("projected_dot:no", "agreement_subset", "balanced")),
      ("annotator bal., dot across", ("projected_dot:yes", "annotator_key", "balanced")),
      ("annotator bal., no dot across", ("projected_dot:no", "annotator_key", "balanced"))]),
    ("S2-A", "agreement subset without their 2026-11-15 recheck changes", "Changed = cells whose answer they changed in the "
     "recheck (their recheck answers are the key); rechecked = every cell they were asked to recheck.",
     [("agreement bal.", ("recheck", "agreement_subset", "balanced")),
      ("without changed cells", ("recheck", "without_changed", "balanced")),
      ("changed cells only (acc)", ("recheck", "changed_only", "overall")),
      ("without any rechecked cell", ("recheck", "without_rechecked", "balanced"))]),
    ("S2-P", "by projected dot across the crossing", "As S2-A.",
     [("type, dot across", ("projected_dot:yes", "type", "overall")), ("type, no dot across", ("projected_dot:no", "type", "overall")),
      ("entry, dot across", ("projected_dot:yes", "entry", "overall")), ("entry, no dot across", ("projected_dot:no", "entry", "overall"))]),
    ("S2-P", "by key source", "Their entry = the key is an entry they chose (incl. a substrate they named under paint); paint "
     "rule = a painted wall or ceiling with the substrate unseen, keyed by the gypsum / plaster union.",
     [("type, their entry", ("key:her_entry", "type", "overall")), ("type, paint rule", ("key:paint_rule", "type", "overall")),
      ("entry, their entry", ("key:her_entry", "entry", "overall")), ("entry, paint rule", ("key:paint_rule", "entry", "overall")),
      ("middle, their entry", ("key:her_entry", "middle", "overall")), ("middle, paint rule", ("key:paint_rule", "middle", "overall"))]),
    ("S2-B", "channels without the d1 FULLY OPEN sunlight / rain cells", "From-above FULLY OPEN sunlight and rain follow a "
     "labelling convention (their labels: sunlight passes in every walk whatever the cover, rain in 2 of 48); air and "
     "visible_light unchanged.", _CHANNEL_COLS),
    ("Q-PA", "channels without the d1 FULLY OPEN cells", "As S2-B (Q-PA asks rain only from above, FULLY OPEN).",
     _CHANNEL_COLS),
)


ARMS = (("S1-A", "object_named", "S1-A with the object named (robustness subset)",
         "Their object name added to the prompt (as they knew it); main = the same points with no name. Plain accuracy on the same cells (not balanced)."),
        ("S1-P", "material_given", "S1-P from the material name alone (no photograph)",
         "Their material label as text, mean of 3 samples; main = the same points from the photograph. Plain accuracy on the same cells (not balanced)."))


def arms_report(rob):
    """Exploratory Stage 1 arms added after the freeze: variant vs main on the same cells, per field."""
    L = []
    for exp, key, title, what in ARMS:
        block = (rob.get(exp) or {}).get(key)
        if not block:
            continue
        L += [f"## {title} (exploratory)", "", what, "",
              "| configuration | field | cells | main | arm | arm - main |", "|---|---|---|---|---|---|"]
        for g, per in block.items():
            for label, vs in per.items():
                b = next(iter(vs.values()))
                L.append(f"| {label} | {g} | {b['cells']:,} | {fmt(b['main_acc'])} | {fmt(b['variant_acc'])} | "
                         f"{fmt(b['paired_diff'])} |")
        L.append("")
    return L


def parity_report(par):
    """The report's 'Human-parity splits (exploratory)' section (after every pre-existing section)."""
    if not par:
        return []
    exps = par.get("experiments") or {}
    L = ["", "## Human-parity splits (exploratory)", "", par.get("note") or PARITY_NOTE, ""]
    for n in par.get("notes") or []:
        L.append(f"> {n}")
    L.append("")
    for exp, title, what, cols in PARITY_TABLES:
        block = exps.get(exp) or {}
        configs = block.get("configs")
        if not configs:
            continue
        cols = [(n, p) for n, p in cols if any(_dig(r, p) is not None for r in configs.values())]
        if not cols:
            continue
        L += [f"### {exp}: {title}", "", what, "",
              "| configuration | " + " | ".join(c for c, _ in cols) + " |", "|" + "---|" * (len(cols) + 1)]
        for label, r in configs.items():
            L.append(f"| {label} | " + " | ".join(fmt(_dig(r, p)) for _, p in cols) + " |")
        L += ["", count_line(configs, cols)]
        base = []
        for name, p in cols:
            mj = _dig(block.get("subsets") or {}, (*p[:2], "majority"))
            if mj and p[-1] in ("overall", "balanced"):
                base.append(f"{name}: {mj.get('value')} {fmt(mj.get('acc' if p[-1] == 'overall' else 'balanced'))}")
        if base:
            L += ["", "Majority baseline on the same cells (key only): " + " · ".join(base)]
        L.append("")
    if exps.get("S2-V"):
        L += ["### S2-V", "", exps["S2-V"]["label"], ""]
    return L


def _counts_text(n, clusters, walks=None, long=False):
    """'1,748 / 84' (units / buildings) or '2,702 / 22 / 43' (units / buildings / walks)."""
    if n is None:
        return "—"
    n = int(round(n)) if isinstance(n, float) and float(n).is_integer() else n
    parts = [f"{n:,}" if isinstance(n, int) else str(n), str(clusters if clusters is not None else "—")]
    if walks:
        parts.append(str(walks))
    if long:
        return f"{parts[0]} units, {parts[1]} buildings" + (f", {parts[2]} walks" if len(parts) > 2 else "")
    return " / ".join(parts)


def _block_counts(r, path):
    """(units, buildings, walks) behind a report cell: the nearest dict on the path that carries counts (an acc_block:
    cells / clusters / walks; a proportion summary: n / clusters / walks; a set-score block: items)."""
    nodes = [r]
    for p in path:
        nodes.append(nodes[-1].get(p) if isinstance(nodes[-1], dict) else None)
    nodes = [d for d in reversed(nodes[1:]) if isinstance(d, dict)]
    for d in nodes:                          # an acc_block first (it carries the walks)
        if "cells" in d and "clusters" in d:
            return (d["cells"], d["clusters"], d.get("walks") or None)
    for d in nodes:
        if "n" in d and "clusters" in d:
            return (d["n"], d["clusters"], d.get("walks") or None)
    return None


def count_line(configs, cols):
    """One line under a table: the units / buildings (/ walks) behind every column; per configuration only when the
    configurations differ (the PDF: the number of walks / buildings beside every result)."""
    got = {name: {label: _block_counts(r, path) for label, r in configs.items()} for name, path in cols}
    walks = any(v and v[2] for g in got.values() for v in g.values())
    text = lambda v: _counts_text(v[0], v[1], (v[2] or "—") if walks else None)
    groups = defaultdict(list)
    for name, _ in cols:
        vals = {v for v in got[name].values() if v is not None}
        if not vals:
            continue
        if len(vals) == 1:
            txt = text(next(iter(vals)))
        elif len({v[1:] for v in vals}) == 1 and all(isinstance(v[0], (int, float)) for v in vals):
            lo, hi = min(v[0] for v in vals), max(v[0] for v in vals)       # only the unit count varies (e.g. numbers given)
            txt = text((f"{lo:,}–{hi:,}", *next(iter(vals))[1:])) + " (by configuration)"
        else:
            txt = "; ".join(f"{l} {text(v)}" for l, v in got[name].items() if v)
        groups[txt].append(name)
    if not groups:
        return ""
    head = "units / buildings / walks" if walks else "units / buildings"
    return f"Counts ({head}): " + " · ".join(f"{', '.join(names)}: {txt}" for txt, names in groups.items())


def _dig(d, path):
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


def _main_columns(exp, r):
    if exp in ("S1-A", "S1-A2"):
        return [("material", ("material", "overall")), ("material bal.", ("material", "balanced")),
                ("acc answered", ("material", "answered_acc")), ("coverage", ("material", "coverage")),
                ("lam.+plastic", ("material_laminate_plastic_merged", "overall")), ("original key", ("material_original_key", "overall")),
                ("eyes-off", ("material_eyes_off_True", "overall")), ("reflectance bal.", ("reflectance", "balanced")),
                ("reflective recall", ("reflective_recall",))]
    if exp in ("S1-P", "S1-P2"):
        return [("thermal (clear-cut)", ("thermal_clear_cut", "overall")), ("thermal bal.", ("thermal_clear_cut", "balanced")),
                ("thermal all", ("thermal_all", "overall")), ("coverage", ("thermal_clear_cut", "coverage")),
                ("porosity bal.", ("porosity_clear_cut", "balanced")), ("in range", ("heat_capacity_estimate", "inside_range"))]
    if exp == "S2-P":
        return [("type", ("reference_type", "overall")), ("type bal.", ("reference_type", "balanced")),
                ("entry", ("reference_entry", "overall")), ("middle", ("reference_middle", "overall")),
                ("reflectance bal.", ("reflectance", "balanced")), ("finish bal.", ("finish", "balanced")),
                ("shelter outdoor bal.", ("shelter_outdoor", "balanced")), ("coverage", ("reference_type", "coverage"))]
    if exp == "S2-O":
        return [(f, (f, "balanced")) for f in ("kind", "width", "see_through", "blocking", "state")] + [("opening score", ("opening_score",))]
    if exp == "S2-A":
        return [("agreement subset bal.", ("agreement_subset", "balanced")), ("annotator bal.", ("annotator_key", "balanced")),
                ("geometry bal.", ("geometry_key", "balanced")), ("side-rule-violating bal.", ("side_rule_violating", "balanced")),
                ("pass^3", ("annotator_key", "pass_all")), ("coverage", ("annotator_key", "coverage")),
                ("undecidable: not_sure", ("undecidable", "not_sure_correct"))]
    if exp == "S2-B":
        return [("exact set", ("exact_set", "overall"))] + [(f"{ch} bal.", ("channels", ch, "balanced")) for ch in CHANNELS]
    if exp in ("S2-C",) or "pair_strict" in r:
        return [("pair strict", ("pair_strict",)), ("items", ("items", "overall")), ("items bal.", ("items", "balanced")),
                ("clear pairs", ("pair_strict_clear",)), ("near-tie pairs", ("pair_strict_near_tie",))]
    if exp == "S2-D":
        return [("bal.", ("all", "balanced")), ("acc", ("all", "overall")), ("coverage", ("all", "coverage"))]
    if exp == "S2-V":
        return [("exact set", ("exact_set", "overall")), ("any visible bal.", ("any_visible", "balanced")),
                ("per image bal.", ("per_image", "balanced")), ("F1", ("set_scores", "f1"))]
    if exp.startswith("Q-"):
        cond = "photos" if "photos" in r else next(iter(r), None)
        if cond is None:
            return None
        base = [("acc", (cond, "all", "overall")), ("bal.", (cond, "all", "balanced")), ("majority vote", (cond, "all", "majority")),
                ("pass^3", (cond, "all", "pass_all")), ("coverage", (cond, "all", "coverage"))]
        if "pair_strict" in (r.get(cond) or {}):
            base.insert(0, ("pair strict", (cond, "pair_strict")))
        if "pair_strict_by_stereotype" in (r.get(cond) or {}):           # Q-SH
            base.insert(1, ("pair strict, stereotype-controlled", (cond, "pair_strict_by_stereotype", "stereotype_controlled")))
        if "diverging_items_both_fields" in (r.get(cond) or {}):        # Q-GD headline; "acc" = every item and field
            base.insert(0, ("diverging items, both right", (cond, "diverging_items_both_fields")))
            base.insert(1, ("diverging: sun", (cond, "diverging_sun", "overall")))
            base[2] = ("acc (all items)", (cond, "all", "overall"))
        if "exact_answer" in (r.get(cond) or {}):                       # Q-PO / Q-DS: main = derived field
            base.append(("exact answer", (cond, "exact_answer", "overall")))
        if "text" in r:
            base.append(("text only", ("text", "all", "overall")))
        return base
    return None


# ── power ─────────────────────────────────────────────────────────────────────
def headline_cells(keys):
    """{headline name: (units, role)} of every experiment on a split. role "main" = a pre-specified headline (H: Holm
    list, rank intervals); the other roles (descriptive, diagnostic, control, probe) are listed for their power only.
    Names equal the names Scorer.headline registers, so the trial run's discordance is found by name."""
    s1a, s1p = s1_cells(keys, "S1-A"), s1_cells(keys, "S1-P")
    out = {"S1-A: material accuracy (15 options)": (by_field(s1a, "material"), "main"),
           "S1-A: reflectance balanced accuracy": (by_field(s1a, "reflectance"), "main"),
           "S1-P: thermal band balanced accuracy (clear-cut)": ([c for c in by_field(s1p, "thermal_mass") if c.tags.get("clear_cut")], "main"),
           "S1-P: porosity balanced accuracy (clear-cut)": ([c for c in by_field(s1p, "porosity") if c.tags.get("clear_cut")], "main"),
           "S2-P: material type accuracy": (by_field(s2_cells(keys, "P_surface"), "reference_type"), "main"),
           "S2-A: balanced accuracy on the key-agreement subset": ([c for c in s2_cells(keys, "A_exposure") if c.tags.get("geokey") == "agree"], "main"),
           "S2-D: balanced accuracy": (s2_cells(keys, "D_same_type"), "main"),
           "S2-O: opening fields (diagnostic)": (s2_cells(keys, "P_opening"), "diagnostic"),
           "S2-M: recall material type from own notes (M_note, every round)":
               ([c for c in by_field(s2_cells(keys, "M_recall"), "reference_type")
                 for _ in (keys.s2_items.get(c.item_id, {}).get("rounds") or [None])], "main")}
    for fam in sorted({Q_ALIAS.get(k["family"], k["family"]) for k in keys.q.values()}):
        exp, role = C.Q_FAMILIES[fam]
        name, units = q_headline_units(fam, q_cells(keys, fam))
        if isinstance(units, dict):            # groups (pairs, Q-GD items): one unit per group
            units = [cs[0] for cs in units.values()]
        out[f"{exp}: {name}" + ("" if role == "main" else f" ({role})")] = (units, role)
    return {k: v for k, v in out.items() if v[0]}


def headline_units(keys):
    """Building of every unit of every headline on a split (the structure the power simulation uses)."""
    return {k: [c.building for c in units] for k, (units, _) in headline_cells(keys).items()}


def power(runs, data, out, threshold=0.15, sims=400, B=400, default_discord=0.25, default_icc=0.05, m_comparisons=None,
          allow_fallback=False):
    """Smallest difference between two configurations each headline can detect (power 0.8, paired cluster bootstrap,
    alpha 0.05 / m: the first Holm step), on the test split's cluster structure, with the discordance and ICC of the
    paired outcome estimated from the trial run on the dev split (median over configuration pairs); a headline whose
    detectable difference exceeds the threshold is descriptive only."""
    dev = Scorer(Keys(data, "dev", allow_fallback), Predictions(discover(runs)))
    dev.run(("s1", "s2", "q"), parity=False)
    test_cells = headline_cells(Keys(data, "test", allow_fallback))
    test_units = {k: [c.building for c in units] for k, (units, _) in test_cells.items()}
    h_names = [k for k, (_, role) in test_cells.items() if role == "main"]
    labels = dev.p.labels
    # m = size of the Holm list: (configurations - 1) x the H headlines (descriptive, diagnostic, control and probe
    # headlines are not tested)
    m = m_comparisons or max(1, (len(labels) - 1) * len(h_names))
    rows_ = {}
    for name, sizes_b in test_units.items():
        est = []
        if name in dev.heads:
            cells, sbl, key, _ = dev.heads[name]
            ls = [l for l in sbl if sbl[l]]
            answered = lambda sc_, c: "statuses" not in sc_[c.cid] or any(st != "missing" for st in sc_[c.cid]["statuses"])
            for a_, b_ in itertools.combinations(ls, 2):
                # only cells both configurations actually answered (a trial run on other items must not look concordant)
                cs = [c for c in cells if c.cid in sbl[a_] and c.cid in sbl[b_] and answered(sbl[a_], c) and answered(sbl[b_], c)]
                if len(cs) >= 10:
                    est.append(S.estimate_discord_icc([sbl[a_][c.cid][key] for c in cs], [sbl[b_][c.cid][key] for c in cs],
                                                      [c.building for c in cs]))
        disc = float(np.median([e[0] for e in est])) if est else default_discord
        icc = float(np.median([e[1] for e in est])) if est else default_icc
        sizes = list(Counter(sizes_b).values())
        pc = S.power_curve(sizes, max(disc, 0.02), icc, sims=sims, B=B, m_comparisons=m)
        role = test_cells[name][1]
        rows_[name] = {**pc, "role": role, "in_holm_list": role == "main",
                       "trial_pairs": len(est), "source": "trial run (dev)" if est else "default (no trial estimate)",
                       "descriptive_only": bool(role != "main" or pc["mdd80"] is None or pc["mdd80"] > threshold)}
        print(f"{name}: MDD80 {pc['mdd80']} (clusters {pc['clusters']}, units {pc['items']}, discordance {disc:.2f}, ICC {icc:.2f})", flush=True)
    res = {"threshold": threshold, "alpha_per_test": 0.05 / m, "comparisons_m": m, "configs": labels, "headlines": rows_}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=_json_default) + "\n")
    L = ["# Power: smallest detectable paired difference per headline", "",
         f"Trial run on the dev split ({', '.join(labels) or 'no configurations'}); test-split structure; paired cluster "
         f"bootstrap at alpha 0.05 / {m} (first Holm step); {sims} simulations x {B} resamples per difference; power 0.8. "
         f"Descriptive-only threshold: {100 * threshold:.0f} points.", "",
         f"m = (configurations - 1) x {len(h_names)} H headlines; headlines of another role are not in the Holm list and "
         "are descriptive whatever their power.", "",
         "| headline | role | buildings | units | discordance | ICC | source | smallest detectable difference | descriptive only |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, r in rows_.items():
        L.append(f"| {name} | {r['role']} | {r['clusters']} | {r['items']} | {r['discordance']:.2f} | {r['icc']:.2f} | {r['source']} | "
                 f"{'>' + str(int(100 * max(d for d, _ in r['curve']))) if r['mdd80'] is None else round(100 * r['mdd80'])} | "
                 f"{'yes' if r['descriptive_only'] else 'no'} |")
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    print(out.with_suffix(".md"))
    return res


# ── command line ────────────────────────────────────────────────────────


def main(argv=None):
    global BOOT_CHECK, BALANCED_ALL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--runs", nargs="+", required=True, help="run directories or roots containing them")
    s.add_argument("--out", required=True)
    s.add_argument("--data", default=str(C.DATA))
    s.add_argument("--split", default="test", choices=("test", "dev", "all"))
    s.add_argument("--reference", help="reference configuration for the pre-specified comparisons")
    s.add_argument("--stages", default="s1,s2,q")
    s.add_argument("--allow-fallback", action="store_true", help="score on the frozen keys where a final key is missing "
                                                                  "(development only; the report says so)")
    s.add_argument("--no-bootstrap", action="store_true", help="skip the bootstrap checks (quick development runs only)")
    s.add_argument("--balanced-all", action="store_true", help="every accuracy balanced over the key's classes (see "
                                                                 "BALANCED_ALL)")
    pw = sub.add_parser("power", help="smallest detectable difference per headline from the trial run (dev split)")
    pw.add_argument("--runs", nargs="+", required=True)
    pw.add_argument("--data", default=str(C.DATA))
    pw.add_argument("--out", required=True)
    pw.add_argument("--threshold", type=float, default=0.15, help="descriptive-only threshold (difference, 0-1)")
    pw.add_argument("--sims", type=int, default=400)
    pw.add_argument("--comparisons", type=int, help="size of the Holm list (default: from the trial run)")
    pw.add_argument("--allow-fallback", action="store_true", help="frozen keys where a final key is missing (development)")
    a = ap.parse_args(argv)
    if a.cmd == "power":
        BOOT_CHECK = False
        power(a.runs, a.data, a.out, a.threshold, a.sims, m_comparisons=a.comparisons, allow_fallback=a.allow_fallback)
        return
    BOOT_CHECK = not a.no_bootstrap
    BALANCED_ALL = a.balanced_all
    keys = Keys(a.data, a.split, a.allow_fallback)
    preds = Predictions(discover(a.runs))
    res = Scorer(keys, preds, a.reference).run(tuple(a.stages.split(",")))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scores.json").write_text(json.dumps(res, indent=1, default=_json_default) + "\n")
    (out / "report.md").write_text(report(res))
    print(out / "report.md")


def _json_default(o):
    if isinstance(o, (set, frozenset, tuple)):
        return sorted(o, key=str) if isinstance(o, (set, frozenset)) else list(o)
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


if __name__ == "__main__":
    main()
