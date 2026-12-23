#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the final answer keys of Stage 1 and Stage 2, changed by rule only.

Every change to a key cell is made by a written rule from the annotator's labels, the catalogue and the sourced range
table, never from model outputs; each changed cell is a row of key_changes.jsonl (date, stage, item, field, old, new,
rule) and the original keys are written beside the final ones, so every result can be reported on both.

Stage 1 (data/stage1_points, 1,934 points) -> data/benchmark/stage1/
  items.jsonl             the v6 ring items unchanged except "split" (final dev / test from splits.json); points in
                          qc/removals.json "stage1" are dropped; image paths unchanged, nothing copied
  answers_original.jsonl  the v6 answers, byte for byte
  answers.jsonl           final key (schema in docs/BENCHMARK.md):
    material   15 merged options (final_common.s1_material); a Stage 2 marker excluded only for
               coating_without_named_substrate whose object (their Stage 2 object_name) is a wall or ceiling ->
               "plaster or drywall" (paint rule), physics candidates = union of the candidates Stage 1 uses for
               "drywall" and "plaster"; other paint stays unscored. A marker excluded only because its category was
               outside the frozen per-object option list is scored (the final prompt lists all 15 options).
               Secondary: laminate and plastic merged (final_common.S1_LAMINATE_PLASTIC).
    thermal    union of the published vhc ranges (catalogue_ranges.json) over the candidate entries; accepted bands =
               final_common.bands_touched(union) (two bands = borderline, either counts); eligibility as before (the
               frozen catalogue eligibility, i.e. candidate classes agree, plus point-level exclusions).
    heat_capacity_estimate  numeric gold: the union range and the catalogue values of the candidates.
    porosity   consensus of porosity_final over the candidates (ineligible when they disagree); borderline flag.
    merged classes (2026-12-10, audit C1)  a point whose final option is a merged class is keyed for all three on the
               union of the class's member entries (plaster or drywall = final_common.PAINTED_WALL_ENTRIES; paper or
               wallpaper has none mapped), not on their unmerged label; change rows dated 2026-12-10 (S1_MERGED_CLASS_ENTRIES).
Stage 2 (data/stage2_walks, 2,296 items; key from
annotations/annotator_1_stage2.json) -> data/benchmark/stage2/
  answers_original.jsonl  the frozen key, byte for byte;  answers.jsonl the final key;  answers_geokey.jsonl the final
  rules on the ray-traced exposure key;  answers_vgeo.jsonl a geometric second key for V_reseen;  facts.json,
  marker_refs.json (per-marker final references), oracle_notes.json (M_oracle / M_oracle_plain notes, final wording).
  Every item is re-derived from the export twice: with the frozen rules (must reproduce answers_original exactly) and
  with the final rules (paint rule on entries and types, range relations for C, undecidable exposure cells, door-state
  flags, QC removals).

  python scripts/final_keys.py check      # invariants on the shipped keys (the builders' inputs are not released)
Inputs from other agents: qc/removals.json, qc/door_state_flags.json, catalogue_ranges.json; --root / --qc-dir /
--ranges / --splits point a test build elsewhere (never at the official directories).
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import glob
import json
from pathlib import Path
import shutil
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
from blockmind.level2 import spec  # noqa: E402

DATE = "2026-12-09"
# A merged Stage 1 material option stands for every member entry, so its physics key
# (thermal mass, porosity, heat-capacity range) is the union over the member entries, never their unmerged label (which a
# photo cannot show). "plaster or drywall" = the Stage 2 painted-wall set final_common.PAINTED_WALL_ENTRIES (gypsum_board
# and the 5 plaster entries; eifs_stucco out). "paper or wallpaper": no catalogue entry maps to it (the frozen
# physics_reference has "No wallpaper entry", nothing maps "paper"; the only paper product, shoji_screen_washi, is a
# screen of type "other"), so its points keep no candidates and stay physics-unscored. Applied after the 2026-12-09
# rules; its change rows are dated 2026-12-10 with old = the 2026-12-09 key value.
DATE_MERGED = "2026-12-10"
MERGED_RULE = "s1_merged_class_union"
S1_MERGED_CLASS_ENTRIES = {"plaster or drywall": tuple(C.PAINTED_WALL_ENTRIES), "paper or wallpaper": ()}
SITE_TASKS = C.SITE_L2 / "collection-tasks.json"
RAYCAST_OMNI = NEW / "data/raytraced_exposure"

NS = spec.NOT_SURE
ND = spec.ND
PAINT_REASON = "coating_without_named_substrate"
OPTION_REASON = "broad_category_not_in_frozen_object_options"   # a frozen per-object option list; the final prompt lists all 15
# frozen physics reasons that the final rules replace (candidate disagreement is decided by the new porosity consensus;
# porosity_final is defined for the bulk substrate, so a legacy label describing the coating no longer applies)
REPLACED_PHYSICS_REASONS = {"candidate_labels_disagree", "candidate_value_describes_wrong_layer_or_quantity"}
QC_METADATA = {"schema", "protocol", "created_at", "date", "notes", "note", "sources", "inputs", "counts", "summary", "meta",
               "rules", "code_sha256", "version"}
QC_IGNORED = {"question_items"}          # v5 reference question sets: the question builder rebuilds them
QC_INFO = {"doubtful_kept", "cross_stage", "created", "notes", "inputs_sha256"}   # QC agent's information, recorded
DOOR_UNDECIDED = {"uncertain", "not_visible"}     # door_state_flags values that are not a state
ACCEPTED_FIELDS = {"P_surface": ["reference_entry"], "M_recall": ["reference_entry"], "P_opening": ["state"]}
# Gold of an accepted field: the one value when exactly one is accepted, the list when several are, None when none;
# row["accepted"][field] always holds the list (correct = prediction in the list).
SCENARIO_FAMILIES = ("A_exposure", "B_passage", "M_applyA")
MARKER_KEYS = ("marker", "marker_a", "marker_b", "partner")
MARKER_REF_FIELDS = ("entry", "accepted", "type", "rule", "finish", "reflectance", "shelter", "side", "frames",
                     "object_name", "anchor_frame", "vhc_range", "sr_range", "sr_note", "porosity_final")
# porosity_final is kept in the range table by the catalogue's convention but is not meaningful here (range table's
# note): such a candidate makes porosity unscored
POROSITY_NOT_MEANINGFUL = {"water_surface": "porosity is not meaningful for a liquid"}
PAINTED_SR_NOTE = ("painted surface: its solar reflectance is the paint colour's, not the substrate entry's "
                   "(sr_range withheld)")
HIT_OPTIONS = ("hit", "not_hit")


# ── io ────────────────────────────────────────────────────────────────────────
def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def write_jsonl(path, records):
    Path(path).write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in records))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def refuse_nonempty(path):
    path = Path(path)
    if path.exists() and (path.is_file() or any(path.iterdir())):
        raise SystemExit(f"{path} exists and is not empty; refusing to overwrite")


def file_record(path):
    return {"path": str(Path(path).resolve()), "sha256": C.sha256_file(path)}


def code_record():
    return {str(Path(p).resolve()): C.sha256_file(p) for p in (Path(__file__), Path(C.__file__), Path(spec.__file__))}


def norm(value):
    """Key values compared as sorted lists: "x" and ["x"] are the same value, None and [] are no value."""
    if isinstance(value, list):
        return sorted(value, key=json.dumps)
    return [] if value is None else [value]


# ── inputs from other agents ──────────────────────────────────────────────────
RANGE_WARNINGS = {}     # path -> flags in catalogue_ranges.json that disagree with the rules here (recorded, not fatal)


def load_ranges(path):
    """catalogue_ranges.json (schema final_common.RANGES_SCHEMA). Values the keys use (vhc_range, sr_range,
    porosity_final) must be present and well formed for every final entry; a vhc_borderline flag that disagrees with
    final_common.bands_touched, or a missing porosity_borderline (read as false), is recorded in RANGE_WARNINGS."""
    doc = json.loads(Path(path).read_text())
    entries = doc["entries"]
    catalogue = json.loads(C.HIERARCHY.read_text())["materials"]
    missing = sorted(set(C.FINAL_ENTRIES) - set(entries))
    unknown = sorted(set(entries) - set(catalogue))
    if missing or unknown:
        raise SystemExit(f"{path}: entries missing {missing}, unknown {unknown}")
    bad, warn = [], []
    for e in C.FINAL_ENTRIES:
        r = entries[e]
        ok = {}
        for f in ("vhc_range", "sr_range"):
            v = r.get(f)
            ok[f] = isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                                for x in v) and v[0] <= v[1]
            if not ok[f]:
                bad.append(f"{e}.{f}={v!r}")
        if r.get("porosity_final") not in ("non-porous", "semi-porous", "porous"):
            bad.append(f"{e}.porosity_final={r.get('porosity_final')!r}")
        if ok["vhc_range"]:
            touched = C.bands_touched(*r["vhc_range"])
            if bool(r.get("vhc_borderline")) != (len(touched) > 1):
                warn.append(f"{e}: vhc_borderline={r.get('vhc_borderline')} but {r['vhc_range']} touches {touched}")
        if not isinstance(r.get("porosity_borderline"), bool):
            warn.append(f"{e}: porosity_borderline={r.get('porosity_borderline')!r} (read as false)")
    if bad:
        raise SystemExit(f"{path}: malformed range entries:\n  " + "\n  ".join(bad))
    RANGE_WARNINGS[str(Path(path).resolve())] = warn
    if warn:
        print(f"warning: {len(warn)} range flags disagree with the rules here (see the manifest)", file=sys.stderr)
    return entries


