"""Human-anchored, catalogue-derived physics references with explicit ambiguity.

These are NOT manual physics annotations or measured properties of a room.
Never pass a model prediction to this adapter. A raw human material expands to
an explicit set of plausible catalogue entries; only unanimous field labels
become nominal references. Ambiguity in one field does not erase other fields.
"""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

from blockmind import config

VERSION = "human_anchored_physics_v1"

# These sets describe material families, never a guessed composition of a room.
# The object name cannot narrow a set (e.g. window cannot imply glass).
HARDWOODS = ["hardwood_oak", "hardwood_maple", "tropical_hardwood_ipe",
             "tropical_hardwood_merbau", "tropical_hardwood_teak"]
SOLID_WOODS = HARDWOODS + ["softwood_pine", "softwood_spruce", "timber_decking",
                         "thermally_modified_wood"]
PLASTERS = ["plaster_cement", "plaster_lime", "gypsum_plaster_juss",
            "lime_surkhi_plaster", "mud_plaster_earthen", "tadelakt"]
NATURAL_STONES = ["stone_granite", "stone_marble", "stone_slate", "stone_flagstone",
                  "stone_limestone", "stone_basalt_volcanic_mena", "stone_coral_cut",
                  "laterite_stone_block", "polished_granite_chinese"]
CONCRETES = ["concrete_cast_in_place", "concrete_precast", "concrete_pavement",
             "concrete_roof_tile", "exposed_aggregate_concrete", "aac_block_chinese",
             "coral_aggregate_concrete", "volcanic_pumice_concrete"]
CERAMICS = ["ceramic_tile_glazed", "ceramic_tile_porcelain", "ceramic_tile_unglazed",
            "chinese_glazed_roof_tile", "clay_roof_tile", "kawara_tile_japanese",
            "zellige_mosaic_tile"]
BRICKS = ["brick_clay_facing", "brick_exterior_masonry",
          "brick_sand_lime_calcium_silicate", "uk_dense_engineering_brick",
          "chinese_gray_brick_qingzhuan", "clay_brick_tropical"]
METALS = ["aluminum", "stainless_steel", "steel_structural", "metal_roofing_copper",
          "metal_roofing_zinc", "metal_roofing_galvanized", "corrugated_metal_tropical"]
GLASSES = ["glass_clear_float", "glass_tempered", "glass_tinted", "glass_frosted",
           "glass_curtain_wall"]


def _mapping(keys: list[str], reason: str, **extra) -> dict:
    return {"candidate_keys": list(keys), "reason": reason, **extra}


