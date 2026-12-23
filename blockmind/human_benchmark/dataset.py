"""Freeze human answers, explicit category policy, scene splits and marked inputs.

No material matcher or inferred physical property participates in this module.
Source answers are preserved; operational coarse labels are separate fields.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .rendering import RENDER_CONFIG, render_point, sha256_file

VERSION = "human_points_v1_20260908"
MATERIAL_MAP = {
    "painted drywall": "drywall", "plaster": "plaster", "hardwood": "wood",
    "wood": "wood", "painted wood": "wood", "wood veneer": "wood",
    "glass": "glass", "mirror glass": "glass", "stone": "stone or stone composite",
    "marble": "stone or stone composite", "quartz": "stone or stone composite",
    "ceramic tile": "ceramic", "concrete": "concrete", "carpet": "textile",
    "cotton fabric": "textile", "polyester fabric": "textile", "linen fabric": "textile",
    "fabric": "textile", "wallpaper": "wallpaper", "brick": "brick",
    "vinyl": "plastic", "metal": "metal", "aluminum": "metal", "laminate": "laminate",
}
AMBIGUOUS_MATERIALS = {
    "mirror": "object_name_used_as_material_composition_unconfirmed",
    "blinds": "object_material_slot_confusion_target_object_requires_review",
    "blanco tiles": "tile_composition_unspecified",
    "laminated tiles": "laminated_assembly_composition_unspecified",
}
POINT_EXCLUSIONS = {
    "p_dac13e037edd4b699a669806824ae620":
        "manual_object_window_but_point_visually_on_curtain_pending_human_review",
}
OBJECT_ALIASES = {"window blinds": "blinds", "counter top": "countertop"}
CANDIDATES = {
    "wall": ["drywall", "plaster", "wood", "ceramic", "brick", "concrete",
             "stone or stone composite", "glass", "textile", "wallpaper", "metal", "plastic"],
    "floor": ["wood", "ceramic", "textile", "laminate", "plastic", "concrete",
              "stone or stone composite", "cork", "rubber"],
    "ceiling": ["drywall", "plaster", "wood", "metal", "concrete", "glass", "textile",
                "wallpaper", "plastic", "ceramic", "mineral fiber"],
    "door": ["wood", "glass", "metal", "laminate", "plastic", "textile"],
    "window": ["glass", "wood", "plastic", "metal", "stone or stone composite"],
    "curtain": ["textile", "plastic"],
    "mirror": ["glass", "wood", "metal", "plastic", "ceramic"],
    "countertop": ["stone or stone composite", "wood", "concrete", "metal", "ceramic",
                   "laminate", "glass"],
    "balcony handrail": ["metal", "wood", "glass", "concrete", "plastic"],
    "blinds": ["metal", "plastic", "wood", "textile", "paper"],
}
POLICY = {
    "version": VERSION, "material_map": MATERIAL_MAP, "ambiguous_materials": AMBIGUOUS_MATERIALS,
    "object_aliases": OBJECT_ALIASES, "candidates_by_object": CANDIDATES,
    "point_exclusions": POINT_EXCLUSIONS,
    "granularity": "Operational broad surface categories, not exact composition or substrate species.",
    "definitions": {
        "wood": "Solid wood, painted wood and visible wood veneer; finer raw label retained.",
        "stone or stone composite": "Natural stone/marble and human-labelled quartz countertops; composition not inferred.",
        "glass": "Glass including mirror glass; original raw wording supplied only to B conditions.",
        "textile": "Fabric and carpet surfaces, irrespective of fiber subtype.",
        "plastic": "Plastic surfaces including vinyl; not a claim about polymer type.",
        "laminate": "Surface explicitly labelled laminate; not grouped with its unknown backing.",
        "drywall": "Human-labelled painted drywall; coating preserved in raw label.",
        "wallpaper": "Human-labelled wall covering, distinguished by the source annotation from paint/plaster.",
    },
    "reflectance": "Whether the target looks reflective in this photograph, regardless of its material's usual behavior.",
    "annotation_quality": "Single-human-reference benchmark; no independent inter-annotator agreement available.",
    "exclusions": "Five ambiguous material entries excluded from material and known-material tasks; two material=blinds points also excluded from reflectance. One manual window/fabric point on a curtain excluded from all tasks pending human review. No source labels overwritten.",
    "selection": "Only complete tasks; pre-model-score rules. No human reflectance relabeling.",
    "candidates": "Fixed per object across all splits and models. Human vocabulary plus plausible catalogue-inspired distractors; never gold-inserted per item.",
}


def clean(value: str) -> str:
    return " ".join(value.casefold().split())


def read_jsonl(path: Path) -> list[dict]:
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False)+"\n" for row in rows))


def validate_source(export: Path, site: Path) -> tuple[dict, dict]:
    validator = site / "scripts" / "validate_point_export.py"
    spec = importlib.util.spec_from_file_location("blockmind_point_export_validator", validator)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load website export validator")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    payload = json.loads(export.read_text())
    return payload, module.validate_export(payload, site)




def options_for(object_name: str, sample_id: str, seed: int) -> list[dict]:
    labels = list(CANDIDATES[object_name])
    digest = hashlib.sha256(f"{seed}|{sample_id}".encode()).digest()
    random.Random(int.from_bytes(digest[:8], "big")).shuffle(labels)
    return [{"id": chr(65+i), "label": label} for i, label in enumerate(labels)]


def eligibility(raw_material: str) -> dict:
    material = clean(raw_material)
    if material not in MATERIAL_MAP and material not in AMBIGUOUS_MATERIALS:
        raise ValueError(f"Unreviewed material label: {raw_material!r}")
    known = material in MATERIAL_MAP
    reasons = [] if known else [AMBIGUOUS_MATERIALS[material]]
    return {"material_label": MATERIAL_MAP.get(material), "human_material": raw_material,
            "eligible_material": known, "eligible_known_material": known,
            "eligible_reflectance": material != "blinds", "exclusion_reasons": reasons}