def load_qc(qc_dir):
    """qc/removals.json and qc/door_state_flags.json, normalised.

    removals: {"stage1": {sample_id: reason}, "stage2_markers": {"<episode>:<marker id or number>": reason},
               "stage2_items": {item_id: reason}, "stage2_episodes": {episode: reason},
               "stage2_cells": {item_id: {cell: reason}}}; a removal value may also be a list of ids or of
               {"id"/"sample_id"/"item_id"/..., "reason"} objects. "question_items" (v5 reference question sets, rebuilt
               by the question builder) is read and ignored; the QC agent's informational sections (QC_INFO) are kept
               for the manifest; any other non-empty section is refused.
    door flags: {episode: {"changes", "states": {frame: state or "uncertain" / "not_visible"}, ...}}."""
    qc_dir = Path(qc_dir)
    removals = json.loads((qc_dir / "removals.json").read_text())
    flags = json.loads((qc_dir / "door_state_flags.json").read_text())
    known = {"stage1", "stage2_markers", "stage2_items", "stage2_episodes"}
    out = {k: {} for k in known}
    out.update({"stage2_cells": {}, "ignored": {}, "info": {}})
    for key, value in removals.items():
        if key == "stage2_cells":
            if not isinstance(value, dict) or not all(isinstance(v, dict) and v and all(isinstance(r, str) for r in v.values())
                                                      for v in value.values()):
                raise SystemExit("removals.json stage2_cells: expected {item_id: {cell: reason}}")
            out["stage2_cells"] = {str(k): dict(v) for k, v in value.items()}
            continue
        if key in QC_IGNORED:
            out["ignored"][key] = len(value) if hasattr(value, "__len__") else value
            continue
        if key not in known:
            if key in QC_INFO:
                out["info"][key] = len(value) if isinstance(value, (dict, list)) else value
                continue
            if key.startswith("_") or key in QC_METADATA or not isinstance(value, (dict, list)) or not value:
                continue
            raise SystemExit(f"removals.json: unknown non-empty section {key!r}; known {sorted(known | {'stage2_cells'})}")
        if isinstance(value, dict):
            for k, v in value.items():
                out[key][str(k)] = v if isinstance(v, str) else json.dumps(v, sort_keys=True)
        elif isinstance(value, list):
            for v in value:
                if isinstance(v, str):
                    out[key][v] = "qc removal"
                elif isinstance(v, dict):
                    ident = next((v[f] for f in ("id", "sample_id", "item_id", "marker", "episode_id") if f in v), None)
                    if ident is None:
                        raise SystemExit(f"removals.json {key}: entry without an id: {v}")
                    if key == "stage2_markers" and "episode_id" in v and ("marker" in v or "marker_id" in v):
                        ident = f"{v['episode_id']}:{v.get('marker', v.get('marker_id'))}"
                    out[key][str(ident)] = v.get("reason", "qc removal")
                else:
                    raise SystemExit(f"removals.json {key}: cannot read entry {v!r}")
        else:
            raise SystemExit(f"removals.json {key}: expected an object or a list")
    door = {}
    for eid, f in flags.get("episodes", flags).items():
        if not eid.startswith("scene_"):
            continue            # metadata
        if not isinstance(f, dict):
            raise SystemExit(f"door_state_flags.json {eid}: expected an object")
        states = {str(k): v for k, v in (f.get("states") or {}).items()}
        bad = sorted(set(states.values()) - set(spec.STATE) - DOOR_UNDECIDED - {None})
        if bad:
            raise SystemExit(f"door_state_flags.json {eid}: states outside {spec.STATE} / {sorted(DOOR_UNDECIDED)}: {bad}")
        door[eid] = {"changes": bool(f.get("changes")), "states": states,
                     **{k: v for k, v in f.items() if k not in ("changes", "states")}}
    return out, door


def door_states(flag):
    """The decidable door states a QC flag records (uncertain / not visible images left out)."""
    return {s for s in (flag or {}).get("states", {}).values() if s in spec.STATE and s != NS}


def load_splits(path):
    s = json.loads(Path(path).read_text())
    if s.get("protocol") != C.PROTOCOL:
        raise SystemExit(f"{path}: not a {C.PROTOCOL} splits file")
    return s


# ── Stage 1 rules ─────────────────────────────────────────────────────────────
def s1_source(sample_id):
    return {"hp_": "stage1", "l2s": "level2_surface", "l2b": "level2_boundary"}[sample_id[:3]]


def stage2_surfaces():
    """{(episode_id, marker_id): surface answers} from the Stage 2 complete export."""
    export = json.loads(C.ANN_S2.read_text())
    return {(e["episode_id"], mid): s for e in export["episodes"] for mid, s in e["answers"]["surfaces"].items()}


def s1_material_key(a, s2_object=None):
    """Final material key of one Stage 1 answer row: (label, eligible, rule, reasons).

    s2_object is their Stage 2 object_name for a Stage 2-derived point (the paint rule decides on it)."""
    reasons = list(a["exclusion_reasons"])
    if reasons == [PAINT_REASON]:
        if not a["sample_id"].startswith("l2s_"):
            raise ValueError(f"{a['sample_id']}: paint exclusion outside the Stage 2 markers")
        obj = (s2_object or "").strip().lower()
        if obj != (a.get("human_object") or "").strip().lower():
            raise ValueError(f"{a['sample_id']}: Stage 1 object {a.get('human_object')!r} != Stage 2 object {s2_object!r}")
        if obj in C.WALL_CEILING:
            return "plaster or drywall", True, "paint_rule:painted_wall_or_ceiling_substrate_unseen", []
        return None, False, None, reasons + ["paint_rule:paint_substrate_unseen_not_wall_or_ceiling"]
    if reasons == [OPTION_REASON] and a["material_label"]:
        return C.s1_material(a["material_label"]), True, "frozen_object_options_not_in_final_prompt", []
    label = C.s1_material(a["material_label"])
    rule = "s1_merge" if label != a["material_label"] else None
    return label, bool(a["eligible_material"]), rule, reasons


def s1_paint_group(answers):
    """The candidates Stage 1 uses for its "drywall" and "plaster" labels (human Stage 1 points), and whether thermal
    mass is eligible and agreed for both (the frozen catalogue rule for the merged label)."""
    keys, elig, labels = [], [], set()
    for label in ("drywall", "plaster"):
        sets = Counter(tuple(a["physics"]["candidate_keys"]) for a in answers
                       if a["sample_id"].startswith("hp_") and a["material_label"] == label)
        if len(sets) != 1:
            raise SystemExit(f"Stage 1 '{label}' points use {len(sets)} candidate sets: {sets}")
        keys += [k for k in next(iter(sets)) if k not in keys]
        pts = [a for a in answers if a["sample_id"].startswith("hp_") and a["material_label"] == label]
        elig += [a["physics"]["thermal_mass"]["eligible"] for a in pts]
        labels |= {a["physics"]["thermal_mass"]["label"] for a in pts}
    if set(keys) & ({"eifs_stucco"} | set(C.PAINT_ENTRIES)):
        raise SystemExit(f"Stage 1 painted-wall candidates include eifs_stucco or a paint entry: {keys}")
    return {"keys": keys, "thermal_eligible": all(elig) and len(labels) == 1,
            "thermal_label": labels.pop() if len(labels) == 1 else None}


def s1_thermal(orig, keys, ranges, catalogue, *, eligible, original_label):
    rng = C.union_range(keys, "vhc_range", ranges) if keys else None
    reasons = []
    if eligible and rng is None:
        eligible, reasons = False, ["no_published_range"]
    accepted = C.bands_touched(*rng) if rng else []
    values = [catalogue[k].get("vhc_value_MJm3K") for k in keys]
    thermal = {"eligible": eligible, "accepted": accepted if eligible else [],
               "label": accepted[0] if eligible and len(accepted) == 1 else None,
               "borderline": eligible and len(accepted) > 1, "clear_cut": eligible and len(accepted) == 1,
               "vhc_range": rng, "original_label": original_label, "original_eligible": orig["eligible"],
               "reasons": reasons if not eligible else []}
    if not eligible and not reasons:
        thermal["reasons"] = list(orig["reasons"]) or ["point_or_mapping_exclusion"]
    hce = {"eligible": eligible, "range": rng, "catalogue_values": values,
           "catalogue_range": [min(values), max(values)] if values and None not in values else None,
           "unit": "MJ/(m3.K)"}
    return thermal, hce


def s1_porosity(orig, keys, ranges, *, blockers):
    values = {k: ranges.get(k, {}).get("porosity_final") for k in keys}
    labels = set(values.values())
    if blockers:
        eligible, label, reasons = False, None, sorted(blockers)
    elif set(keys) & set(POROSITY_NOT_MEANINGFUL):
        eligible, label, reasons = False, None, ["porosity_not_meaningful"]
    elif not keys:
        eligible, label, reasons = False, None, ["no_candidate_entries"]
    elif None in labels:
        eligible, label, reasons = False, None, ["porosity_final_missing"]
    elif len(labels) > 1:
        eligible, label, reasons = False, None, ["porosity_final_disagree"]
    else:
        eligible, label, reasons = True, labels.pop(), []
    borderline = eligible and any(ranges[k].get("porosity_borderline") for k in keys)
    return {"eligible": eligible, "label": label, "borderline": borderline, "clear_cut": eligible and not borderline,
            "candidate_values": values, "original_label": orig["label"], "original_eligible": orig["eligible"],
            "reasons": reasons}


def physics_blockers(a, paint_rule_applied):
    """Point- or mapping-level exclusions that keep both physics dimensions unscored under the final rules."""
    if paint_rule_applied:
        return set()
    blockers = set()
    for dim in ("thermal_mass", "porosity"):
        p = a["physics"][dim]
        blockers |= set(p["reasons"]) - REPLACED_PHYSICS_REASONS
        if p["catalogue_eligible"] and not p["eligible"]:
            blockers.add("point_level_exclusion")
    return blockers