MATERIAL_MAPPING_POLICY = {
    "painted drywall": _mapping(["gypsum_board"],
        "Human names the gypsum-board substrate. Ignore site-applied paint; do not map to paint_matte or infer wall layers."),
    "plaster": _mapping(PLASTERS, "Binder unspecified: retain cement, lime, gypsum and other catalogue plaster families."),
    "hardwood": _mapping(HARDWOODS, "Species unspecified: retain all explicitly named solid hardwood species, including tropical hardwoods."),
    "wood": _mapping(SOLID_WOODS, "Solid timber family convention: retain hard/soft species and modified solid timber; no inferred MDF or wall assembly.",
        assumptions=["The human label wood denotes solid timber, not an unspecified engineered panel or hidden backing."]),
    "painted wood": _mapping(SOLID_WOODS, "Use the same solid-wood family as wood, ignoring the site-applied paint.",
        assumptions=["The human label painted wood denotes a solid-timber material beneath the paint, not an unspecified engineered panel."]),
    "wood veneer": _mapping(SOLID_WOODS, "Bulk material of the named visible wood veneer, not the unknown backing or installed areal thermal mass.",
        assumptions=["The question concerns the veneer material itself; its substrate/backing is unknown."],
        assembly_warning="Veneer thickness and backing are unknown; no whole-panel, wall or areal property follows."),
    "glass": _mapping(GLASSES, "Solid sheet-glass family, including frosted variants. Hollow glass_block is excluded because its VHC uses assembly volume."),
    "mirror glass": _mapping(["mirror_reflective_glass"], "Human explicitly specifies glass mirror material; retain manufactured mirror state."),
    "stone": _mapping(NATURAL_STONES, "All named solid natural-stone families; no guessed granite and no resin-bound quartz countertop."),
    "marble": _mapping(["stone_marble"], "Human specifies marble. Preserve contested VHC and honed/polished finish alternatives."),
    "ceramic tile": _mapping(CERAMICS, "Retain glazed, unglazed, porcelain and regional ceramic products; object name does not select a finish."),
    "concrete": _mapping(CONCRETES, "Density/product unspecified: retain normal, lightweight and aerated bulk concretes. Coating-dependent porosity entries are not bare-concrete references."),
    "brick": _mapping(BRICKS, "Retain all catalogue fired-clay and calcium-silicate brick families; do not assume a clay-facing product."),
    "carpet": _mapping(["carpet"], "Catalogue manufactured carpet material profile, not polymer-fiber density or floor-assembly thermal mass."),
    "fabric": _mapping(["fabric_upholstery"], "Explicit household-textile family proxy; no fiber chemistry or weave is inferred.",
        proxy=True, assumptions=["Use fabric_upholstery as a nominal uncoated household-textile profile; not a measured curtain-specific property."]),
    "cotton fabric": _mapping(["fabric_upholstery"], "Explicit household-textile family proxy; preserve cotton wording without inventing cotton-specific properties.",
        proxy=True, assumptions=["Use the catalogue household-textile apparent-bulk profile, not solid cellulose constituent density."]),
    "polyester fabric": _mapping(["fabric_upholstery"], "Explicit household-textile family proxy; do not substitute solid polyester properties for a textile.",
        proxy=True, assumptions=["Use the catalogue household-textile apparent-bulk profile, not solid polyester constituent density."]),
    "linen fabric": _mapping(["fabric_upholstery"], "Explicit household-textile family proxy; no linen-specific physical measurements are available.",
        proxy=True, assumptions=["Use the catalogue household-textile apparent-bulk profile, not solid fiber constituent density."]),
    "aluminum": _mapping(["aluminum"], "Human specifies the bulk metal; no alloy, thickness or installed panel is inferred."),
    "metal": _mapping(METALS, "Retain all named bulk-metal families, excluding composite panels and site-applied paint entries."),
    "vinyl": _mapping(["vinyl_siding", "vinyl_lvt_linoleum"],
        "Historical profiles are retained as evidence only: vinyl_lvt_linoleum conflates PVC with natural linoleum and uses a linoleum/cork VHC proxy.",
        nominal_scoring=False, proxy=True,
        required_assumption="A separately declared product-specific proxy would be required to score vinyl. This adapter does not adopt that assumption."),
    "quartz": _mapping([], "No quartz-countertop composition entry; do not equate resin-bound quartz with granite or pure quartz."),
    "wallpaper": _mapping([], "No wallpaper entry and backing/coating composition is unspecified."),
    "laminate": _mapping([], "Layered surface composition unspecified; no defensible matching bulk-material entry."),
    "blinds": _mapping([], "Object name supplied in the material field; slat composition is unknown."),
    "mirror": _mapping([], "Object/finish name alone does not independently specify composition; do not infer glass from object name."),
    "blanco tiles": _mapping([], "Appearance/product wording does not specify tile composition."),
    "laminated tiles": _mapping([], "Laminate layer and backing composition unspecified."),
}

DIMENSION_POLICY = {
    "thermal_mass": {
        "field": "vhc_class", "bands": ["low", "medium", "high"],
        "quantity": "Volumetric heat capacity of the named bulk material, rho*c; not installed areal thermal mass or a hidden room assembly.",
        "unit": "MJ/(m3.K)", "boundaries": "low <0.72; medium 0.72 through 1.90; high >1.90",
        "contested_field": "vhc_class_contested", "source_class_field": "vhc_source_class",
    },
    "porosity": {
        "field": "legacy_porosity_label", "bands": ["non-porous", "semi-porous", "porous"],
        "quantity": "Historical categorical bulk-material porosity/absorption label, ignoring site-applied coatings; not measured air permeability or vapor transfer.",
        "unit": "categorical", "boundaries": "Legacy catalogue categories; no universal numerical threshold is asserted.",
        "contested_field": "porosity_contested", "source_class_field": "porosity_source_class",
    },
}

