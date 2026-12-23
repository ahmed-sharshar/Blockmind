"""The label policy that maps the annotators' Stage 1 labels onto the benchmark's classes (used by the agreement analysis, which maps each annotator's labels the same way)."""
from __future__ import annotations
from pathlib import Path
import sys
NEW = Path(__file__).resolve().parents[1]
from blockmind.human_benchmark import dataset as D, all_aspects_dataset as AA, l2_surface_points as L2  # noqa: E402
WALL_LIKE = list(D.CANDIDATES["wall"])
FURNITURE = ["wood", "textile", "metal", "plastic", "glass", "laminate", "stone or stone composite"]
MASONRY = ["stone or stone composite", "brick", "concrete", "ceramic", "metal", "plaster", "drywall", "wood"]
POLICY_V5 = {
    "version": "policy_additions_v5_20261208",
    "rule": "Added before any model sees v5; no earlier mapping changed. A label with no fitting Level 1 broad category "
            "stays unscored for material (its reflectance is still scored), as grass and 'blanco tiles' were before. "
            "Three typed-in materials outside their object's frozen options are excluded like the v1 curtain point "
            "(predicted, not scored); widening the option lists would change every existing item of that object.",
    "material_map": {                       # second-round Stage 1 labels -> existing broad categories
        "plastic": "plastic",
        "tinted glass": "glass",
        "frosted glass": "glass",
        "mineral fiber tile": "mineral fiber",   # already a ceiling option
    },
    "ambiguous_materials": {
        "grass": "no_level1_broad_category",
        "matte microcement": "cementitious_coating_substrate_unspecified",
        "mosiac": "mosaic_tile_composition_unspecified",
        "leather": "no_level1_broad_category",
    },
    "object_aliases": {"curtains": "curtain", "carpet": "floor", "rug": "floor"},
    "new_objects": {                        # objects with human-labelled points in either stage; fixed option lists
        "column": WALL_LIKE, "beam": ["wood", "concrete", "metal", "drywall", "plaster", "stone or stone composite",
                                      "plastic"],
        "cabinet": FURNITURE, "furniture": FURNITURE, "chair": FURNITURE,
        "fireplace": MASONRY, "chimney": MASONRY,
        "stairs": ["wood", "stone or stone composite", "concrete", "ceramic", "metal", "textile", "glass", "laminate"],
        "rail": list(D.CANDIDATES["balcony handrail"]),
        "tv monitor": ["glass", "plastic", "metal"],
    },
    "point_exclusions": {                   # typed-in materials outside the object's frozen option list
        "p_51f1a013f8714fed947935919ab52410": "material_outside_frozen_object_options_pending_review (ceiling: stone)",
        "p_d75e12b4e4c84b0d82f83ab8ddfea650": "material_outside_frozen_object_options_pending_review (ceiling: stone)",
        "p_eaccf302b2d4447389e602bfcd72a06f": "material_outside_frozen_object_options_pending_review (floor: glass)",
    },
    "still_excluded_stage2_objects": {
        "object / objects": "unspecified object name",
        "paint": "a coating named as the object",
        "sky / air": "not a surface",
    },
}


def apply_policy():
    D.MATERIAL_MAP.update(POLICY_V5["material_map"])
    D.AMBIGUOUS_MATERIALS.update(POLICY_V5["ambiguous_materials"])
    D.OBJECT_ALIASES.update(POLICY_V5["object_aliases"])
    D.POINT_EXCLUSIONS.update(POLICY_V5["point_exclusions"])
    L2.OBJECT_ALIASES.update(POLICY_V5["object_aliases"])
    for obj, options in POLICY_V5["new_objects"].items():
        assert obj not in D.CANDIDATES
        D.CANDIDATES[obj] = list(options)
    D.POLICY["v5_additions"] = POLICY_V5
    D.POLICY["exclusions"] += (" v5 (2026-12-08): the material entries in v5_additions.ambiguous_materials are excluded "
                               "from material and known-material tasks.")