def stage1_final_row(a, *, split, eyes_off, s2_object, group, ranges, catalogue):
    label, m_ok, m_rule, reasons = s1_material_key(a, s2_object)
    paint = m_rule == "paint_rule:painted_wall_or_ceiling_substrate_unseen"
    ph = a["physics"]
    keys = list(group["keys"]) if paint else list(ph["candidate_keys"])
    if paint:
        t_eligible, t_label = group["thermal_eligible"], group["thermal_label"]
    else:
        t_eligible, t_label = bool(ph["thermal_mass"]["eligible"]), ph["thermal_mass"]["label"]
    thermal, hce = s1_thermal(ph["thermal_mass"], keys, ranges, catalogue, eligible=t_eligible, original_label=t_label)
    porosity = s1_porosity(ph["porosity"], keys, ranges, blockers=physics_blockers(a, paint))
    row = {"sample_id": a["sample_id"], "scene_id": a["scene_id"], "task_id": a["task_id"], "point_id": a["point_id"],
           "split": split, "source": s1_source(a["sample_id"]), "data_source": "matterport3d", "eyes_off": eyes_off,
           "object_name": a["object_name"], "human_object": a.get("human_object"), "human_material": a["human_material"],
           "material_label": label, "material_label_original": a["material_label"],
           "material_label_laminate_plastic": C.S1_LAMINATE_PLASTIC if label in ("laminate", "plastic") else label,
           "eligible_material": m_ok, "material_rule": m_rule,
           "reflectance": a["reflectance"], "eligible_reflectance": bool(a["eligible_reflectance"]),
           "exclusion_reasons": reasons, "exclusion_reasons_original": list(a["exclusion_reasons"]),
           "physics": {"candidate_keys": keys, "candidate_keys_original": list(ph["candidate_keys"]),
                       "candidate_rule": "union_of_stage1_drywall_and_plaster_candidates" if paint else None,
                       "thermal_mass": thermal, "heat_capacity_estimate": hce, "porosity": porosity}}
    for k in ("level2", "level2_boundary"):
        if k in a:
            row[k] = a[k]
    return row


def stage1_changes(a, row):
    """Changed key cells of one Stage 1 point (old = v6 answer row)."""
    out = []

    def add(field, old, new, rule):
        if norm(old) != norm(new):
            out.append({"date": DATE, "stage": "stage1", "key": "annotator", "item_id": a["sample_id"], "field": field,
                        "old": old, "new": new, "rule": rule})
    add("material_label", a["material_label"], row["material_label"], row["material_rule"] or "unexpected")
    add("eligible_material", bool(a["eligible_material"]), row["eligible_material"], row["material_rule"] or "unexpected")
    paint = row["physics"]["candidate_rule"] is not None
    t, p, ph = row["physics"]["thermal_mass"], row["physics"]["porosity"], a["physics"]
    rule_t = "paint_rule:union_of_stage1_drywall_and_plaster_candidates" if paint else "published_range_bands"
    add("physics.thermal_mass.eligible", ph["thermal_mass"]["eligible"], t["eligible"],
        rule_t if paint else "published_range_missing")
    if t["eligible"]:
        add("physics.thermal_mass.accepted", [ph["thermal_mass"]["label"]] if ph["thermal_mass"]["label"] else [],
            t["accepted"], rule_t)
    add("physics.porosity.eligible", ph["porosity"]["eligible"], p["eligible"],
        "paint_rule:union_of_stage1_drywall_and_plaster_candidates" if paint else "porosity_final_consensus")
    if p["eligible"]:
        add("physics.porosity.label", ph["porosity"]["label"], p["label"], "porosity_final_consensus")
    if paint:
        add("physics.candidate_keys", ph["candidate_keys"], row["physics"]["candidate_keys"],
            "paint_rule:union_of_stage1_drywall_and_plaster_candidates")
    for r in out:
        if r["rule"] == "unexpected":
            raise ValueError(f"unexplained Stage 1 change {r}")
    return out


def merged_class_ok(entries, catalogue):
    """The frozen catalogue eligibility rule on a merged class's member entries: their catalogue thermal classes agree."""
    classes = {catalogue[e].get("vhc_class") for e in entries}
    return bool(entries) and len(classes) == 1 and classes <= {"low", "medium", "high"}


def s1_merged_class_row(a, row, ranges, catalogue):
    """(row, change rows) after the merged-class rule (2026-12-10): a point whose final material option is a merged class
    with member entries gets candidates = those entries; thermal accepted bands, the heat-capacity range and the porosity
    consensus follow from them with the 2026-12-09 machinery (s1_thermal, s1_porosity: a union reaching two thermal bands
    is borderline, either band counts; porosity classes that disagree leave porosity unscored). Thermal eligibility = the
    2026-12-09 eligibility (point exclusions kept; the rule never makes an unscored point scored) and the members'
    catalogue classes agreeing; porosity keeps the 2026-12-09 point / mapping blockers. Material and reflectance are
    untouched. Change rows: old = the 2026-12-09 key value, new = this rule's."""
    label = row["material_label"]
    entries = S1_MERGED_CLASS_ENTRIES.get(label)
    if not entries:
        return row, []
    if not merged_class_ok(entries, catalogue):
        raise SystemExit(f"merged class {label!r}: member entries' catalogue thermal classes disagree: "
                         f"{ {e: catalogue[e].get('vhc_class') for e in entries} }")
    rule = f"{MERGED_RULE}:{label}"
    paint = row["material_rule"] == "paint_rule:painted_wall_or_ceiling_substrate_unseen"
    old = row["physics"]
    keys = list(entries)
    thermal, hce = s1_thermal(a["physics"]["thermal_mass"], keys, ranges, catalogue,
                              eligible=bool(old["thermal_mass"]["eligible"]),
                              original_label=old["thermal_mass"]["original_label"])
    porosity = s1_porosity(a["physics"]["porosity"], keys, ranges, blockers=physics_blockers(a, paint))
    new = {**row, "physics": {**old, "candidate_keys": keys, "candidate_rule": rule, "thermal_mass": thermal,
                              "heat_capacity_estimate": hce, "porosity": porosity}}
    out = []
    # as the 2026-12-09 log: accepted bands / porosity label are logged only where the new key scores them
    for field, o, n, log in (
            ("physics.candidate_keys", old["candidate_keys"], keys, True),
            ("physics.thermal_mass.eligible", old["thermal_mass"]["eligible"], thermal["eligible"], True),
            ("physics.thermal_mass.accepted", old["thermal_mass"]["accepted"], thermal["accepted"], thermal["eligible"]),
            ("physics.heat_capacity_estimate.range", old["heat_capacity_estimate"]["range"], hce["range"], True),
            ("physics.porosity.eligible", old["porosity"]["eligible"], porosity["eligible"], True),
            ("physics.porosity.label", old["porosity"]["label"], porosity["label"], porosity["eligible"])):
        same = (o == n) if field.endswith(".range") else (norm(o) == norm(n))
        if log and not same:
            out.append({"date": DATE_MERGED, "stage": "stage1", "key": "annotator", "item_id": a["sample_id"],
                        "field": field, "old": o, "new": n, "rule": rule})
    return new, out


def stage1_material_classes():
    """{sample_id: (final material label, eligible material, eligible reflectance)} from the material rules alone (no QC,
    no ranges): what final_splits.py stratifies the robustness subset on."""
    answers = rows(C.S1_RING / "answers.jsonl")
    surfaces = stage2_surfaces()
    out = {}
    for a in answers:
        obj = None
        if a["sample_id"].startswith("l2s_"):
            obj = surfaces[(a["level2"]["episode_id"], a["level2"]["marker_id"])]["object_name"]
        label, ok, _, _ = s1_material_key(a, obj)
        out[a["sample_id"]] = (label, ok, bool(a["eligible_reflectance"]))
    return out






STAGE1_RULES = {
    "material": "final_common.s1_material merge (plaster, drywall -> plaster or drywall; paper, wallpaper -> paper or "
                "wallpaper); original label kept in material_label_original",
    "paint": "Stage 2 markers excluded only for coating_without_named_substrate: their Stage 2 object_name wall or "
             "ceiling -> plaster or drywall (scored), physics candidates = union of the Stage 1 drywall and plaster "
             "candidate sets; any other object stays unscored",
    "frozen_options": "a point excluded only for broad_category_not_in_frozen_object_options is scored: the final S1-A "
                      "prompt offers all 15 options, so the per-object option list no longer applies",
    "thermal": "union of catalogue_ranges vhc_range over the candidates; accepted = bands_touched(union); borderline = "
               "two bands; label = the band when clear-cut, else null; eligible as before (frozen catalogue eligibility "
               "and point exclusions); no published range -> unscored",
    "heat_capacity_estimate": "range = the union vhc range; catalogue_values = vhc_value_MJm3K of each candidate",
    "porosity": "consensus of catalogue_ranges porosity_final over the candidates; disagreement -> unscored; a "
                "water_surface candidate -> unscored (porosity not meaningful); borderline = any candidate "
                "porosity_borderline; point / mapping exclusions stay",
    "laminate_plastic": "material_label_laminate_plastic: laminate and plastic merged (secondary score)",
    "qc": "points in qc/removals.json stage1 are dropped from items and the final key",
    "merged_class_union": "(2026-12-10, audit C1; applied after the rules above, change rows dated 2026-12-10 with old = "
                          "the 2026-12-09 value) every point whose final material option is a merged class is keyed "
                          "for thermal mass, porosity and the heat-capacity range on the union of the class's member "
                          "entries, not on their unmerged label: plaster or drywall = final_common.PAINTED_WALL_ENTRIES "
                          "(the Stage 2 painted-wall set); paper or wallpaper has no mapped catalogue entry, so it stays "
                          "physics-unscored. Thermal eligibility as before and the members' catalogue classes agreeing; "
                          "porosity = consensus of the members (disagreement -> unscored)",
}