DIMENSION_KEY_EXCLUSIONS = {
    "thermal_mass": {"glass_block": "Hollow product assembly density, not bulk glass."},
    "porosity": {
        "tadelakt": "Entry nonporosity is explicitly due to a soaped/burnished surface; its bulk matrix is different and has no valid categorical bulk label here.",
        "polished_sealed_concrete_floor": "Site-applied seal controls the entry's nonporosity; do not use it as bulk concrete porosity.",
        "painted_concrete_exterior": "Entry porosity describes the coating masking the underlying concrete.",
        "painted_metal_exterior": "Entry porosity describes the factory coating; use the named bulk metal family separately.",
        "paint_matte": "Coating material, not a named bulk structural substrate.",
        "paint_semigloss": "Coating material, not a named bulk structural substrate.",
        "charred_wood_shou_sugi_ban": "Entry describes char-layer surface absorption, not the remaining bulk timber.",
    },
}

REFERENCE_POLICY = {
    "version": VERSION, "catalogue_spec": "v2.7", "materials": MATERIAL_MAPPING_POLICY,
    "dimensions": DIMENSION_POLICY, "dimension_key_exclusions": DIMENSION_KEY_EXCLUSIONS,
    "nominal_eligibility": "All candidate keys must exist and have one unanimous applicable bulk-property label. Disabled proxy mappings stay unscored.",
    "strict_eligibility": "Nominally eligible, with no contested/range-crossing/mismatched numeric band, source-needed, estimated/missing provenance, or adopted proxy/solid-wood interpretation assumption. This is a sensitivity subset, not independently verified measurement truth.",
    "not_human_physics_gt": True,
    "object_policy": "Object name can attach assembly warnings only, never narrow candidates or supply a material.",
    "excluded_quantity_mismatches": {
        "glass_block": "VHC value uses hollow full-block volume rather than bulk glass density.",
        "gravel_crushed_stone": "Loose aggregate apparent assembly volume, not solid stone.",
        "eifs_stucco": "Insulation/render assembly, not an identified plaster binder.",
        "paint_matte": "Site-applied coating, not named structural material.",
        "paint_semigloss": "Site-applied coating, not named structural material.",
        "polished_sealed_concrete_floor": "Legacy nonporous label includes sealing and is not the bulk concrete porosity requested.",
        "painted_concrete_exterior": "Use bare concrete family; this entry's porosity describes an elastomeric/acrylic coating.",
        "painted_metal_exterior": "Use bulk metal family; this entry's porosity describes its paint coating.",
        "aluminum_composite_panel": "Unknown multi-material panel, not a human label metal or aluminum.",
        "engineered_wood": "Engineered product composition/backing not asserted by the declared solid-timber interpretation of wood.",
        "mdf": "Fiber/resin board composition not asserted by the declared solid-timber interpretation of wood.",
        "glulam": "Engineered adhesive/timber assembly not asserted by the declared solid-timber interpretation of wood.",
        "cross_laminated_timber_clt": "Engineered adhesive/timber assembly not asserted by the declared solid-timber interpretation of wood.",
        "wood_fiber_insulation_board": "Insulation product, not a homogeneous solid-timber material.",
        "charred_wood_shou_sugi_ban": "VHC represents the carbon skin and porosity describes surface absorption; not a homogeneous bulk-timber quantity.",
        "bamboo_finish": "Bamboo product/coating, not a human-labelled timber species.",
        "bamboo_structural": "Bamboo is not included under the declared solid-timber label convention.",
        "woven_bamboo_panel": "Woven bamboo assembly, not an identified homogeneous wood material.",
        "natural_linoleum": "Distinct natural flooring chemistry; not silently treated as vinyl.",
        "lime_wash": "Mineral surface coating, not an identified bulk plaster binder.",
        "mudbrick_mesopotamian": "Earthen/adobe construction is not included under the explicitly declared fired-clay/calcium-silicate brick convention.",
    },
    "limitations": [
        "Candidate sets enumerate this finite catalogue, not every possible real-world material or grade.",
        "The v2.7 file is a structural migration; its source citations and measurements were not independently re-verified here.",
        "All 107 quantitative open_porosity_m3m3 values are null in the current file. Numerical pore fractions cannot be claimed.",
        "Human material labels do not establish layer thickness, backing, indoor heat capacity, airflow or room transfer.",
        "No reference is selected using evaluated-model predictions or the human visible-reflectance answer.",
        "Historical manufactured substrate_finish is not a scored dimension here; the separate appearance benchmark uses human binary reflectance. Original finish fields are retained only inside untouched catalogue provenance entries.",
    ],
}
POLICY = REFERENCE_POLICY


