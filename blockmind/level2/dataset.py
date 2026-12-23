"""Freeze the Stage 2 dataset from annotator_1's export: frames, items, answers.

Model-visible item rows (items.jsonl) never contain reference answers; those live
in answers.jsonl and oracle_facts.json. Every source file is hash-checked and
recorded. Nothing in the annotation site or the export is modified.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import copy
import itertools
import json
from pathlib import Path
import random

from . import render, spec

ND = spec.ND
VHC_ORDER = {"low": 0, "medium": 1, "high": 2}


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stable_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def _write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def _write_jsonl(path, rows):
    with Path(path).open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _rng(seed, *parts):
    digest = hashlib.sha256("|".join([str(seed), *map(str, parts)]).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def frame_index(frame_id: str) -> int:
    if len(frame_id) != 3 or not frame_id.startswith("f"):
        raise ValueError(f"Unexpected frame id {frame_id}")
    return int(frame_id[1:])


# ── source loading and validation ─────────────────────────────────────────────
def load_sources(export_path, site_dir):
    site = Path(site_dir).resolve()
    paths = {
        "export": Path(export_path).resolve(),
        "tasks": site / "collection-tasks.json",
        "dataset": site / "dataset.json",
        "catalogue": site / "catalogue.json",
        "hierarchy": site / "data" / "references" / "material_hierarchy_v2_7.json",
        "font": render.FONT_PATH,
    }
    for name, path in paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing source {name}: {path}")
    export = json.loads(paths["export"].read_text())
    tasks = json.loads(paths["tasks"].read_text())
    dataset = json.loads(paths["dataset"].read_text())
    catalogue = json.loads(paths["catalogue"].read_text())
    hierarchy_doc = json.loads(paths["hierarchy"].read_text())
    hierarchy = hierarchy_doc["materials"]
    if hierarchy_doc["header"]["scored_dimensions"]["vhc_class"]["boundaries"] != spec.VHC_BOUNDARIES:
        raise ValueError("Hierarchy heat-capacity class boundaries differ from the wording in spec.py")
    if export.get("schema") != "blockmind_l2_annotations_v2":
        raise ValueError("Export is not a blockmind_l2_annotations_v2 document")
    if export["task_id"] != tasks["task_id"]:
        raise ValueError("Export was answered against a different published task set")
    if not (export["build_id"] == tasks["build_id"] == dataset["build_id"] == catalogue["build_id"]):
        raise ValueError("Build identity mismatch between export, tasks, dataset and catalogue")
    # The site hashes its catalogue materials as canonical JSON (full-core.js hierarchyHash).
    canonical = json.dumps(catalogue["materials"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if hashlib.sha256(canonical.encode()).hexdigest() != tasks["settings"]["hierarchy_sha256"]:
        raise ValueError("Site catalogue does not match the task settings hierarchy hash")
    catalogue_ids = [m["id"] for m in catalogue["materials"]]
    if len(catalogue_ids) != 107 or set(catalogue_ids) != set(hierarchy):
        raise ValueError("Catalogue and hierarchy material IDs differ")
    if any(m["reference"] != hierarchy[m["id"]] for m in catalogue["materials"]):
        raise ValueError("Catalogue reference values differ from the hierarchy file")
    type_of = spec.material_type_of()
    if set(type_of) != set(catalogue_ids):
        raise ValueError(f"Material type map does not cover the catalogue exactly: "
                         f"missing {sorted(set(catalogue_ids) - set(type_of))}, "
                         f"extra {sorted(set(type_of) - set(catalogue_ids))}")
    hashes = {name: sha256_file(path) for name, path in paths.items()}
    return {"paths": {k: str(v) for k, v in paths.items()}, "hashes": hashes, "site": site,
            "export": export, "tasks": tasks, "dataset": dataset, "catalogue": catalogue,
            "hierarchy": hierarchy, "type_of": type_of}


def catalogue_text(catalogue_ids) -> str:
    lines = []
    for type_id, (label, entries) in spec.MATERIAL_TYPES.items():
        members = [entry for entry in entries if entry in catalogue_ids]
        lines.append(f"- {label}: {', '.join(members)}")
    return "\n".join(lines)


# ── gold helpers ──────────────────────────────────────────────────────────────
def _known(value):
    return value is not None and value != ND


def _hit(value):
    return {"yes": "hit", "no": "not_hit"}.get(value)


def draft_rule_candidate(boundary, blockage, condition):
    """The site's unapproved, direction-agnostic opening rule (full-core.js
    passageRuleCandidates). Returns the predicted passage list, or None when the
    rule does not determine every channel. Used only to tag B items."""
    kind, observed = boundary.get("kind"), boundary.get("observed_state")
    if not all(_known(v) for v in (kind, observed, blockage)):
        return None
    exists = kind not in ("open_passage", "other") and observed != "no_closure"
    values = {}
    for channel in spec.PASSAGE_CHANNELS:
        value = None
        if condition == "open" and (exists or (kind == "open_passage" and observed == "no_closure")) \
                and blockage == "none":
            value = True
        elif condition == "sealed" and exists and channel in ("rain", "air"):
            value = False
        elif condition == "sealed" and exists and blockage == "none":
            pane, glazing = boundary.get("pane_transparency"), boundary.get("glazing")
            if pane == "opaque":
                value = False
            elif pane == "clear" and glazing == "present":
                value = True
        values[channel] = value
    if any(v is None for v in values.values()):
        return None
    return sorted(c for c, v in values.items() if v) or ["nothing"]


def _path(record, path):
    value = record
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def gate_failures(record):
    """The site's readiness gates: failed scene gates and failed marker identity checks."""
    scene = [".".join(path[1:]) for path in spec.SCENE_GATES if _path(record, path) != "yes"]
    markers = {mid: [g for g in spec.MARKER_GATES if (check or {}).get(g) != "yes"]
               for mid, check in record["checks"]["surfaces"].items()}
    return scene, {mid: bad for mid, bad in markers.items() if bad}