def cross_stage_qc(answers, removals):
    """Stage 2 marker removals vs the Stage 1 points made from the same markers (reported, never applied silently)."""
    episodes = {e["episode_id"]: e for e in json.loads((C.S2_RING / "episodes.json").read_text())}
    removed = {}
    for key, reason in removals["stage2_markers"].items():
        eid, _, m = key.rpartition(":")
        ids = {mid: mid for mid in episodes.get(eid, {}).get("markers", {})}
        ids.update({str(v["number"]): mid for mid, v in episodes.get(eid, {}).get("markers", {}).items()})
        if m not in ids:
            raise SystemExit(f"removals.json stage2_markers: unknown marker {key!r}")
        removed[(eid, ids[m])] = reason
    for eid, reason in removals["stage2_episodes"].items():
        for mid in episodes.get(eid, {}).get("markers", {}):
            removed.setdefault((eid, mid), f"episode: {reason}")
    point_of = {(a["level2"]["episode_id"], a["level2"]["marker_id"]): a["sample_id"] for a in answers if "level2" in a}
    s1_removed = set(removals["stage1"])
    return {"stage2_marker_removed_stage1_point_kept": sorted(f"{e}:{m} -> {point_of[(e, m)]}" for (e, m) in removed
                                                              if (e, m) in point_of and point_of[(e, m)] not in s1_removed),
            "stage1_point_removed_stage2_marker_kept": sorted(f"{s} <- {e}:{m}" for (e, m), s in point_of.items()
                                                              if s in s1_removed and (e, m) not in removed)}


def check_stage1_rows(final_answers):
    for r in final_answers:
        if r["material_label"] is not None and r["material_label"] not in C.S1_MATERIALS:
            raise SystemExit(f"{r['sample_id']}: material {r['material_label']!r} is not a final option")
        if r["eligible_material"] and r["material_label"] is None:
            raise SystemExit(f"{r['sample_id']}: eligible material without a label")
        if r["eligible_reflectance"] and r["reflectance"] not in ("reflective", "non_reflective"):
            raise SystemExit(f"{r['sample_id']}: reflectance {r['reflectance']!r}")
        t, p = r["physics"]["thermal_mass"], r["physics"]["porosity"]
        if t["eligible"] and not (t["accepted"] and set(t["accepted"]) <= {"low", "medium", "high"}):
            raise SystemExit(f"{r['sample_id']}: thermal accepted {t['accepted']}")
        if p["eligible"] and p["label"] not in ("non-porous", "semi-porous", "porous"):
            raise SystemExit(f"{r['sample_id']}: porosity {p['label']}")
        if any(k in C.PAINT_ENTRIES for k in r["physics"]["candidate_keys"]):
            raise SystemExit(f"{r['sample_id']}: paint entry among the physics candidates")
        entries = S1_MERGED_CLASS_ENTRIES.get(r["material_label"])
        if entries and (r["physics"]["candidate_keys"] != list(entries)
                        or r["physics"]["candidate_rule"] != f"{MERGED_RULE}:{r['material_label']}"):
            raise SystemExit(f"{r['sample_id']}: merged class {r['material_label']!r} not keyed on its member entries")


def stage1_counts(orig, final, changes, splits, removals):
    def scored(rs, final_rows):
        if final_rows:
            return {"material": sum(r["eligible_material"] for r in rs),
                    "reflectance": sum(r["eligible_reflectance"] for r in rs),
                    "thermal_mass": sum(r["physics"]["thermal_mass"]["eligible"] for r in rs),
                    "thermal_mass_clear_cut": sum(r["physics"]["thermal_mass"]["clear_cut"] for r in rs),
                    "thermal_mass_borderline": sum(r["physics"]["thermal_mass"]["borderline"] for r in rs),
                    "heat_capacity_estimate": sum(r["physics"]["heat_capacity_estimate"]["eligible"] for r in rs),
                    "porosity": sum(r["physics"]["porosity"]["eligible"] for r in rs),
                    "porosity_clear_cut": sum(r["physics"]["porosity"]["clear_cut"] for r in rs)}
        return {"material": sum(bool(a["eligible_material"]) for a in rs),
                "reflectance": sum(bool(a["eligible_reflectance"]) for a in rs),
                "thermal_mass": sum(a["physics"]["thermal_mass"]["eligible"] for a in rs),
                "porosity": sum(a["physics"]["porosity"]["eligible"] for a in rs)}
    by = lambda rs, s: [r for r in rs if splits["buildings"][r["scene_id"]] == s]
    rob, anc = set(splits["robustness"]["stage1"]), set(splits["anchor"]["stage1"])
    fin_ids = {r["sample_id"] for r in final}
    return {"points": {"original": len(orig), "final": len(final), "removed_by_qc": len(orig) - len(final)},
            "scored": {"original": scored(orig, False), "final": scored(final, True),
                       "final_by_split": {s: scored(by(final, s), True) for s in ("dev", "test")},
                       "final_eyes_off_test": scored([r for r in final if r["eyes_off"] and r["split"] == "test"], True)},
            "material_classes_final": dict(sorted(Counter(r["material_label"] for r in final if r["eligible_material"]).items())),
            "thermal_accepted_final": dict(Counter("|".join(r["physics"]["thermal_mass"]["accepted"]) for r in final
                                                   if r["physics"]["thermal_mass"]["eligible"])),
            "porosity_final": dict(Counter(r["physics"]["porosity"]["label"] for r in final if r["physics"]["porosity"]["eligible"])),
            "merged_class_union": {
                "points": dict(sorted(Counter(f"{r['material_label']} ({r['material_label_original'] or r['material_rule']}, "
                                              f"{r['source']})" for r in final
                                              if S1_MERGED_CLASS_ENTRIES.get(r["material_label"])).items())),
                "points_changed": len({c["item_id"] for c in changes if c["rule"].startswith(MERGED_RULE)}),
                "points_changed_by_split": dict(Counter(splits["buildings"][r["scene_id"]] for r in final
                                                        if r["sample_id"] in {c["item_id"] for c in changes
                                                                              if c["rule"].startswith(MERGED_RULE)})),
                "cells_by_field": dict(sorted(Counter(c["field"] for c in changes
                                                      if c["rule"].startswith(MERGED_RULE)).items()))},
            "changed_cells_by_rule": dict(sorted(Counter(c["rule"] for c in changes).items())),
            "changed_cells_by_field": dict(sorted(Counter(c["field"] for c in changes).items())),
            "thermal_original_band_not_accepted": sum(1 for r in final if r["physics"]["thermal_mass"]["eligible"]
                                                      and r["physics"]["thermal_mass"]["original_label"]
                                                      not in r["physics"]["thermal_mass"]["accepted"]),
            "robustness_points_removed_by_qc": sorted(rob - fin_ids),
            "anchor_points_removed_by_qc": sorted(anc - fin_ids),
            "qc_removed": dict(removals["stage1"])}


# ── Stage 2: context ──────────────────────────────────────────────────────────
def stage2_context():
    export = {e["episode_id"]: e for e in json.loads(C.ANN_S2.read_text())["episodes"]}
    episodes = {e["episode_id"]: e for e in json.loads((C.S2_RING / "episodes.json").read_text())}
    layout = {e["episode_id"]: e for e in json.loads(SITE_TASKS.read_text())["layout"]["episodes"]}
    oracle = json.loads((C.S2_RING / "oracle_facts.json").read_text())
    manifest = json.loads((C.S2_RING / "manifest.json").read_text())
    for name in ("answers.jsonl", "items.jsonl", "episodes.json", "oracle_facts.json"):
        if C.sha256_file(C.S2_RING / name) != manifest["files"][name]:
            raise SystemExit(f"{C.S2_RING / name} changed after freezing")
    catalogue = json.loads(C.HIERARCHY.read_text())["materials"]
    ctx = {"export": export, "episodes": episodes, "oracle": oracle, "manifest": manifest, "catalogue": catalogue,
           "failed_markers": set(manifest["gates"]["failed_markers"]), "markers": {},
           "opening_frames": final_opening_frames(episodes, oracle)}
    type_frozen = spec.material_type_of()
    for eid, ep in episodes.items():
        anchors = {m["id"]: int(m["anchor_frame"][1:]) for m in layout[eid]["markers"]}
        surfaces = export[eid]["answers"]["surfaces"]
        ms = {}
        for mid, m in ep["markers"].items():
            s = surfaces[mid]
            hid = s.get("hierarchy_id")
            entry = hid if hid in catalogue else None
            frozen = {"entry": entry, "type": type_frozen.get(entry) if entry else None,
                      "reflectance": s.get("reflectance"), "finish": s.get("finish"), "shelter": s.get("shelter")}
            of = oracle[eid]["markers"][str(m["number"])]
            if {k: of[k] for k in frozen} != frozen or of["frames"] != m["frames"] or of["side"] != m["side"]:
                raise SystemExit(f"{eid} marker {m['number']}: the complete export differs from the frozen oracle facts")
            ref = C.paint_rule(entry, s.get("substrate_known"), s.get("substrate_hierarchy_id"), s.get("object_name"))
            ms[m["number"]] = {"id": mid, "side": m["side"], "frames": m["frames"], "surface": s, "frozen": frozen,
                               "ref": ref, "anchor_frame": anchors[mid],
                               "memory_target": export[eid]["checks"]["indoor_visibility"].get(mid) == ["none"]
                               if m["side"] == "indoor" else False}
        ctx["markers"][eid] = ms
    return ctx


def final_opening_frames(frozen_episodes, oracle):
    """{episode: opening frames} of the final frames (final_common.S2_FRAMES: the frozen frames with the OPENING callouts
    the annotator marked wrong removed). Items, answers and oracle facts there must equal the frozen ones, the markers
    must be unchanged, and each walk's frames must be a subset of the frozen opening frames."""
    fm = json.loads((C.S2_FRAMES / "manifest.json").read_text())
    for name in ("items.jsonl", "answers.jsonl", "oracle_facts.json"):
        if C.sha256_file(C.S2_FRAMES / name) != C.sha256_file(C.S2_RING / name):
            raise SystemExit(f"{C.S2_FRAMES / name} differs from the frozen dataset")
    if C.sha256_file(C.S2_FRAMES / "episodes.json") != fm["files"]["episodes.json"]:
        raise SystemExit(f"{C.S2_FRAMES / 'episodes.json'} changed after its manifest")
    final = {e["episode_id"]: e for e in json.loads((C.S2_FRAMES / "episodes.json").read_text())}
    if set(final) != set(frozen_episodes):
        raise SystemExit("S2_FRAMES walks differ from the frozen walks")
    out = {}
    for eid, ep in final.items():
        if ep["markers"] != frozen_episodes[eid]["markers"]:
            raise SystemExit(f"{eid}: S2_FRAMES markers differ from the frozen ones")
        frames = list(ep["opening_frames"])
        if not set(frames) <= set(oracle[eid]["opening"]["frames"]):
            raise SystemExit(f"{eid}: S2_FRAMES opening frames {frames} are not a subset of the frozen ones")
        out[eid] = frames
    return out