@lru_cache(maxsize=1)
def _catalogue() -> tuple[dict, str]:
    content = Path(config.HIERARCHY_V27).read_bytes()
    return json.loads(content), hashlib.sha256(content).hexdigest()


def _vhc_band(value: float) -> str:
    return "low" if value < 0.72 else "medium" if value <= 1.90 else "high"


def _numeric_range(value) -> tuple[float, float] | None:
    if isinstance(value, dict):
        value = [value.get("min"), value.get("max")]
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        return None
    low, high = map(float, value)
    return (low, high) if 0 <= low <= high else None


def _dimension_reference(keys: list[str], materials: dict, mapping: dict, dimension: str) -> dict:
    policy = DIMENSION_POLICY[dimension]
    values, missing, out_of_scope, contested_keys = set(), [], [], []
    weak_source_keys, source_needed_keys, range_crossing_keys, value_mismatch_keys = [], [], [], []
    field_values, quantity_mismatch_keys = {}, []
    for key in keys:
        entry = materials.get(key)
        if entry is None:
            missing.append(key)
            continue
        value = entry.get(policy["field"])
        field_values[key] = value
        if key in DIMENSION_KEY_EXCLUSIONS[dimension]:
            quantity_mismatch_keys.append(key)
            continue
        if value not in policy["bands"]:
            missing.append(key)
        else:
            values.add(value)
        if entry.get(policy["contested_field"], False):
            contested_keys.append(key)
        if entry.get(policy["source_class_field"]) in (None, "estimate"):
            weak_source_keys.append(key)
        if dimension == "thermal_mass":
            if entry.get("vhc_needs_source", False):
                source_needed_keys.append(key)
            scalar = entry.get("vhc_value_MJm3K")
            if isinstance(scalar, (float, int)) and not isinstance(scalar, bool) and math.isfinite(scalar):
                if _vhc_band(scalar) != value:
                    value_mismatch_keys.append(key)
            for name in ("vhc_range_MJm3K", "vhc_value_range_MJm3K"):
                interval = _numeric_range(entry.get(name))
                if interval and _vhc_band(interval[0]) != _vhc_band(interval[1]):
                    range_crossing_keys.append(key)
    consensus = bool(keys) and len(values) == 1 and not missing and not out_of_scope and not quantity_mismatch_keys
    consensus_label = next(iter(values)) if consensus else None
    enabled = mapping.get("nominal_scoring", True)
    eligible = consensus and enabled
    reasons = []
    if not keys:
        reasons.append("no_defensible_human_material_mapping")
    if missing:
        reasons.append("candidate_key_or_dimension_label_missing")
    if out_of_scope:
        reasons.append("candidate_dimension_out_of_scope")
    if quantity_mismatch_keys:
        reasons.append("candidate_value_describes_wrong_layer_or_quantity")
    if len(values) > 1:
        reasons.append("candidate_labels_disagree")
    if not enabled:
        reasons.append("mapping_requires_unadopted_product_proxy_assumption")
    strict_reasons = []
    if contested_keys:
        strict_reasons.append("catalogue_contested_candidate")
    if range_crossing_keys:
        strict_reasons.append("candidate_numeric_range_crosses_band")
    if value_mismatch_keys:
        strict_reasons.append("candidate_numeric_value_disagrees_with_nominal_band")
    if weak_source_keys:
        strict_reasons.append("estimated_or_missing_source_tier")
    if source_needed_keys:
        strict_reasons.append("catalogue_requires_source")
    if mapping.get("proxy"):
        strict_reasons.append("declared_family_proxy")
    if mapping.get("assumptions"):
        strict_reasons.append("declared_material_interpretation_assumption")
    contested = bool(contested_keys or range_crossing_keys or value_mismatch_keys)
    return {
        "label": consensus_label if eligible else None, "nominal_consensus_label": consensus_label,
        "bands": list(policy["bands"]),
        "candidate_labels": [label for label in policy["bands"] if label in values],
        "candidate_field_values": field_values, "eligible": eligible,
        "strict_eligible": eligible and not strict_reasons,
        "reasons": reasons, "strict_exclusion_reasons": strict_reasons,
        "contested": contested, "contested_keys": sorted(set(contested_keys)),
        "range_crossing_keys": sorted(set(range_crossing_keys)),
        "numeric_value_mismatch_keys": sorted(set(value_mismatch_keys)),
        "missing_keys_or_labels": sorted(set(missing)), "out_of_scope_keys": out_of_scope,
        "quantity_mismatch_keys": quantity_mismatch_keys,
        "quantity_mismatch_reasons": {key: DIMENSION_KEY_EXCLUSIONS[dimension][key]
                                      for key in quantity_mismatch_keys},
        "weak_source_keys": weak_source_keys, "source_needed_keys": source_needed_keys,
        "gt_field": policy["field"], "quantity": policy["quantity"],
        "unit": policy["unit"], "boundaries": policy["boundaries"],
    }