def b_rule_tag(boundary, blockage, condition, gold):
    predicted = draft_rule_candidate(boundary, blockage, condition)
    if predicted is None or gold is None:
        return "undetermined"
    return "agree" if predicted == gold else "conflict"


# ── preparation ───────────────────────────────────────────────────────────────
def apply_corrections(export, corrections):
    """Apply the annotator's written relabels to an in-memory copy of the export.

    Pending cells are returned for the caller to mark unscored; the export file itself
    is never edited."""
    export = copy.deepcopy(export)
    if corrections is None:
        return export, []
    if corrections.get("schema") != "blockmind_l2_reference_corrections_v1":
        raise ValueError("Unknown corrections schema")
    by_id = {e["episode_id"]: e for e in export["episodes"]}
    for fix in corrections["relabel"]:
        surface = by_id[fix["episode_id"]]["answers"]["surfaces"][fix["marker_id"]]
        if surface.get(fix["field"]) != fix["from"]:
            raise ValueError(f"Correction does not match the export: {fix}")
        surface[fix["field"]] = fix["to"]
    return export, corrections["pending"]


def prepare(export_path, site_dir, out_dir, *, seed=20261020, corrections_path=None):
    out = Path(out_dir).resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"Refusing to overwrite non-empty dataset directory {out}")
    out.mkdir(parents=True, exist_ok=True)
    src = load_sources(export_path, site_dir)
    corrections = None
    if corrections_path:
        corrections = json.loads(Path(corrections_path).read_text())
        if corrections["source_export_sha256"] != src["hashes"]["export"]:
            raise ValueError("Corrections were written for a different export")
        src["paths"]["corrections"] = str(Path(corrections_path).resolve())
        src["hashes"]["corrections"] = sha256_file(corrections_path)
    src["export"], pending = apply_corrections(src["export"], corrections)
    export, tasks, dataset, catalogue = src["export"], src["tasks"], src["dataset"], src["catalogue"]
    hierarchy, type_of, site = src["hierarchy"], src["type_of"], src["site"]
    layout = {e["episode_id"]: e for e in tasks["layout"]["episodes"]}
    ds_eps = {e["id"]: e for e in dataset["episodes"]}
    conditions_text = tasks["layout"]["conditions"]
    catalogue_ids = [m["id"] for m in catalogue["materials"]]
    episodes_meta, items, answers, oracle_facts = [], [], [], {}
    qc = {"excluded_fields": [], "b_qc_excluded": spec.B_QC_EXCLUDED, "notes": []}
    gates = {"failed_scenes": {}, "failed_markers": {}, "dropped_items": [], "unscored_cells": []}

    complete = [e for e in export["episodes"] if e["status"] == "complete"]
    if not complete:
        raise ValueError("Export has no completed episodes")
    for record in sorted(complete, key=lambda e: e["episode_id"]):
        eid = record["episode_id"]
        lay, ds_ep = layout[eid], ds_eps[eid]
        if lay["disposition"] != "include":
            raise ValueError(f"{eid} is not an included layout episode")
        frames = ds_ep["frames"]
        if [f["id"] for f in frames] != [f"f{i:02d}" for i in range(1, 13)]:
            raise ValueError(f"{eid}: frames are not f01..f12")
        if [f["side"] for f in frames] != ["indoor"] * 6 + ["exterior"] * 6:
            raise ValueError(f"{eid}: expected 6 indoor then 6 exterior frames")
        side_of = {f["id"]: f["side"] for f in frames}
        answers_ep, checks = record["answers"], record["checks"]
        split = "dev" if eid in spec.DEV_EPISODES else "test"
        failed_scene, failed_markers = gate_failures(record)
        if failed_scene:
            gates["failed_scenes"][eid] = failed_scene

        # Marker numbering 1..8: seeded per episode so numbers do not reveal the side.
        marker_ids = [m["id"] for m in lay["markers"]]
        if sorted(marker_ids) != sorted(["I1", "I2", "I3", "I4", "E1", "E2", "E3", "E4"]):
            raise ValueError(f"{eid}: expected markers I1-I4 and E1-E4")
        numbers = list(range(1, 9))
        _rng(seed, "numbering", eid).shuffle(numbers)
        number_of = dict(zip(sorted(marker_ids), numbers))
        for mid, bad in failed_markers.items():
            gates["failed_markers"][f"{eid}:{number_of[mid]}"] = {"marker_id": mid, "failed": bad}
        markers = {}
        for m in lay["markers"]:
            if side_of[m["anchor_frame"]] != m["side"]:
                raise ValueError(f"{eid}/{m['id']}: anchor frame on the wrong side")
            own = sorted((frame_index(o["frame_id"]), o["x"], o["y"]) for o in m["observations"]
                         if side_of[o["frame_id"]] == m["side"])
            if len({o[0] for o in own}) != len(own) or not own:
                raise ValueError(f"{eid}/{m['id']}: missing or duplicate own-side observations")
            markers[m["id"]] = {"id": m["id"], "number": number_of[m["id"]], "side": m["side"],
                                "frames": [o[0] for o in own], "points": own}

        # OPENING: boxes on their frames plus the direction reference callout.
        directions = {d["id"]: d for d in lay["directions"]}
        if set(directions) != {"d1", "d2"}:
            raise ValueError(f"{eid}: expected directions d1 and d2")
        ref = {(d["reference_frame"], d["x"], d["y"]) for d in directions.values()}
        if len(ref) != 1:
            raise ValueError(f"{eid}: d1/d2 use different reference anchors; renderer assumes one")
        ref_frame, ref_x, ref_y = ref.pop()
        boxes = {frame_index(b["frame_id"]): (b["x0"], b["y0"], b["x1"], b["y1"]) for b in lay["boundary_boxes"]}
        opening_frames = sorted(set(boxes) | {frame_index(ref_frame)})
        direction_text = {}
        memory_direction_text = {}
        for did, direction in directions.items():
            n = frame_index(direction["reference_frame"])
            phrase = spec.DIRECTION_IMAGE_PHRASE.format(n=n)
            text = direction["text"].strip()
            if text.count(phrase) != 1 or text.count(spec.DIRECTION_ARROW_SENTENCE) != 1:
                raise ValueError(f"{eid}/{did}: direction text does not follow the published template")
            direction_text[did] = text.replace(spec.DIRECTION_IMAGE_PHRASE.format(n=n),
                                               f"the opening marked OPENING in Image {n}")
            memory_direction_text[did] = text.replace(phrase, spec.MEMORY_DIRECTION_PHRASE) \
                                             .replace(spec.DIRECTION_ARROW_SENTENCE, "")

        # Render the 12 model-input frames.
        rendered = []
        for frame in frames:
            k = frame_index(frame["id"])
            source = site / frame["image"]
            if sha256_file(source) != frame["sha256"]:
                raise ValueError(f"{eid}/{frame['id']}: source image hash mismatch")
            drawn = [(mk["number"], x, y) for mk in markers.values() for (fi, x, y) in mk["points"] if fi == k]
            target = out / "images" / eid / f"image_{k:02d}.jpg"
            digest = render.render_frame(source, target, markers=sorted(drawn), box=boxes.get(k),
                                         anchor=(ref_x, ref_y) if k == frame_index(ref_frame) else None)
            rendered.append({"index": k, "path": str(target.relative_to(out)), "sha256": digest,
                             "source_sha256": frame["sha256"], "markers": sorted(n for n, _, _ in drawn),
                             "opening_box": k in boxes, "opening_callout": k == frame_index(ref_frame)})

        episodes_meta.append({
            "episode_id": eid, "split": split, "frames": rendered,
            "markers": {mid: {"number": mk["number"], "side": mk["side"], "frames": mk["frames"]}
                        for mid, mk in sorted(markers.items())},
            "opening_frames": opening_frames, "direction_text": direction_text,
            "memory_direction_text": memory_direction_text, "condition_text": {
                "open": conditions_text["open"], "sealed": conditions_text["sealed"]},
        })

        surfaces = answers_ep["surfaces"]
        boundary = answers_ep["boundary"]
        blockage = checks["boundary"]["blockage"]

        def entry_facts(mid):
            s = surfaces[mid]
            hid = s.get("hierarchy_id")
            entry = hid if hid in hierarchy else None
            return {"entry": entry, "type": type_of.get(entry) if entry else None,
                    "reflectance": s.get("reflectance"), "finish": s.get("finish"),
                    "shelter": s.get("shelter")}

        facts = {mid: entry_facts(mid) for mid in markers}
        oracle_facts[eid] = {
            "markers": {str(markers[mid]["number"]): {**facts[mid], "frames": markers[mid]["frames"],
                                                     "side": markers[mid]["side"]} for mid in markers},
            "opening": {"frames": opening_frames,
                        "kind": "door" if boundary.get("kind") in spec.DOOR_KINDS else boundary.get("kind"),
                        "see_through": boundary.get("pane_transparency"),
                        "glazing": boundary.get("glazing"), "state": boundary.get("observed_state")},
        }

        def add(item, gold, eligible, tags=None):
            item = {"item_id": item["item_id"], "episode_id": eid, "split": split, **item,
                    "max_tokens": spec.MAX_TOKENS[item["family"]]}
            items.append(item)
            answers.append({"item_id": item["item_id"], "family": item["family"], "episode_id": eid,
                            "split": split, "gold": gold, "eligible": eligible, "tags": tags or {}})

        # P_surface: one item per marker, the form's surface questions.
        for mid in sorted(markers, key=lambda m: markers[m]["number"]):
            f = facts[mid]
            n = markers[mid]["number"]
            gold = {"reference_entry": f["entry"], "reference_type": f["type"],
                    "reflectance": f["reflectance"], "finish": f["finish"], "shelter": f["shelter"]}
            eligible = {"reference_entry": f["entry"] is not None,
                        "reference_type": f["type"] is not None,
                        "reflectance": f["reflectance"] in ("reflective", "non_reflective"),
                        "finish": f["finish"] in spec.FINISH and f["finish"] not in ("other", spec.NOT_SURE),
                        "shelter": f["shelter"] in ("overhead", "slats_lattice", "none", "partial")}
            for field, ok in eligible.items():
                if not ok:
                    qc["excluded_fields"].append({"episode_id": eid, "marker": mid, "field": field,
                                                  "value": gold[field]})
            add({"item_id": f"P_surface:{eid}:{n}", "family": "P_surface", "marker": n,
                 "marker_frames": markers[mid]["frames"]}, gold, eligible, {"side": markers[mid]["side"]})

        # P_opening: the form's five opening questions.
        kind = "door" if boundary.get("kind") in spec.DOOR_KINDS else boundary.get("kind")
        gold = {"kind": kind, "width": checks["boundary"].get("width_class"),
                "see_through": boundary.get("pane_transparency"), "blocking": blockage,
                "state": boundary.get("observed_state")}
        options = {"kind": spec.KIND, "width": spec.WIDTH, "see_through": spec.SEE_THROUGH,
                   "blocking": spec.BLOCKING, "state": spec.STATE}
        eligible = {k: gold[k] in options[k] and gold[k] != spec.NOT_SURE for k in gold}
        add({"item_id": f"P_opening:{eid}", "family": "P_opening", "opening_frames": opening_frames},
            gold, eligible)

        # A_exposure and B_passage: one item per direction x condition.
        porosity = {mid: hierarchy[facts[mid]["entry"]].get("legacy_porosity_label") if facts[mid]["entry"] else None
                    for mid in markers}
        for did in ("d1", "d2"):
            for condition in ("open", "sealed"):
                grid, grid_ok = {}, {}
                for mid in markers:
                    reach = surfaces[mid]["reachable"][did][condition]
                    key = f"marker_{markers[mid]['number']}"
                    grid[key] = {"sun": _hit(reach["sun"]), "rain": _hit(reach["rain"])}
                    grid_ok[key] = {"sun": grid[key]["sun"] is not None, "rain": grid[key]["rain"] is not None}
                add({"item_id": f"A_exposure:{eid}:{did}:{condition}", "family": "A_exposure",
                     "direction": did, "condition": condition, "pair_id": f"A_exposure:{eid}:{did}"},
                    grid, grid_ok,
                    {"side": {f"marker_{markers[m]['number']}": markers[m]["side"] for m in markers},
                     "porosity": {f"marker_{markers[m]['number']}": porosity[m] for m in markers},
                     "shelter": {f"marker_{markers[m]['number']}": facts[m]["shelter"] for m in markers},
                     "outdoor_cover": answers_ep["scene"].get("shelter")})
                raw = checks["opening_passage"][did][condition]
                if raw == [ND] or raw is None:
                    passes = None
                elif raw == ["none"]:
                    passes = ["nothing"]
                else:
                    if not set(raw) <= set(spec.PASSAGE_CHANNELS):
                        raise ValueError(f"{eid}: unexpected passage values {raw}")
                    passes = sorted(raw)
                b_ok = passes is not None and eid not in spec.B_QC_EXCLUDED
                add({"item_id": f"B_passage:{eid}:{did}:{condition}", "family": "B_passage",
                     "direction": did, "condition": condition, "pair_id": f"B_passage:{eid}:{did}"},
                    {"passes": passes}, {"passes": b_ok},
                    {"draft_rule": b_rule_tag(boundary, blockage, condition, passes),
                     "outdoor_cover": answers_ep["scene"].get("shelter"),
                     "qc_excluded": spec.B_QC_EXCLUDED.get(eid)})

        # V_reseen: the form's "still visible after crossing" question per indoor marker.
        for mid in sorted((m for m in markers if markers[m]["side"] == "indoor"), key=lambda m: markers[m]["number"]):
            raw = checks["indoor_visibility"][mid]
            if raw == [ND] or raw is None:
                images = None
            elif raw == ["none"]:
                images = ["none"]
            else:
                images = sorted((str(frame_index(f)) for f in raw), key=int)
                if not set(images) <= set(spec.EXTERIOR_IMAGES):
                    raise ValueError(f"{eid}/{mid}: visibility outside images 7-12")
            add({"item_id": f"V_reseen:{eid}:{markers[mid]['number']}", "family": "V_reseen",
                 "marker": markers[mid]["number"], "marker_frames": markers[mid]["frames"]},
                {"images": images}, {"images": images is not None})

        # D and C pools: indoor x exterior pairs with usable reference entries.
        indoor = [m for m in markers if markers[m]["side"] == "indoor"]
        exterior = [m for m in markers if markers[m]["side"] == "exterior"]
        for i, j in itertools.product(indoor, exterior):
            fi, fj = facts[i], facts[j]
            if fi["entry"] and fj["entry"] and not ({fi["type"], fj["type"]} & spec.D_EXCLUDED_TYPES):
                qc.setdefault("_d_pool", []).append((eid, i, j, fi["type"] == fj["type"]))
            ei, ej = fi["entry"], fj["entry"]
            if ei and ej and not ({ei, ej} & spec.C_EXCLUDED_ENTRIES):
                hi, hj = hierarchy[ei], hierarchy[ej]
                if hi.get("vhc_class") in VHC_ORDER and hj.get("vhc_class") in VHC_ORDER \
                        and not hi.get("vhc_class_contested") and not hj.get("vhc_class_contested"):
                    qc.setdefault("_c_pool", []).append((eid, i, j, hi["vhc_class"], hj["vhc_class"]))

        # Memory targets: indoor markers not visible in any of images 7-12 (annotator_1).
        for mid in indoor:
            if checks["indoor_visibility"][mid] == ["none"]:
                qc.setdefault("_memory_targets", []).append((eid, mid))
        qc.setdefault("_markers", {})[eid] = markers
        qc.setdefault("_facts", {})[eid] = facts
        qc.setdefault("_surfaces", {})[eid] = surfaces

    # ── D: balanced same/different selection over all episodes ──────────────
    pool = qc.pop("_d_pool", [])
    same = [p for p in pool if p[3]]
    diff = [p for p in pool if not p[3]]
    rng = _rng(seed, "D_select")
    diff_sel = sorted(rng.sample(diff, min(len(same), len(diff)))) if same else []
    d_selected = sorted(same + diff_sel)
    qc["D_pool"] = {"same": len(same), "different": len(diff), "selected": len(d_selected)}
    for eid, i, j, is_same in d_selected:
        markers, facts = qc["_markers"][eid], qc["_facts"][eid]
        a, b = (i, j) if _rng(seed, "D_order", eid, i, j).random() < 0.5 else (j, i)
        split = "dev" if eid in spec.DEV_EPISODES else "test"
        item = {"item_id": f"D_same_type:{eid}:{markers[a]['number']}-{markers[b]['number']}",
                "family": "D_same_type", "episode_id": eid, "split": split,
                "marker_a": markers[a]["number"], "frames_a": markers[a]["frames"],
                "marker_b": markers[b]["number"], "frames_b": markers[b]["frames"],
                "max_tokens": spec.MAX_TOKENS["D_same_type"]}
        items.append(item)
        answers.append({"item_id": item["item_id"], "family": "D_same_type", "episode_id": eid, "split": split,
                        "gold": {"answer": "same" if is_same else "different"}, "eligible": {"answer": True},
                        "tags": {"type_a": facts[a]["type"], "type_b": facts[b]["type"]}})

    # ── C: all different-class pairs plus half as many same-class pairs ──────
    pool = qc.pop("_c_pool", [])
    c_diff = [p for p in pool if p[3] != p[4]]
    c_same = [p for p in pool if p[3] == p[4]]
    rng = _rng(seed, "C_select")
    c_selected = sorted(c_diff + sorted(rng.sample(c_same, min(len(c_same), len(c_diff) // 2))))
    qc["C_pool"] = {"different": len(c_diff), "same": len(c_same), "selected_pairs": len(c_selected)}
    for eid, i, j, vi, vj in c_selected:
        markers = qc["_markers"][eid]
        first0, second0 = (i, j) if _rng(seed, "C_order", eid, i, j).random() < 0.5 else (j, i)
        v = {i: vi, j: vj}
        split = "dev" if eid in spec.DEV_EPISODES else "test"
        numbers = sorted((markers[i]["number"], markers[j]["number"]))
        pair_key = f"C_heating:{eid}:{numbers[0]}-{numbers[1]}"
        # v3: every pair is asked in both orders, so position bias cancels and is measurable.
        for first, second, order in ((first0, second0, "original"), (second0, first0, "swapped")):
            pair_id = f"C_heating:{eid}:{markers[first]['number']}-{markers[second]['number']}"
            for ask in ("more", "less"):
                if v[first] == v[second]:
                    gold = "about_the_same"
                else:
                    first_more = VHC_ORDER[v[first]] < VHC_ORDER[v[second]]   # lower heat capacity warms more
                    gold = "first" if first_more == (ask == "more") else "second"
                item = {"item_id": f"{pair_id}:{ask}", "family": "C_heating", "episode_id": eid, "split": split,
                        "marker_a": markers[first]["number"], "frames_a": markers[first]["frames"],
                        "marker_b": markers[second]["number"], "frames_b": markers[second]["frames"],
                        "ask": ask, "pair_id": pair_id, "pair_key": pair_key,
                        "max_tokens": spec.MAX_TOKENS["C_heating"]}
                items.append(item)
                answers.append({"item_id": item["item_id"], "family": "C_heating", "episode_id": eid, "split": split,
                                "gold": {"answer": gold}, "eligible": {"answer": True},
                                "tags": {"vhc_first": v[first], "vhc_second": v[second], "exploratory": True,
                                         "order": order}})

    # ── Memory items ──────────────────────────────────────────────────────────
    targets = qc.pop("_memory_targets", [])
    m_d_pool = []
    for eid, mid in targets:
        markers, facts = qc["_markers"][eid], qc["_facts"][eid]
        for j in (m for m in markers if markers[m]["side"] == "exterior"):
            if facts[mid]["entry"] and facts[j]["entry"] and not ({facts[mid]["type"], facts[j]["type"]} & spec.D_EXCLUDED_TYPES):
                m_d_pool.append((eid, mid, j, facts[mid]["type"] == facts[j]["type"]))
    md_same = [p for p in m_d_pool if p[3]]
    md_diff = [p for p in m_d_pool if not p[3]]
    rng = _rng(seed, "M_D_select")
    md_selected = sorted(md_same + sorted(rng.sample(md_diff, min(len(md_same), len(md_diff)))))
    qc["memory"] = {"targets": len(targets), "applyD_pool_same": len(md_same),
                    "applyD_pool_different": len(md_diff), "applyD_selected": len(md_selected)}
    for eid, mid in targets:
        markers, facts, surfaces = qc["_markers"][eid], qc["_facts"][eid], qc["_surfaces"][eid]
        mk = markers[mid]
        last = max(mk["frames"])
        split = "dev" if eid in spec.DEV_EPISODES else "test"
        recall_rounds = sorted({k for k in (last, last + 2, last + 4, last + 8, 12) if last <= k <= 12})
        post_rounds = sorted({k for k in (7, 12, last + 4, last + 8) if 7 <= k <= 12})
        f = facts[mid]
        base = {"episode_id": eid, "split": split, "marker": mk["number"], "marker_frames": mk["frames"],
                "last_seen": last}
        rec = {"item_id": f"M_recall:{eid}:{mk['number']}", "family": "M_recall", **base,
               "rounds": recall_rounds, "max_tokens": spec.MAX_TOKENS["M_recall"]}
        items.append(rec)
        answers.append({"item_id": rec["item_id"], "family": "M_recall", "episode_id": eid, "split": split,
                        "gold": {"reference_entry": f["entry"], "reference_type": f["type"],
                                 "reflectance": f["reflectance"]},
                        "eligible": {"reference_entry": f["entry"] is not None,
                                     "reference_type": f["type"] is not None,
                                     "reflectance": f["reflectance"] in ("reflective", "non_reflective")},
                        "tags": {}})
        grid, ok = {}, {}
        for sid, did, condition in spec.SCENARIOS:
            reach = surfaces[mid]["reachable"][did][condition]
            grid[sid] = {"sun": _hit(reach["sun"]), "rain": _hit(reach["rain"])}
            ok[sid] = {"sun": grid[sid]["sun"] is not None, "rain": grid[sid]["rain"] is not None}
        app = {"item_id": f"M_applyA:{eid}:{mk['number']}", "family": "M_applyA", **base,
               "rounds": post_rounds, "max_tokens": spec.MAX_TOKENS["M_applyA"]}
        items.append(app)
        answers.append({"item_id": app["item_id"], "family": "M_applyA", "episode_id": eid, "split": split,
                        "gold": grid, "eligible": ok, "tags": {}})
    for eid, mid, j, is_same in md_selected:
        markers = qc["_markers"][eid]
        mk, partner = markers[mid], markers[j]
        last = max(mk["frames"])
        first_partner = min(partner["frames"])
        rounds = sorted({k for k in (7, 12, last + 4, last + 8) if max(7, first_partner) <= k <= 12})
        split = "dev" if eid in spec.DEV_EPISODES else "test"
        item = {"item_id": f"M_applyD:{eid}:{mk['number']}-{partner['number']}", "family": "M_applyD",
                "episode_id": eid, "split": split, "marker": mk["number"], "marker_frames": mk["frames"],
                "last_seen": last, "partner": partner["number"], "partner_frames": partner["frames"],
                "rounds": rounds, "max_tokens": spec.MAX_TOKENS["M_applyD"]}
        items.append(item)
        answers.append({"item_id": item["item_id"], "family": "M_applyD", "episode_id": eid, "split": split,
                        "gold": {"answer": "same" if is_same else "different"}, "eligible": {"answer": True},
                        "tags": {}})

    for key in ("_markers", "_facts", "_surfaces"):
        qc.pop(key, None)

    # ── the site's readiness gates, applied after selection so that every kept item
    # keeps the identity and answer it would have without the gates ──────────────
    kept_items, kept_answers = [], []
    for item, answer in zip(items, answers):
        eid = item["episode_id"]
        numbers = {item.get(k) for k in ("marker", "marker_a", "marker_b", "partner")} - {None}
        failed = sorted(n for n in numbers if f"{eid}:{n}" in gates["failed_markers"])
        if eid in gates["failed_scenes"] and item["family"] in spec.TRANSITION_FAMILIES:
            gates["dropped_items"].append({"item_id": item["item_id"], "reason": "scene gate"})
            continue
        if failed:
            gates["dropped_items"].append({"item_id": item["item_id"], "reason": f"marker identity {failed}"})
            continue
        if item["family"] == "A_exposure":
            for key in answer["eligible"]:
                if f"{eid}:{key.split('_')[1]}" in gates["failed_markers"]:
                    answer["eligible"][key] = {"sun": False, "rain": False}
                    gates["unscored_cells"].append(f"{item['item_id']}:{key}")
        kept_items.append(item)
        kept_answers.append(answer)
    items, answers = kept_items, kept_answers
    qc["gates"] = gates

    # ── the annotator's pending cells: unscored until they re-answer or confirms ──
    marker_number = {e["episode_id"]: {mid: m["number"] for mid, m in e["markers"].items()} for e in episodes_meta}
    by_id = dict(zip([i["item_id"] for i in items], answers))
    applied = []
    for cell in pending:
        eid = cell["episode_id"]
        if cell["family"] == "A_exposure":
            key = f"marker_{marker_number[eid][cell['marker_id']]}"
            for condition in cell["conditions"]:
                answer = by_id.get(f"A_exposure:{eid}:{cell['direction']}:{condition}")
                if answer is None:
                    continue
                for channel in cell["channels"]:
                    if answer["eligible"][key][channel]:
                        answer["eligible"][key][channel] = False
                        answer["tags"].setdefault("pending", []).append(f"{key}.{channel}")
                        applied.append(f"{answer['item_id']}:{key}.{channel}")
        elif cell["family"] == "B_passage":
            answer = by_id.get(f"B_passage:{eid}:{cell['direction']}:{cell['condition']}")
            if answer is not None and answer["eligible"]["passes"]:
                answer["eligible"]["passes"] = False
                answer["tags"]["pending"] = cell["reason"]
                applied.append(answer["item_id"])
        else:
            raise ValueError(f"Unknown pending family {cell['family']}")
    qc["corrections"] = {"relabels": corrections["relabel"] if corrections else [], "pending_applied": applied}

    # Integrity: unique IDs, no answer keys inside model-visible rows.
    ids = [row["item_id"] for row in items]
    if len(ids) != len(set(ids)) or ids != [row["item_id"] for row in answers]:
        raise ValueError("Item/answer identity mismatch")
    for row in items:
        if {"gold", "eligible", "tags"} & set(row):
            raise ValueError("Answer fields leaked into a model-visible item")

    _write_jsonl(out / "items.jsonl", items)
    _write_jsonl(out / "answers.jsonl", answers)
    _write_json(out / "episodes.json", episodes_meta)
    _write_json(out / "oracle_facts.json", oracle_facts)
    _write_json(out / "qc.json", qc)
    _write_json(out / "material_types.json", {k: {"label": v[0], "entries": list(v[1])}
                                              for k, v in spec.MATERIAL_TYPES.items()})
    (out / "catalogue.txt").write_text(catalogue_text(catalogue_ids) + "\n")
    code_dir = Path(__file__).resolve().parent
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            files[str(path.relative_to(out))] = sha256_file(path)
    manifest = {
        "schema": "blockmind_l2_pilot_dataset_v2", "prompt_version": spec.PROMPT_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(), "seed": seed,
        "sources": src["paths"], "source_sha256": src["hashes"],
        "annotator": export["annotator"], "export_updated_at": export["updated_at"],
        "task_id": export["task_id"], "build_id": export["build_id"],
        "episodes": [e["episode_id"] for e in episodes_meta],
        "code_sha256": {p.name: sha256_file(p) for p in (code_dir / "spec.py", code_dir / "dataset.py",
                                                         code_dir / "render.py")},
        "counts": dict(Counter(row["family"] for row in items)),
        "files": files,
        "reference_status": "single annotator (annotator_1), provisional directions, unapproved B/C rules; pilot only",
        "corrections": {"relabels": len(corrections["relabel"]) if corrections else 0,
                        "pending_unscored": len(applied)},
        "gates": {"failed_scenes": gates["failed_scenes"], "failed_markers": gates["failed_markers"],
                  "dropped_items": len(gates["dropped_items"]), "unscored_cells": len(gates["unscored_cells"])},
    }
    _write_json(out / "manifest.json", manifest)
    return manifest


def load(dataset_dir):
    """Load a frozen dataset and verify every recorded file hash."""
    root = Path(dataset_dir).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    for relative, digest in manifest["files"].items():
        if sha256_file(root / relative) != digest:
            raise ValueError(f"Dataset file changed after freezing: {relative}")

    def rows(name):
        return [json.loads(line) for line in (root / name).read_text().splitlines() if line.strip()]
    return {"root": root, "manifest": manifest, "items": rows("items.jsonl"),
            "answers": {row["item_id"]: row for row in rows("answers.jsonl")},
            "episodes": {e["episode_id"]: e for e in json.loads((root / "episodes.json").read_text())},
            "oracle": json.loads((root / "oracle_facts.json").read_text()),
            "catalogue_text": (root / "catalogue.txt").read_text().rstrip("\n")}