def marker_numbers(item):
    return [item[k] for k in MARKER_KEYS if item.get(k) is not None]


def opening_frozen(rec):
    boundary, checks = rec["answers"]["boundary"], rec["checks"]
    kind = "door" if boundary.get("kind") in spec.DOOR_KINDS else boundary.get("kind")
    return {"kind": kind, "width": checks["boundary"].get("width_class"), "see_through": boundary.get("pane_transparency"),
            "blocking": checks["boundary"].get("blockage"), "state": boundary.get("observed_state")}


def hit(value):
    return {"yes": "hit", "no": "not_hit"}.get(value)


# ── Stage 2: derivation (mode "frozen" must reproduce the frozen key) ────────
def derive(item, ctx, mode, *, ranges=None, qc=None, door=None):
    """(gold, eligible, extra tags) of one Stage 2 item from the complete export, under the frozen or final rules."""
    fam, eid = item["family"], item["episode_id"]
    rec, ms = ctx["export"][eid], ctx["markers"][eid]
    final = mode == "final"
    ref = (lambda n: ms[n]["ref"]) if final else (lambda n: {"entry": ms[n]["frozen"]["entry"],
                                                            "accepted": [ms[n]["frozen"]["entry"]] if ms[n]["frozen"]["entry"] else [],
                                                            "type": ms[n]["frozen"]["type"], "rule": None})
    tags = {}
    if fam == "P_surface":
        n = item["marker"]
        f, r = ms[n]["frozen"], ref(n)
        entry_gold = one_or_list(r["accepted"]) if final else r["entry"]
        gold = {"reference_entry": entry_gold, "reference_type": r["type"], "reflectance": f["reflectance"],
                "finish": f["finish"], "shelter": f["shelter"]}
        elig = {"reference_entry": bool(r["accepted"]), "reference_type": r["type"] is not None,
                "reflectance": f["reflectance"] in ("reflective", "non_reflective"),
                "finish": f["finish"] in spec.FINISH and f["finish"] not in ("other", NS),
                "shelter": f["shelter"] in ("overhead", "slats_lattice", "none", "partial")}
        if final:
            tags["paint_rule"] = r["rule"]
            tags["accepted"] = {"reference_entry": list(r["accepted"])}
        return gold, elig, tags
    if fam == "P_opening":
        gold = opening_frozen(rec)
        options = {"kind": spec.KIND, "width": spec.WIDTH, "see_through": spec.SEE_THROUGH, "blocking": spec.BLOCKING,
                   "state": spec.STATE}
        elig = {k: gold[k] in options[k] and gold[k] != NS for k in gold}
        if final:
            d = door.get(eid, {"changes": False, "states": {}})
            states = sorted({gold["state"]} | (door_states(d) if d["changes"] else set()))
            gold = {**gold, "state": one_or_list(states)}
            tags.update({"door_state_changes": d["changes"], "door_states": d["states"], "accepted": {"state": states}})
        return gold, elig, tags
    if fam in ("A_exposure", "M_applyA"):
        cells = ([(f"marker_{n}", n, item["direction"], item["condition"]) for n in sorted(ms)] if fam == "A_exposure"
                 else [(sid, item["marker"], d, c) for sid, d, c in spec.SCENARIOS])
        gold, elig, undecidable = {}, {}, []
        for key, n, d, cond in cells:
            reach = ms[n]["surface"]["reachable"][d][cond]
            g = {"sun": hit(reach["sun"]), "rain": hit(reach["rain"])}
            e = {ch: g[ch] is not None for ch in g}
            if final:
                for ch in ("sun", "rain"):
                    if reach[ch] == ND:
                        g[ch] = NS
                        undecidable.append(f"{key}.{ch}")
            if fam == "A_exposure" and f"{eid}:{n}" in ctx["failed_markers"]:
                e = {"sun": False, "rain": False}
            gold[key], elig[key] = g, e
        if fam == "M_applyA" and not ms[item["marker"]]["memory_target"]:
            elig = {k: {"sun": False, "rain": False} for k in elig}
        if final:
            tags["undecidable"] = undecidable
        return gold, elig, tags
    if fam == "B_passage":
        raw = rec["checks"]["opening_passage"][item["direction"]][item["condition"]]
        if raw == [ND] or raw is None:
            passes = None
        elif raw == ["none"]:
            passes = ["nothing"]
        else:
            passes = sorted(raw)
        return {"passes": passes}, {"passes": passes is not None and eid not in spec.B_QC_EXCLUDED}, tags
    if fam == "V_reseen":
        raw = rec["checks"]["indoor_visibility"][ms[item["marker"]]["id"]]
        if raw == [ND] or raw is None:
            images = None
        elif raw == ["none"]:
            images = ["none"]
        else:
            images = sorted((str(int(f[1:])) for f in raw), key=int)
        return {"images": images}, {"images": images is not None}, tags
    if fam in ("D_same_type", "M_applyD"):
        a, b = (item["marker"], item["partner"]) if fam == "M_applyD" else (item["marker_a"], item["marker_b"])
        ra, rb = ref(a), ref(b)
        excluded = {"other"} if final else spec.D_EXCLUDED_TYPES
        ok = ra["type"] is not None and rb["type"] is not None and not ({ra["type"], rb["type"]} & excluded)
        if fam == "M_applyD" and not ms[a]["memory_target"]:
            ok = False
        gold = {"answer": ("same" if ra["type"] == rb["type"] else "different") if ra["type"] and rb["type"] else None}
        if final:
            tags.update({"type_a": ra["type"], "type_b": rb["type"]} if fam == "D_same_type"
                        else {"type_marker": ra["type"], "type_partner": rb["type"]})
        return gold, {"answer": ok}, tags
    if fam == "C_heating":
        a, b = item["marker_a"], item["marker_b"]
        if not final:
            ea, eb = ms[a]["frozen"]["entry"], ms[b]["frozen"]["entry"]
            cat = ctx["catalogue"]
            ok = bool(ea and eb) and not ({ea, eb} & spec.C_EXCLUDED_ENTRIES) and all(
                cat[e].get("vhc_class") in ("low", "medium", "high") and not cat[e].get("vhc_class_contested")
                for e in (ea, eb))
            if not ok:
                return {"answer": None}, {"answer": False}, tags
            order = {"low": 0, "medium": 1, "high": 2}
            va, vb = cat[ea]["vhc_class"], cat[eb]["vhc_class"]
            if va == vb:
                return {"answer": "about_the_same"}, {"answer": True}, tags
            first_more = order[va] < order[vb]
            return {"answer": "first" if first_more == (item["ask"] == "more") else "second"}, {"answer": True}, tags
        ra_, rb_ = ref(a), ref(b)
        rga = C.union_range(ra_["accepted"], "vhc_range", ranges) if ra_["accepted"] else None
        rgb = C.union_range(rb_["accepted"], "vhc_range", ranges) if rb_["accepted"] else None
        rel = C.relation(rga, rgb)
        tags.update({"vhc_range_first": rga, "vhc_range_second": rgb, "relation": rel, "near_tie": rel == "overlap"})
        if rel is None:
            return {"answer": None}, {"answer": False}, tags
        if rel == "overlap":
            return {"answer": "about_the_same"}, {"answer": True}, tags
        first_more = rel == "a_lower"          # the lower heat capacity rises more
        return {"answer": "first" if first_more == (item["ask"] == "more") else "second"}, {"answer": True}, tags
    if fam == "M_recall":
        n = item["marker"]
        f, r = ms[n]["frozen"], ref(n)
        gold = {"reference_entry": one_or_list(r["accepted"]) if final else r["entry"], "reference_type": r["type"],
                "reflectance": f["reflectance"]}
        elig = {"reference_entry": bool(r["accepted"]), "reference_type": r["type"] is not None,
                "reflectance": f["reflectance"] in ("reflective", "non_reflective")}
        if not ms[n]["memory_target"]:
            elig = {k: False for k in elig}
        if final:
            tags["paint_rule"] = r["rule"]
            tags["accepted"] = {"reference_entry": list(r["accepted"])}
        return gold, elig, tags
    raise SystemExit(f"unknown family {fam}")


def one_or_list(values):
    values = list(values)
    return values[0] if len(values) == 1 else (values or None)


def all_false(eligible):
    return {k: all_false(v) for k, v in eligible.items()} if isinstance(eligible, dict) else False


def apply_qc(item, gold, elig, qc):
    """QC removals: an episode or item -> unscored; a marker -> its items unscored (A: only its cells)."""
    eid, fam = item["episode_id"], item["family"]
    why = []
    if eid in qc["stage2_episodes"]:
        why.append(f"episode: {qc['stage2_episodes'][eid]}")
    if item["item_id"] in qc["stage2_items"]:
        why.append(f"item: {qc['stage2_items'][item['item_id']]}")
    removed = {n: qc["markers"][(eid, n)] for n in range(1, 9) if (eid, n) in qc["markers"]}
    if why:
        return all_false(elig), "; ".join(why)
    if fam == "A_exposure":
        cells = [k for k in elig if int(k.split("_")[1]) in removed]
        for k in cells:
            elig[k] = {"sun": False, "rain": False}
        return elig, "; ".join(f"marker {int(k.split('_')[1])}: {removed[int(k.split('_')[1])]}" for k in cells) or None
    hit_markers = [n for n in marker_numbers(item) if n in removed]
    if hit_markers:
        return all_false(elig), "; ".join(f"marker {n}: {removed[n]}" for n in hit_markers)
    return elig, None