def build_reference(raw_material: str | None, object_name: str | None = None) -> dict:
    """Return a frozen-policy reference from the human label alone.

    Unknown/missing labels return unscored records rather than guessed labels.
    ``strict_eligible`` is a sensitivity flag, not a claim of measured truth.
    Object names never affect candidate keys, consensus or eligibility.
    """
    if raw_material is not None and not isinstance(raw_material, str):
        raise TypeError("raw_material must be the original human string or None")
    label = " ".join((raw_material or "").casefold().split())
    mapping = MATERIAL_MAPPING_POLICY.get(label, _mapping([], "Missing or unreviewed human material; no inference from object context."))
    document, digest = _catalogue()
    materials = document["materials"]
    keys = list(mapping["candidate_keys"])
    warnings = ["The named material is not a whole object, installed assembly, or connected-room property."]
    if mapping.get("assembly_warning"):
        warnings.append(mapping["assembly_warning"])
    if object_name:
        warnings.append("Object context is recorded for audit only; no hidden composition, dimensions or layers inferred.")
    return {
        "version": VERSION, "raw_human_material": raw_material, "normalized_human_material": label,
        "object_context": object_name, "candidate_keys": keys,
        "mapping_reason": mapping["reason"], "mapping_assumptions": list(mapping.get("assumptions", [])),
        "required_unadopted_assumption": mapping.get("required_assumption"),
        "mapping_is_proxy": bool(mapping.get("proxy")), "assembly_warnings": warnings,
        "candidate_entries": {key: deepcopy(materials[key]) for key in keys if key in materials},
        "source": {"path": str(config.HIERARCHY_V27), "sha256": digest,
                   "schema_version": document.get("header", {}).get("schema_version"),
                   "reference_kind": "human_material_anchored_catalogue_consensus",
                   "independently_verified_measurements": False,
                   "policy_version": VERSION},
        **{name: _dimension_reference(keys, materials, mapping, name) for name in DIMENSION_POLICY},
    }
