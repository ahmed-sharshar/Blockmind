"""All located human points, with independent catalogue-derived physics references.

The earlier completed-point benchmark is immutable. Its item identities, choices,
images and scoring decisions are reused verbatim; new draft points are prediction
targets, not silently promoted to completed human ground truth.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from blockmind import config
from . import dataset as original
from . import physics_reference
from .rendering import render_point, sha256_file

VERSION = "human_all_aspects_v1_20260908"


def sample_id(task_id: str, point_id: str) -> str:
    return "hp_" + hashlib.sha256((task_id + "|" + point_id).encode()).hexdigest()[:20]


def apply_reference_eligibility(answer: dict, reference: dict) -> dict:
    """Preserve catalogue consensus, independently gate primary annotation quality."""
    reference = deepcopy(reference)
    reason = None
    if answer["original_annotation_status"] != "complete":
        reason = "annotation_task_not_complete_predict_only"
    elif answer["point_id"] in original.POINT_EXCLUSIONS:
        reason = original.POINT_EXCLUSIONS[answer["point_id"]]
    for dimension in ("thermal_mass", "porosity"):
        field = reference[dimension]
        field["catalogue_eligible"] = bool(field["eligible"])
        if reason:
            field["eligible"] = False
            field["strict_eligible"] = False
            field["reasons"] = list(field.get("reasons", [])) + [reason]
    return reference


def prepare_all_dataset(base: Path, export: Path, site: Path, out: Path) -> dict:
    base, export, site, out = (Path(p).resolve() for p in (base, export, site, out))
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"Refusing to overwrite a frozen dataset: {out}")
    declared = json.loads((base / "source_manifest.json").read_text())
    for name, expected in declared["files"].items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or sha256_file(path) != expected:
            raise ValueError(f"Base dataset checksum mismatch: {name}")
    for name, expected in declared["sources"].items():
        if sha256_file(Path(name)) != expected:
            raise ValueError(f"Original source changed since completed-point freeze: {name}")
    if declared["sources"].get(str(export)) != sha256_file(export):
        raise ValueError("Requested export is not the base dataset's frozen source")
    payload, validation = original.validate_source(export, site)
    base_items = {r["sample_id"]: r for r in original.read_jsonl(base / "items.jsonl")}
    base_answers = {r["sample_id"]: r for r in original.read_jsonl(base / "answers.jsonl")}
    if set(base_items) != set(base_answers):
        raise ValueError("Base items and answers differ")
    splits = json.loads((base / "scene_splits.json").read_text())
    items, answers, task_coverage, references = [], [], [], {}
    seen, source_images = set(), {}
    out.mkdir(parents=True, exist_ok=True)
    for task in payload["tasks"]:
        task_coverage.append({"task_id": task["task_id"], "scene_id": task["scene_id"],
                              "status": task["status"], "located_points": len(task["points"]),
                              "inference_status": "located_targets" if task["points"] else "no_annotated_target"})
        if not task["points"]:
            continue
        source = site / task["image_asset"]
        source_images[str(source)] = sha256_file(source)
        for point in task["points"]:
            sid = sample_id(task["task_id"], point["point_id"])
            if sid in seen:
                raise ValueError("Duplicate point identity")
            seen.add(sid)
            if sid in base_items:
                item, answer = deepcopy(base_items[sid]), deepcopy(base_answers[sid])
                if point != answer["original_point"] or task["status"] != "complete":
                    raise ValueError("Frozen completed-point annotation changed")
                if sha256_file(Path(item["image_path"])) != item["image_sha256"]:
                    raise ValueError("Frozen target image changed")
            else:
                if task["status"] == "complete":
                    raise ValueError("Completed point unexpectedly absent from base dataset")
                position = point["position"]
                raw_object = (point.get("object_name") or {}).get("value")
                if not raw_object:
                    raise ValueError("Located draft point lacks an object name; explicit input policy required")
                obj = original.OBJECT_ALIASES.get(original.clean(raw_object), original.clean(raw_object))
                if obj not in original.CANDIDATES:
                    raise ValueError(f"Unreviewed draft object: {obj}")
                split = splits["assignments"][task["scene_id"]]
                image = render_point(source, out / "images" / f"{sid}.png", position["x"], position["y"], tuple(task["display_size"]))
                item = {"sample_id": sid, "scene_id": task["scene_id"], "task_id": task["task_id"],
                        "split": split, "object_name": obj,
                        "material_options": original.options_for(obj, sid, declared["seed"]), **image}
                material = point.get("material") or {}
                raw_material = material.get("value")
                answer = {"sample_id": sid, "scene_id": task["scene_id"], "task_id": task["task_id"],
                          "point_id": point["point_id"], "capture_id": task["capture_id"], "split": split,
                          "object_name": obj, "human_object": raw_object, "human_material": raw_material,
                          "material_label": original.MATERIAL_MAP.get(original.clean(raw_material)) if raw_material else None,
                          "reflectance": point.get("reflectance"), "eligible_material": False,
                          "eligible_reflectance": False, "eligible_known_material": False,
                          "exclusion_reasons": ["annotation_task_not_complete_predict_only"],
                          "source_position": position, "source_image": str(source), "original_point": point,
                          "near_edge": min(position["x"], position["y"], position["image_width"]-1-position["x"], position["image_height"]-1-position["y"]) <= 20,
                          "manual_entry": material.get("source") == "manual" or point["object_name"].get("source") == "other",
                          "review_status": "unfinished_annotation_predict_only", "independent_human_review": False}
            answer["original_annotation_status"] = task["status"]
            raw = answer["human_material"]
            if raw not in references:
                references[raw] = physics_reference.build_reference(raw)
            answer["physics"] = apply_reference_eligibility(answer, references[raw])
            items.append(item)
            answers.append(answer)
    if not set(base_items).issubset(seen):
        raise ValueError("All original completed points must remain in the expanded dataset")
    if len(items) != validation["n_points"]:
        raise ValueError("Every saved located point must be represented")
    items.sort(key=lambda r: r["sample_id"])
    answers.sort(key=lambda r: r["sample_id"])
    audit = {"version": VERSION, "validation": validation,
             "located_points": len(items), "located_images": len(source_images),
             "located_scans": len({i["scene_id"] for i in items}),
             "completed_points": sum(a["original_annotation_status"] == "complete" for a in answers),
             "draft_points": sum(a["original_annotation_status"] != "complete" for a in answers),
             "no_point_tasks": sum(not t["located_points"] for t in task_coverage),
             "known_material_points": sum(bool(a["human_material"]) for a in answers),
             "prediction_policy": "A/P infer every located point. B/Q infer every point with a nonempty human material, including unresolved reference labels. Scoring eligibility never prevents inference.",
             "reference_policy": "Human material and binary reflectance retain original frozen scoring decisions. Physics uses independent raw-human-material to v2.7 candidate consensus; ambiguous and draft references remain unscored, never guessed.",
             "combined_split_caveat": "All-point aggregate contains development and previously evaluated test scenes; it is not a newly unseen held-out result.",
             "splits": {}}
    for split in ("dev", "test", "all"):
        rows = [a for a in answers if split == "all" or a["split"] == split]
        audit["splits"][split] = {"points": len(rows), "images": len({a["task_id"] for a in rows}),
            "scans": len({a["scene_id"] for a in rows}),
            "eligible_material": sum(a["eligible_material"] for a in rows),
            "eligible_reflectance": sum(a["eligible_reflectance"] for a in rows),
            "eligible_known_material": sum(a["eligible_known_material"] for a in rows),
            "physics": {dim: {"eligible": sum(a["physics"][dim]["eligible"] for a in rows),
                               "strict_eligible": sum(a["physics"][dim]["strict_eligible"] for a in rows)}
                        for dim in ("thermal_mass", "porosity")}}
    original.write_jsonl(out / "items.jsonl", items)
    original.write_jsonl(out / "answers.jsonl", answers)
    original.write_jsonl(out / "task_coverage.jsonl", task_coverage)
    original.write_jsonl(out / "physics_references.jsonl", sorted(references.values(), key=lambda r: str(r.get("raw_human_material"))))
    original.write_json(out / "scene_splits.json", splits)
    original.write_json(out / "label_policy.json", {"version": VERSION, "material_reflectance": original.POLICY,
                        "physics": physics_reference.REFERENCE_POLICY, "draft_policy": "infer but exclude from primary completed-reference scores"})
    original.write_json(out / "audit.json", audit)
    pilot = json.loads((base / "pilot_ids.json").read_text())[:20]
    original.write_json(out / "pilot_ids.json", pilot)
    files = ("items.jsonl", "answers.jsonl", "task_coverage.jsonl", "physics_references.jsonl", "scene_splits.json", "label_policy.json", "audit.json", "pilot_ids.json")
    source_paths = (export, site / "tasks.json", site / "catalogue.json", config.HIERARCHY_V27,
                    base / "source_manifest.json", base / "items.jsonl", base / "answers.jsonl")
    original.write_json(out / "source_manifest.json", {
        "version": VERSION, "base_dataset": str(base), "seed": declared["seed"],
        "sources": {str(p): sha256_file(p) for p in source_paths}, "source_images": source_images,
        "files": {name: sha256_file(out / name) for name in files},
        "implementation": {str(p): sha256_file(p) for p in
                           (Path(__file__), Path(original.__file__), Path(physics_reference.__file__))},
        "annotation_source": "single human export", "physics_source": "catalogue-derived v2.7; not directly human-annotated measurements"})
    return audit