def resolve_qc_cells(qc, ctx):
    """stage2_cells {item_id: {cell: reason}} checked against the frozen key's eligible structure, plus the same marker
    field in the other families that key it (P_surface reference_entry / reference_type / reflectance -> M_recall of
    the same walk and marker). Returns ({item_id: {cell: reason}}, [propagated (item, cell)])."""
    original = {r["item_id"]: r for r in rows(C.S2_RING / "answers.jsonl")}
    out, propagated = defaultdict(dict), []
    for iid, cells in qc["stage2_cells"].items():
        if iid not in original:
            raise SystemExit(f"removals.json stage2_cells: unknown item {iid}")
        for cell, reason in cells.items():
            node = original[iid]["eligible"]
            for part in cell.split("."):
                if not isinstance(node, dict) or part not in node:
                    raise SystemExit(f"removals.json stage2_cells: {iid} has no cell {cell!r}")
                node = node[part]
            out[iid][cell] = reason
            fam, eid = iid.split(":")[0], iid.split(":")[1]
            if fam == "P_surface" and cell in ("reference_entry", "reference_type", "reflectance"):
                twin = f"M_recall:{eid}:{iid.rsplit(':', 1)[1]}"
                if twin in original and cell not in out.get(twin, {}):
                    out[twin][cell] = f"{reason} (the same marker's {cell} as {iid})"
                    propagated.append(f"{twin}:{cell}")
    return dict(out), propagated


def unscore_cell(eligible, cell):
    parts = cell.split(".")
    node = eligible
    for part in parts[:-1]:
        node = node[part]
    node[parts[-1]] = all_false(node[parts[-1]])


def resolve_qc_markers(qc, ctx):
    """'<episode>:<marker id or number>' -> {(episode, number): reason}; unknown ids are refused."""
    out = {}
    for key, reason in qc["stage2_markers"].items():
        eid, _, m = key.rpartition(":")
        if eid not in ctx["markers"]:
            raise SystemExit(f"removals.json stage2_markers: unknown episode in {key!r}")
        by_id = {v["id"]: n for n, v in ctx["markers"][eid].items()}
        n = by_id.get(m) if m in by_id else (int(m) if m.isdigit() and int(m) in ctx["markers"][eid] else None)
        if n is None:
            raise SystemExit(f"removals.json stage2_markers: unknown marker in {key!r}")
        out[(eid, n)] = reason
    for eid in qc["stage2_episodes"]:
        if eid not in ctx["markers"]:
            raise SystemExit(f"removals.json stage2_episodes: unknown episode {eid}")
    return out


def scenario_tag(condition, state, door_flag):
    scenario = "SEALED" if condition == "sealed" else "FULLY OPEN"
    contradicts = (condition == "sealed" and state in ("open", "ajar")) or (condition == "open" and state == "closed")
    if door_flag and door_flag.get("changes"):
        states = door_states(door_flag) | {state}
        both = {(condition == "sealed" and s in ("open", "ajar")) or (condition == "open" and s == "closed") for s in states}
        contradicts = "mixed" if len(both) > 1 else both.pop()
    return {"scenario": scenario, "observed_state": state, "contradicts": contradicts}


def geokey_cells():
    """{(item_id, marker key, channel, d): raycast label or 'indeterminate'} exactly as l2_make_geokey_dataset.py read
    the omni run (d1: vertical ray; d2: omni sweep)."""
    out = {}
    for f in sorted(glob.glob(str(RAYCAST_OMNI / "part*/cells.jsonl"))):
        for c in rows(f):
            if c["direction"] not in ("d1", "omni"):
                continue
            d = "d1" if c["direction"] == "d1" else "d2"
            out[(c["item_id"], f"marker_{c['marker']}", c["channel"], d)] = c["raycast"]
    return out


def geokey_agreement(item_id, gold_frozen, elig_frozen, gold_final, ray):
    tag = {}
    for mk, g in gold_frozen.items():
        tag[mk] = {}
        for ch in ("sun", "rain"):
            if gold_final[mk][ch] == NS:
                tag[mk][ch] = "annotator_undecidable"
            elif not elig_frozen[mk][ch]:
                tag[mk][ch] = "unscored"
            else:
                r = ray.get((item_id, mk, ch, item_id.split(":")[2]), "missing")
                tag[mk][ch] = ("agree" if r == g[ch] else "disagree") if r in HIT_OPTIONS else "raycast_indeterminate"
    return tag


def final_tags_rename(tags, eligible):
    """A frozen dropped_after_regold tag on an item the final rules score again is kept under another name."""
    tags = dict(tags)
    if "dropped_after_regold" in tags and any_true(eligible):
        tags["dropped_after_regold_20261116_scored_again_final"] = tags.pop("dropped_after_regold")
    return tags


def any_true(eligible):
    return any(any_true(v) for v in eligible.values()) if isinstance(eligible, dict) else bool(eligible)


def legal(fam, gold, elig):
    """Every scored gold value is a legal option of the final prompts (no paint entry or type anywhere)."""
    problems = []

    def chk(field, ok):
        if not ok:
            problems.append(f"{field}={gold.get(field) if isinstance(gold, dict) else gold!r}")
    final_entries, final_types = set(C.FINAL_ENTRIES), set(C.FINAL_TYPES)
    if fam in ("P_surface", "M_recall"):
        v = norm(gold["reference_entry"])
        chk("reference_entry", set(v) <= final_entries and (bool(v) or not elig["reference_entry"]))
        chk("reference_type", gold["reference_type"] is None or gold["reference_type"] in final_types)
        if elig["reference_type"]:
            chk("reference_type", gold["reference_type"] in final_types)
        if elig["reflectance"]:
            chk("reflectance", gold["reflectance"] in ("reflective", "non_reflective"))
        if fam == "P_surface":
            if elig["finish"]:
                chk("finish", gold["finish"] in spec.FINISH and gold["finish"] not in ("other", NS))
            if elig["shelter"]:
                chk("shelter", gold["shelter"] in ("overhead", "slats_lattice", "none", "partial"))
    elif fam == "P_opening":
        opts = {"kind": spec.KIND, "width": spec.WIDTH + (C.OPENING_NA,), "see_through": spec.SEE_THROUGH + (C.OPENING_NA,),
                "blocking": spec.BLOCKING, "state": spec.STATE}
        for k, ok in elig.items():
            if ok:
                vals = gold[k] if isinstance(gold[k], list) else [gold[k]]
                chk(k, bool(vals) and all(v in opts[k] and v != NS for v in vals))
    elif fam in ("A_exposure", "M_applyA"):
        for k, cell in gold.items():
            for ch, v in cell.items():
                if elig[k][ch]:
                    chk(f"{k}.{ch}", v in HIT_OPTIONS)
                elif v is not None:
                    chk(f"{k}.{ch}", v in spec.HIT)
    elif fam == "B_passage":
        if elig["passes"]:
            chk("passes", set(gold["passes"]) <= set(spec.PASSAGE) - {NS})
    elif fam == "V_reseen":
        if elig["images"]:
            chk("images", set(gold["images"]) <= set(spec.RESEEN) - {NS})
    elif fam in ("D_same_type", "M_applyD"):
        if elig["answer"]:
            chk("answer", gold["answer"] in ("same", "different"))
    elif fam == "C_heating":
        if elig["answer"]:
            chk("answer", gold["answer"] in ("first", "second", "about_the_same"))
    text = json.dumps(gold)
    if any(p in text for p in C.PAINT_ENTRIES) or "paint_coating" in text:
        problems.append("paint entry or type in the gold")
    return problems


def flat_cells(fam, gold, elig):
    """[(field, gold value, eligible)] with nested exposure grids flattened to 'marker_3.sun'."""
    out = []
    for k, v in gold.items():
        e = elig[k]
        if isinstance(e, dict):
            for ch in e:
                out.append((f"{k}.{ch}", v[ch] if isinstance(v, dict) else None, e[ch]))
        else:
            out.append((k, v, e))
    return out


def change_rule(fam, field, item_tags, qc_reason, old_e, new_e, old_g, new_g):
    if qc_reason and old_e and not new_e:
        return "qc_removal"
    if fam in ("P_surface", "M_recall") and field in ("reference_entry", "reference_type"):
        return f"paint_rule:{item_tags['paint_rule']}" if item_tags.get("paint_rule") else "unexpected"
    if fam in ("D_same_type", "M_applyD"):
        return "paint_rule:type_of_the_material_underneath"
    if fam == "C_heating":
        return "range_relation:overlap_is_about_the_same" if item_tags.get("near_tie") else "range_relation"
    if fam in ("A_exposure", "M_applyA"):
        if new_g == NS and old_g is None:
            return "annotator_not_determinable_is_undecidable"
    if fam == "P_opening" and field == "state":
        return "door_state_changes_accept_either"
    return "unexpected"




