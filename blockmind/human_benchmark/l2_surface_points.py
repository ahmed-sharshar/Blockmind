"""Level 1 points from the Level 2 export: human-labelled surface markers, no new annotation.

Each Level 2 episode has eight surface markers (four indoor, four exterior). The marker
position was sampled automatically from the Matterport instance mask on an anchor frame and
the annotator confirmed it ("anchor_correct"). The annotator then gave, per marker, the
object name, the material (an exact v2.7 catalogue entry plus its display name) and the
binary visible reflectance (`surface_label_audit` records these fields as human). Those are
the same four Level 1 inputs/answers, so each confirmed marker becomes one Level 1 point:
the full-resolution anchor frame with the frozen red-dot overlay, the frozen per-object
option list, and the frozen prompts.

The 736 Level 1 points are copied verbatim (same IDs, images, answers and physics
references). New points get their own `l2s_` IDs and the split of their scan in the frozen
v1 assignment. Explicit, pre-inference policy:
  - object name: the frozen Level 1 object list (plus the alias counter -> countertop);
    markers on other objects are excluded (no option list exists for them)
  - material: the catalogue entry maps to a frozen Level 1 broad category (table below);
    coatings with no named substrate and free-text "other" materials stay unscored
  - physics: the exact catalogue entry the annotator chose (no family expansion), through
    the same consensus/exclusion rules as Level 1; coatings use the named substrate only
  - episodes still in progress: points are predicted but never scored (as Level 1 drafts)
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from collections import Counter
from pathlib import Path

from blockmind import config
from . import dataset as original
from . import physics_reference as pr
from .all_aspects_dataset import apply_reference_eligibility
from .rendering import render_point, sha256_file

VERSION = "human_all_aspects_v2_20261027"
OBJECT_ALIASES = {**original.OBJECT_ALIASES, "counter": "countertop"}
COATINGS = {"paint_matte", "paint_semigloss", "lime_wash"}
# catalogue entry -> frozen Level 1 broad category; the Level 1 family lists define the groups
_FAMILIES = {"wood": pr.SOLID_WOODS, "plaster": pr.PLASTERS, "stone or stone composite": pr.NATURAL_STONES,
             "concrete": pr.CONCRETES, "ceramic": pr.CERAMICS, "brick": pr.BRICKS, "metal": pr.METALS,
             "glass": pr.GLASSES}
BROAD_BY_ENTRY = {key: label for label, keys in _FAMILIES.items() for key in keys}
BROAD_BY_ENTRY.update({
    "engineered_wood": "wood",              # visible wood veneer; Level 1 maps "wood veneer" to wood
    "mirror_reflective_glass": "glass",     # Level 1 maps "mirror glass" to glass
    "carpet": "textile",                    # Level 1 maps "carpet" to textile
    "fabric_upholstery": "textile",
    "gypsum_board": "drywall",              # Level 1 maps "painted drywall" to drywall
    "painted_concrete_exterior": "concrete",  # the entry names its concrete substrate
    # for the complete export (all 56 episodes); no entry above changed
    "cross_laminated_timber_clt": "wood",   # solid timber panel
    "mdf": "wood",                          # engineered wood product, as engineered_wood
    "painted_metal_exterior": "metal",      # the entry names its metal substrate
    "gravel_crushed_stone": "stone or stone composite",
})
NO_BROAD_CATEGORY = {
    "fiber_cement_board": "no_frozen_level1_broad_category",
    "grass_turf": "no_frozen_level1_broad_category",
    "__other__": "free_text_other_material_unreviewed",
    **{key: "coating_without_named_substrate" for key in COATINGS},
}


def sample_id(episode_id: str, marker_id: str) -> str:
    return "l2s_" + hashlib.sha256(f"{episode_id}|{marker_id}".encode()).hexdigest()[:20]


def broad_label(entry: str, substrate: str | None) -> tuple[str | None, str | None]:
    if entry in COATINGS and substrate:
        entry = substrate
    if entry in BROAD_BY_ENTRY:
        return BROAD_BY_ENTRY[entry], None
    if entry in NO_BROAD_CATEGORY:
        return None, NO_BROAD_CATEGORY[entry]
    raise ValueError(f"Unreviewed Level 2 catalogue entry: {entry!r}; add it to the policy first")


def entry_reference(raw_material: str, entry: str, substrate: str | None, object_name: str) -> dict:
    """Physics reference from the exact catalogue entry the annotator selected."""
    if entry in COATINGS:
        keys = [substrate] if substrate else []
        reason = ("Coating over a named substrate: bulk properties of the substrate entry." if substrate else
                  "Coating with no named substrate: no defensible bulk material.")
    elif entry == "__other__":
        keys, reason = [], "Free-text material outside the catalogue: no reference."
    else:
        keys, reason = [entry], "Annotator selected this exact v2.7 catalogue entry; no family expansion."
    mapping = pr._mapping(keys, reason)
    document, digest = pr._catalogue()
    materials = document["materials"]
    return {
        "version": pr.VERSION, "raw_human_material": raw_material,
        "normalized_human_material": original.clean(raw_material), "object_context": object_name,
        "candidate_keys": keys, "mapping_reason": reason, "mapping_assumptions": [],
        "required_unadopted_assumption": None, "mapping_is_proxy": False,
        "assembly_warnings": ["The named material is not a whole object, installed assembly, or connected-room property."],
        "candidate_entries": {key: deepcopy(materials[key]) for key in keys if key in materials},
        "source": {"path": str(config.HIERARCHY_V27), "sha256": digest,
                   "schema_version": document.get("header", {}).get("schema_version"),
                   "reference_kind": "human_selected_catalogue_entry", "independently_verified_measurements": False,
                   "policy_version": VERSION},
        **{name: pr._dimension_reference(keys, materials, mapping, name) for name in pr.DIMENSION_POLICY},
    }


def surface_markers(export: dict, site_dataset: dict):
    """Yield (episode, layout marker, surface answer, anchor check, frame) for every marker."""
    layout = {e["episode_id"]: e for e in export["tasks"]["layout"]["episodes"]}
    frames = {e["id"]: {f["id"]: f for f in e["frames"]} for e in site_dataset["episodes"]}
    scans = {e["id"]: e["scan_id"] for e in site_dataset["episodes"]}
    for episode in export["episodes"]:
        eid = episode["episode_id"]
        for marker in layout[eid]["markers"]:
            surface = (episode["answers"].get("surfaces") or {}).get(marker["id"]) or {}
            check = ((episode.get("checks") or {}).get("surfaces") or {}).get(marker["id"]) or {}
            yield (episode, layout[eid], marker, surface, check.get("anchor_correct"),
                   frames[eid][marker["anchor_frame"]], scans[eid])


def prepare_expanded_dataset(base: Path, export: Path, l2_site: Path, out: Path) -> dict:
    base, export, l2_site, out = (Path(p).resolve() for p in (base, export, l2_site, out))
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"Refusing to overwrite a frozen dataset: {out}")
    declared = json.loads((base / "source_manifest.json").read_text())
    for name, expected in declared["files"].items():
        if sha256_file(base / name) != expected:
            raise ValueError(f"Base dataset checksum mismatch: {name}")
    payload = json.loads(export.read_text())
    if payload.get("schema") != "blockmind_l2_annotations_v2":
        raise ValueError("Expected a Level 2 v2 annotation export")
    site_dataset = json.loads((l2_site / "dataset.json").read_text())
    if site_dataset["build_id"] != payload["build_id"]:
        raise ValueError("Level 2 export and site build differ")
    human_fields = {(a["episode_id"], a["marker_id"]): a["human"] for a in payload["surface_label_audit"]}
    splits = json.loads((base / "scene_splits.json").read_text())
    base_items = original.read_jsonl(base / "items.jsonl")
    base_answers = original.read_jsonl(base / "answers.jsonl")
    base_points = {}
    for a in base_answers:
        base_points.setdefault(a["task_id"], []).append(a)

    items, answers, coverage, references = [], [], [], {}
    source_images = {}
    out.mkdir(parents=True)
    for episode, layout, marker, surface, anchor, frame, scan in surface_markers(payload, site_dataset):
        eid, mid = episode["episode_id"], marker["id"]
        row = {"episode_id": eid, "marker_id": mid, "scene_id": scan, "side": marker["side"],
               "episode_status": episode["status"], "anchor_correct": anchor,
               "object_name": surface.get("object_name"), "material": surface.get("material"),
               "hierarchy_id": surface.get("hierarchy_id"), "reflectance": surface.get("reflectance")}
        reason = None
        if layout["disposition"] != "include" or episode["status"] == "excluded":
            reason = "episode_excluded"
        elif not (surface.get("object_name") and surface.get("material") and surface.get("reflectance")):
            reason = "surface_not_labelled"
        elif anchor != "yes":
            reason = "anchor_not_confirmed" if anchor is None else "anchor_marked_incorrect"
        elif surface["reflectance"] not in ("reflective", "non_reflective"):
            reason = "reflectance_not_binary"
        obj = None
        if reason is None:
            human = human_fields.get((eid, mid)) or {}
            if (human.get("object_name"), human.get("material"), human.get("hierarchy_id")) != \
                    (surface["object_name"], surface["material"], surface.get("hierarchy_id")):
                raise ValueError(f"{eid}/{mid}: surface answer differs from its human-label audit")
            obj = OBJECT_ALIASES.get(original.clean(surface["object_name"]), original.clean(surface["object_name"]))
            if obj not in original.CANDIDATES:
                reason = "object_not_in_frozen_level1_object_list"
        row["decision"] = reason or "included"
        coverage.append(row)
        if reason:
            continue

        sid = sample_id(eid, mid)
        source = l2_site / frame["image"]
        if sha256_file(source) != frame["sha256"]:
            raise ValueError(f"{eid}/{frame['id']}: site frame changed")
        width, height = frame["width"], frame["height"]
        x, y = min(int(marker["x"] * width), width - 1), min(int(marker["y"] * height), height - 1)
        image = render_point(source, out / "images" / f"{sid}.png", x, y, (width, height))
        source_images[str(source)] = frame["sha256"]
        task_id = f"{scan}__{Path(frame['source_image']).stem}"
        split = splits["assignments"][scan]
        entry = surface.get("hierarchy_id") or "__other__"
        substrate = surface.get("substrate_hierarchy_id") if surface.get("substrate_known") == "yes" else None
        label, why = broad_label(entry, substrate)
        reasons = [why] if why else []
        if label is not None and label not in original.CANDIDATES[obj]:
            reasons.append("broad_category_not_in_frozen_object_options")
        eligible_material = label is not None and not reasons
        status = "complete" if episode["status"] == "complete" else "in_progress"
        # same-image duplicate guard against the Level 1 points
        near_l1 = [a["sample_id"] for a in base_points.get(task_id, [])
                   if abs(a["source_position"]["x"] - x) <= 20 and abs(a["source_position"]["y"] - y) <= 20]
        if near_l1:
            reasons.append("within_20px_of_a_level1_point_on_the_same_image")
        item = {"sample_id": sid, "scene_id": scan, "task_id": task_id, "split": split, "object_name": obj,
                "material_options": original.options_for(obj, sid, declared["seed"]), **image}
        answer = {"sample_id": sid, "scene_id": scan, "task_id": task_id, "point_id": f"{eid}:{mid}",
                  "capture_id": frame["capture_id"], "split": split, "object_name": obj,
                  "human_object": surface["object_name"], "human_material": surface["material"],
                  "material_label": label, "reflectance": surface["reflectance"],
                  "eligible_material": eligible_material and not near_l1,
                  "eligible_known_material": eligible_material and not near_l1,
                  "eligible_reflectance": not near_l1, "exclusion_reasons": reasons,
                  "source_position": {"coordinate_space": "image_asset_pixels", "origin": "top_left", "x": x, "y": y,
                                      "image_width": width, "image_height": height,
                                      "x_normalized": marker["x"], "y_normalized": marker["y"],
                                      "position_source": "automatic instance-mask sample, anchor confirmed by annotator"},
                  "source_image": str(source), "original_point": {"surface": surface, "layout_marker": marker},
                  "near_edge": min(x, y, width - 1 - x, height - 1 - y) <= 20,
                  "manual_entry": entry == "__other__",
                  "review_status": "level2_surface_label_anchor_confirmed", "independent_human_review": False,
                  "original_annotation_status": status, "source": "level2_surface",
                  "level2": {"episode_id": eid, "marker_id": mid, "side": marker["side"], "anchor_frame": frame["id"],
                             "hierarchy_id": entry, "finish": surface.get("finish"),
                             "substrate_hierarchy_id": substrate, "episode_status": episode["status"]}}
        key = (surface["material"], entry, substrate)
        if key not in references:
            references[key] = entry_reference(surface["material"], entry, substrate, obj)
        answer["physics"] = apply_reference_eligibility(answer, references[key])
        if near_l1:
            for dim in ("thermal_mass", "porosity"):
                answer["physics"][dim]["eligible"] = answer["physics"][dim]["strict_eligible"] = False
        items.append(item)
        answers.append(answer)

    new_items, new_answers = items, answers
    items = sorted(base_items + new_items, key=lambda r: r["sample_id"])
    answers = sorted(base_answers + new_answers, key=lambda r: r["sample_id"])
    if len({r["sample_id"] for r in items}) != len(items):
        raise ValueError("Duplicate sample IDs")

    def counts(rows):
        done = [a for a in rows if a["original_annotation_status"] == "complete"]
        return {"points": len(rows), "scored_points": len(done), "images": len({a["task_id"] for a in rows}),
                "scans": len({a["scene_id"] for a in rows}),
                "by_split": {s: {"points": sum(a["split"] == s for a in rows),
                                 "images": len({a["task_id"] for a in rows if a["split"] == s}),
                                 "scans": len({a["scene_id"] for a in rows if a["split"] == s})} for s in ("dev", "test")},
                "eligible": {"material": sum(a["eligible_material"] for a in done),
                             "reflectance": sum(a["eligible_reflectance"] for a in done),
                             "thermal_mass": sum(a["physics"]["thermal_mass"]["eligible"] for a in done),
                             "porosity": sum(a["physics"]["porosity"]["eligible"] for a in done)},
                "objects": dict(Counter(a["object_name"] for a in rows))}
    audit = {"version": VERSION, "base_dataset": str(base),
             "level1_points_v1": counts(base_answers), "level2_surface_points": counts(new_answers),
             "combined": counts(answers),
             "shared_images_with_level1": len({a["task_id"] for a in new_answers} & {a["task_id"] for a in base_answers}),
             "level2_markers": {"total": len(coverage), "decisions": dict(Counter(r["decision"] for r in coverage))},
             "material_exclusions": dict(Counter(r for a in new_answers for r in a["exclusion_reasons"])),
             "sources_not_used": {
                 "blockmind_points_0011_all_draft.json": "one unfinished image (2 points with empty fields) that annotator_1 also completed",
                 "level1 site images without points": "310 images need annotation",
                 "level2 boundary objects": "no confirmed point on the opening; the object mask spans frame and glazing",
                 "level2 additional marker views": "mesh-projected positions of the same surfaces (not independent points)"},
             "policy": __doc__}
    original.write_jsonl(out / "items.jsonl", items)
    original.write_jsonl(out / "answers.jsonl", answers)
    original.write_jsonl(out / "task_coverage.jsonl", original.read_jsonl(base / "task_coverage.jsonl"))
    original.write_jsonl(out / "level2_surface_coverage.jsonl", coverage)
    original.write_jsonl(out / "physics_references.jsonl",
                         original.read_jsonl(base / "physics_references.jsonl") +
                         sorted(references.values(), key=lambda r: (str(r["raw_human_material"]), r["candidate_keys"])))
    original.write_json(out / "scene_splits.json", splits)
    policy = json.loads((base / "label_policy.json").read_text())
    policy.update({"version": VERSION, "level2_surfaces": {
        "object_aliases": OBJECT_ALIASES, "broad_category_by_catalogue_entry": BROAD_BY_ENTRY,
        "no_broad_category": NO_BROAD_CATEGORY, "coatings": sorted(COATINGS), "description": __doc__}})
    original.write_json(out / "label_policy.json", policy)
    original.write_json(out / "audit.json", audit)
    original.write_json(out / "pilot_ids.json", json.loads((base / "pilot_ids.json").read_text()))
    files = ("items.jsonl", "answers.jsonl", "task_coverage.jsonl", "level2_surface_coverage.jsonl",
             "physics_references.jsonl", "scene_splits.json", "label_policy.json", "audit.json", "pilot_ids.json")
    original.write_json(out / "source_manifest.json", {
        "version": VERSION, "base_dataset": str(base), "seed": declared["seed"],
        "sources": {str(p): sha256_file(p) for p in (export, l2_site / "dataset.json", config.HIERARCHY_V27,
                                                       base / "source_manifest.json")},
        "source_images": source_images, "files": {name: sha256_file(out / name) for name in files},
        "implementation": {str(Path(__file__)): sha256_file(Path(__file__)),
                           str(Path(pr.__file__)): sha256_file(Path(pr.__file__)),
                           str(Path(original.__file__)): sha256_file(Path(original.__file__))},
        "annotation_source": "Level 1 export 310_Patch01.json (via the v1 dataset) + Level 2 export surface labels"})
    return audit