STAGE2_RULES = {
    "reproduction": "every item is re-derived from the complete export with the frozen rules and must equal "
                    "answers_original (dropped items: all unscored); only then are the final rules applied",
    "paint": "final_common.paint_rule(entry, substrate_known, substrate_hierarchy_id, object_name) on every marker: "
             "P_surface / M_recall reference_entry = accepted list (painted wall or ceiling = the plaster / gypsum group), "
             "reference_type = final type; D_same_type and M_applyD compare final types ('other' stays excluded); "
             "paint elsewhere with no named substrate = unscored",
    "C_heating": "final_common.relation on the union vhc ranges of the two references: no overlap -> the lower heat "
                 "capacity rises more ('more' -> it, 'less' -> the other); overlap -> about_the_same (tag near_tie)",
    "A_exposure": "annotator key; a cell they marked not_determinable -> gold not_sure, unscored in the main score, listed "
                  "in tags.undecidable; tags.geokey_agreement per cell (agree / disagree / raycast_indeterminate / "
                  "annotator_undecidable / unscored) from the omni raycast run; same undecidable rule for M_applyA",
    "P_opening": "all 56 openings are doors with a closure (no not_applicable, no SEALED no-closure exception); state is a "
                 "list: their observed state, plus every state of qc/door_state_flags.json when the state changes",
    "V_reseen": "their key unchanged; answers_vgeo.jsonl = second key from the mesh visibility audit",
    "scenario_vs_photo": "A_exposure, B_passage, M_applyA: SEALED while their observed state is open / ajar, or FULLY OPEN "
                         "while closed = contradicts; 'mixed' when the door state changes between images",
    "qc": "qc/removals.json stage2_markers (items on the marker unscored; A: its cells), stage2_items, stage2_episodes, "
          "stage2_cells (exactly those cells; a P_surface reference / reflectance cell also unscores the same marker's "
          "M_recall cell); question_items ignored (the question builder rebuilds the sets); facts, marker_refs and the "
          "oracle notes keep their labels for QC-unscored cells (a QC-removed marker is left out of the notes)",
    "opening_frames": "facts.json opening frames and the OPENING line of the oracle notes follow final_common.S2_FRAMES "
                      "(episodes.json opening_frames: the frozen frames minus those whose OPENING callout the annotator "
                      "marked wrong); items, answers and markers are the frozen ones",
    "facts": "facts.json / marker_refs.json: vhc_range and sr_range = union over the accepted entries; porosity_final = "
             "their consensus (null if they disagree or include water_surface); a painted marker (finish painted, a paint "
             "entry in their label, or a painted_* entry) gets sr_range null with sr_note: its solar reflectance is the "
             "paint colour's",
    "geokey": "answers_geokey.jsonl = the final key with the A_exposure cells the geokey dataset replaced",
}


def item_changes(orig, row, key):
    out = []
    fam = row["family"]
    old_cells = {f: (g, e) for f, g, e in flat_cells(fam, orig["gold"], orig["eligible"])}
    new_cells = {f: (g, e) for f, g, e in flat_cells(fam, row["gold"], row["eligible"])}
    if set(old_cells) != set(new_cells):
        raise SystemExit(f"{row['item_id']}: the final key has other fields than the frozen one")
    qc_reason = row["tags"].get("qc_removed")
    dropped = "dropped_after_regold" in orig["tags"]
    for f in sorted(old_cells):
        (og, oe), (ng, ne) = old_cells[f], new_cells[f]
        cell_reason = row["tags"].get("qc_unscored_cells", {})
        cell_reason = cell_reason.get(f) or cell_reason.get(f.split(".")[0])
        qc_note = qc_reason or cell_reason
        gold_rule = change_rule(fam, f.split(".")[0], row["tags"], None, oe, ne, og, ng)     # what changed the value
        elig_rule = "qc_removal" if (oe and not ne and qc_note) else gold_rule
        frozen = [f"frozen key: unscored, {orig['tags']['dropped_after_regold']}"] if dropped else []
        # a frozen unscored item keeps a stale pre-recheck gold: its gold change is logged only if the item is scored now
        if norm(og) != norm(ng) and not (dropped and not ne):
            notes = frozen + ([f"qc: {qc_note}; cell unscored"] if not ne and qc_note else [])
            out.append({"date": DATE, "stage": "stage2", "key": key, "item_id": row["item_id"], "field": f"gold.{f}",
                        "old": og, "new": ng, "rule": gold_rule, **({"note": "; ".join(notes)} if notes else {})})
        if oe != ne:
            notes = ([f"qc: {qc_note}"] if elig_rule == "qc_removal" else []) + frozen
            out.append({"date": DATE, "stage": "stage2", "key": key, "item_id": row["item_id"], "field": f"eligible.{f}",
                        "old": oe, "new": ne, "rule": elig_rule, **({"note": "; ".join(notes)} if notes else {})})
    return out


def check_geokey(geo_rows, final_rows):
    q = json.loads((C.S2_GEOKEY / "qc.json").read_text())["geometry_key"]
    fin = {r["item_id"]: r for r in final_rows}
    diff = 0
    for g in geo_rows:
        if g["family"] != "A_exposure":
            continue
        for mk, cell in g["gold"].items():
            for ch, v in cell.items():
                diff += v != fin[g["item_id"]]["gold"][mk][ch]
    if diff != q["cells_replaced"]:
        raise SystemExit(f"geokey: {diff} replaced cells in the final geometry key, qc.json says {q['cells_replaced']}")
    tags = Counter(t for r in final_rows if r["family"] == "A_exposure"
                   for cell in r["tags"]["geokey_agreement"].values() for t in cell.values())
    if tags["disagree"] != q["cells_replaced"] or tags["agree"] != q["cells_agree"]:
        raise SystemExit(f"geokey agreement tags {dict(tags)} differ from qc.json {q}")


def stage2_facts(ctx, ranges, qc, door):
    facts, refs, notes = {}, {}, {}
    for eid in sorted(ctx["markers"]):
        ms, rec = ctx["markers"][eid], ctx["export"][eid]
        mrefs, unscored, ids = {}, {}, {}
        for n in sorted(ms):
            m = ms[n]
            r, f = m["ref"], m["frozen"]
            porosity = {ranges[e]["porosity_final"] for e in r["accepted"]}
            if set(r["accepted"]) & set(POROSITY_NOT_MEANINGFUL):
                porosity = set()
            painted = f["finish"] == "painted" or (f["entry"] or "") in C.PAINT_ENTRIES or \
                (r["entry"] or "").startswith("painted_")
            mrefs[str(n)] = {"entry": r["entry"], "accepted": list(r["accepted"]), "type": r["type"], "rule": r["rule"],
                             "finish": f["finish"], "reflectance": f["reflectance"], "shelter": f["shelter"],
                             "side": m["side"], "frames": list(m["frames"]),
                             "object_name": m["surface"].get("object_name"), "anchor_frame": m["anchor_frame"],
                             "vhc_range": C.union_range(r["accepted"], "vhc_range", ranges) if r["accepted"] else None,
                             "sr_range": C.union_range(r["accepted"], "sr_range", ranges) if r["accepted"] and not painted
                             else None,
                             "sr_note": PAINTED_SR_NOTE if painted else None,
                             "porosity_final": porosity.pop() if len(porosity) == 1 else None}
            assert tuple(mrefs[str(n)]) == MARKER_REF_FIELDS
            ids[str(n)] = m["id"]
            if f"{eid}:{n}" in ctx["failed_markers"]:
                unscored[str(n)] = f"site identity gate failed: {ctx['manifest']['gates']['failed_markers'][f'{eid}:{n}']['failed']}"
            if (eid, n) in qc["markers"]:
                unscored[str(n)] = f"qc removal: {qc['markers'][(eid, n)]}"
        op = opening_frozen(rec)
        d = door.get(eid, {"changes": False, "states": {}})
        opening = {"frames": ctx["opening_frames"][eid], "kind": op["kind"], "see_through": op["see_through"],
                   "glazing": rec["answers"]["boundary"].get("glazing"), "state": op["state"],
                   "door_state_changes": d["changes"], "door_states": d["states"]}
        refs[eid] = mrefs
        facts[eid] = {"markers": mrefs, "opening": opening, "marker_ids": ids, "unscored_markers": unscored,
                      "omitted_markers": unscored,
                      "qc_unscored_cells": {i: c for i, c in sorted(qc["cells"].items()) if i.split(":")[1] == eid}}
        notes[eid] = oracle_notes(facts[eid], unscored)
    return facts, refs, notes


def _fact(value, labels=None):
    """prompts._fact (frozen): None / not_determinable -> unknown, else the label or the value with spaces."""
    if value in (None, ND):
        return "unknown"
    return (labels or {}).get(value, value.replace("_", " "))


def short_type(t):
    return C.TYPE_LABEL[t].split(" (")[0]


def marker_note(m, plain):
    """The facts of one marker in the final oracle wording (frozen prompts.oracle_note with the paint rule, one
    reflectance wording for both oracles)."""
    refl = C.ORACLE_REFLECTANCE_WORDS.get(m["reflectance"], "reflectance unknown")
    if plain:
        material = short_type(m["type"]) if m["type"] else "material not identified"
        finish = spec.FINISH_PLAIN.get(m["finish"], "finish unknown")
        shelter = spec.SHELTER_PLAIN.get(m["shelter"], "shelter unknown")
        return f"{material}; {finish}; {refl}; {shelter}"
    return (f"{C.oracle_entry_text(m)}; finish {_fact(m['finish'])}; {refl}; "
            f"shelter: {_fact(m['shelter'], spec.SHELTER_LABELS)}")


def oracle_note(episode_facts, k, *, plain, omit=()):
    lines = []
    for n in sorted(episode_facts["markers"], key=int):
        m = episode_facts["markers"][n]
        seen = [f for f in m["frames"] if f <= k - 1]
        if not seen or n in omit:
            continue
        where = "before walking through the OPENING" if m["side"] == "indoor" else "after walking through the OPENING"
        lines.append(f"Marker {n} ({C.images_phrase(seen)}, {where}): {marker_note(m, plain)}.")
    op = episode_facts["opening"]
    if any(f <= k - 1 for f in op["frames"]):
        lines.append(f"OPENING: {_fact(op['kind'])}; see-through: {_fact(op['see_through'], spec.SEE_THROUGH_LABELS)}; "
                     f"glass {_fact(op['glazing'])}; observed {_fact(op['state'], spec.STATE_LABELS)}.")
    return "\n".join(lines) if lines else "(nothing recorded yet)"


def oracle_notes(episode_facts, unscored):
    omit = set(unscored)
    return {"markers": {n: {"entry": m["entry"], "type": m["type"], "accepted": m["accepted"],
                            "M_oracle": marker_note(m, False), "M_oracle_plain": marker_note(m, True),
                            "frames": m["frames"], "side": m["side"], "omitted": unscored.get(n)}
                        for n, m in episode_facts["markers"].items()},
            "omitted_markers": unscored,
            "notes": {cond: {str(k): oracle_note(episode_facts, k, plain=cond == "M_oracle_plain", omit=omit)
                             for k in range(1, 13)} for cond in ("M_oracle", "M_oracle_plain")}}




def field_class(change):
    """'A_exposure gold.sun' for 'gold.marker_3.sun': a change-log row's family and field without the marker key."""
    parts = change["field"].split(".")
    return f"{change['item_id'].split(':')[0]} {parts[0]}.{parts[-1]}"


def stage2_counts(original, final_rows, changes, geo_changes, splits, qc, door):
    def scored(rs, fam):
        c = Counter()
        for r in rs:
            if r["family"] != fam:
                continue
            for f, _, e in flat_cells(fam, r["gold"], r["eligible"]):
                c[f.split(".")[0] if fam not in ("A_exposure", "M_applyA") else f.split(".")[1]] += bool(e)
            c["items_with_any_scored_cell"] += any_true(r["eligible"])
        return dict(sorted(c.items()))
    fams = sorted({r["family"] for r in final_rows})
    orig_rows = list(original.values())
    newly = Counter(r["family"] for r in final_rows if any_true(r["eligible"]) and not any_true(original[r["item_id"]]["eligible"]))
    lost = Counter(r["family"] for r in final_rows if not any_true(r["eligible"]) and any_true(original[r["item_id"]]["eligible"]))
    test = [r for r in final_rows if r["split"] == "test"]
    a = [r for r in final_rows if r["family"] == "A_exposure"]
    agreement = Counter((t, r["split"]) for r in a for cell in r["tags"]["geokey_agreement"].values() for t in cell.values())
    near_tie = Counter((r["gold"]["answer"], r["tags"]["near_tie"]) for r in final_rows
                       if r["family"] == "C_heating" and r["eligible"]["answer"])
    contra = Counter()
    for r in final_rows:
        if r["family"] in ("A_exposure", "B_passage"):
            contra[(r["family"], str(r["tags"]["scenario_vs_photo"]["contradicts"]))] += 1
        elif r["family"] == "M_applyA":
            for sid, t in r["tags"]["scenario_vs_photo"].items():
                contra[("M_applyA", str(t["contradicts"]))] += 1
    return {"scored": {fam: {"before": scored(orig_rows, fam), "after": scored(final_rows, fam),
                             "after_test": scored(test, fam)} for fam in fams},
            "items_newly_scored": dict(newly), "items_no_longer_scored": dict(lost),
            "changed_cells_by_rule": dict(sorted(Counter(c["rule"] for c in changes).items())),
            "changed_cells_by_family_field": dict(sorted(Counter(field_class(c) for c in changes).items())),
            "geokey_changed_cells_by_rule": dict(sorted(Counter(c["rule"] for c in geo_changes).items())),
            "a_exposure_geokey_agreement": {f"{t}|{s}": n for (t, s), n in sorted(agreement.items())},
            "c_heating_scored_by_gold_near_tie": {f"{g}|near_tie={t}": n for (g, t), n in sorted(near_tie.items())},
            "scenario_vs_photo": {f"{f}|{c}": n for (f, c), n in sorted(contra.items())},
            "door_state_changes": sorted(eid for eid, d in door.items() if d["changes"]),
            "qc": {"markers": {f"{e}:{n}": r for (e, n), r in sorted(qc["markers"].items())},
                   "items": qc["stage2_items"], "episodes": qc["stage2_episodes"], "cells": qc["cells"],
                   "cells_propagated": qc["cells_propagated"], "ignored_sections": qc["ignored"],
                   "info_sections": qc["info"]}}


# ── log and checks ────────────────────────────────────────────────────────────


def paint_check_text(s2):
    """Every key value and note text of facts.json, marker_refs.json and oracle_notes.json, without the QC agent's
    quoted reasons (which may name their original paint entry)."""
    facts = json.loads((Path(s2) / "facts.json").read_text())
    notes = json.loads((Path(s2) / "oracle_notes.json").read_text())
    parts = [json.dumps({e: {"markers": f["markers"], "opening": f["opening"]} for e, f in facts.items()}),
             (Path(s2) / "marker_refs.json").read_text()]
    for e, n in notes.items():
        parts.append(json.dumps(n["notes"]))
        parts += [json.dumps({k: v for k, v in m.items() if k != "omitted"}) for m in n["markers"].values()]
    return "".join(parts)


def check(root, splits_path):
    """Invariants on the built outputs (also run by tests/test_final_keys.py)."""
    root = Path(root)
    splits = load_splits(splits_path)
    msgs = []
    s1 = root / "stage1"
    if (s1 / "answers.jsonl").exists():
        fin = rows(s1 / "answers.jsonl")
        items = rows(s1 / "items.jsonl")
        orig = {r["sample_id"]: r for r in rows(s1 / "answers_original.jsonl")}
        src_items = {r["sample_id"]: r for r in rows(C.S1_RING / "items.jsonl")}
        assert [r["sample_id"] for r in items] == [r["sample_id"] for r in fin]
        for it in items:
            src = src_items[it["sample_id"]]
            assert {k: v for k, v in it.items() if k != "split"} == {k: v for k, v in src.items() if k != "split"}
            assert it["split"] == splits["buildings"][it["scene_id"]]
        check_stage1_rows(fin)
        log = rows(s1 / "key_changes.jsonl")
        chains = defaultdict(list)          # (item, field) -> rows in log order (a later rule's old = the earlier new)
        for c in log:
            chains[(c["item_id"], c["field"])].append(c)
            want = DATE_MERGED if c["rule"].startswith(MERGED_RULE) else DATE
            if c["date"] != want:
                raise AssertionError(f"stage1 {c['item_id']} {c['field']}: rule {c['rule']} dated {c['date']}, not {want}")
        for r in fin:
            o = orig[r["sample_id"]]
            for field, old, new in (("material_label", o["material_label"], r["material_label"]),
                                    ("eligible_material", bool(o["eligible_material"]), r["eligible_material"]),
                                    ("physics.porosity.eligible", o["physics"]["porosity"]["eligible"], r["physics"]["porosity"]["eligible"]),
                                    ("physics.thermal_mass.eligible", o["physics"]["thermal_mass"]["eligible"], r["physics"]["thermal_mass"]["eligible"])):
                cur = old
                for c in chains.get((r["sample_id"], field), []):
                    if norm(c["old"]) != norm(cur) or norm(c["new"]) == norm(cur):
                        raise AssertionError(f"stage1 {r['sample_id']} {field}: log row {c['rule']} does not continue "
                                             f"the chain ({cur!r} -> {c['old']!r} -> {c['new']!r})")
                    cur = c["new"]
                if norm(cur) != norm(new):
                    raise AssertionError(f"stage1 {r['sample_id']} {field}: change and log disagree")
        removed = set(orig) - {r["sample_id"] for r in fin}
        assert removed == {r["item_id"] for r in log if r["field"] == "point"}
        msgs.append(f"stage1 ok: {len(fin)} points, {len(log)} logged changes, {len(removed)} removed")
    s2 = root / "stage2"
    if (s2 / "answers.jsonl").exists():
        fin = rows(s2 / "answers.jsonl")
        orig = {r["item_id"]: r for r in rows(s2 / "answers_original.jsonl")}
        items = rows(C.S2_RING / "items.jsonl")
        assert [r["item_id"] for r in fin] == [i["item_id"] for i in items] == list(orig)
        for r in fin:
            bad = legal(r["family"], r["gold"], r["eligible"])
            assert not bad, (r["item_id"], bad)
            assert r["split"] == splits["buildings"][C.building_of_episode(r["episode_id"])]
        for name in ("answers_geokey.jsonl",):
            g = rows(s2 / name)
            assert [r["item_id"] for r in g] == list(orig)
        log = rows(s2 / "key_changes.jsonl")
        logged = Counter((r["item_id"], r["field"]) for r in log if r["key"] == "annotator")
        if any(v > 1 for v in logged.values()):
            raise AssertionError("a cell is logged twice")
        for r in fin:
            o = orig[r["item_id"]]
            dropped = "dropped_after_regold" in o["tags"]
            for (f, og, oe), (_, ng, ne) in zip(flat_cells(r["family"], o["gold"], o["eligible"]),
                                                flat_cells(r["family"], r["gold"], r["eligible"])):
                gold_changed = norm(og) != norm(ng) and not (dropped and not ne)
                if gold_changed != ((r["item_id"], f"gold.{f}") in logged):
                    raise AssertionError(f"{r['item_id']} gold.{f}: change and log disagree")
                if (oe != ne) != ((r["item_id"], f"eligible.{f}") in logged):
                    raise AssertionError(f"{r['item_id']} eligible.{f}: change and log disagree")
        text = paint_check_text(s2)
        for p in list(C.PAINT_ENTRIES) + ["paint_coating", "paint or thin coating"]:
            assert p not in text, f"{p} in the Stage 2 facts / notes"
        facts, refs = json.loads((s2 / "facts.json").read_text()), json.loads((s2 / "marker_refs.json").read_text())
        assert all(facts[e]["markers"] == refs[e] for e in refs)
        msgs.append(f"stage2 ok: {len(fin)} items, {len(log)} logged changes")
    devb = {b for b, s in splits["buildings"].items() if s == "dev"}
    assert not devb & {b for b, s in splits["buildings"].items() if s == "test"}
    if (root / "key_changes.jsonl").exists():
        n = len(rows(root / "key_changes.jsonl"))
        parts = sum(len(rows(root / p / "key_changes.jsonl")) for p in ("stage1", "stage2"))
        assert n == parts, "key_changes.jsonl is not the two stage logs"
        msgs.append(f"key_changes.jsonl ok: {n} rows")
    print("\n".join(msgs) or "nothing built yet")
    return msgs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("--root", default=str(C.DATA), help="output root (default data/benchmark)")
    ap.add_argument("--qc-dir", default=str(C.QC_DIR))
    ap.add_argument("--ranges", default=str(C.RANGES))
    ap.add_argument("--splits", default=str(C.SPLITS))
    a = ap.parse_args(argv)
    check(a.root, a.splits)


if __name__ == "__main__":
    main()
