"""
blockmind.hierarchy — ground-truth loading with EXPLICIT field selection.

A GroundTruthSpec names one catalogue field per dimension and that is the field
that is read; there is no fallback to another field. If it is missing the value
is None and the point is excluded from that dimension, which is visible in the
reports rather than silently papered over.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

from . import config

# ── ORDINAL BAND DEFINITIONS ───────────────────────────────────────────────────
# Order matters: adjacency and quadratic-kappa distance are index differences.

BANDS_TM_3  = ["low", "medium", "high"]
BANDS_TM_4  = ["lt_0_8", "0_8_to_1_5", "1_5_to_2_5", "gt_2_5"]
BANDS_POR   = ["non-porous", "semi-porous", "porous"]
BANDS_REF   = ["matte", "semi-gloss", "gloss"]

# v2.6 bins 4 levels of volumetric heat capacity; the VLM prompt asks for 3.
# Collapsing the two dense bands is the only lossy step and it is declared here
# rather than buried in a scorer, so every consumer applies the same mapping.
VHC4_TO_TM3: Dict[str, str] = {
    "lt_0_8":     "low",       # < 0.8 MJ/(m3.K)
    "0_8_to_1_5": "medium",    # 0.8-1.5   gypsum board 0.872, pine 0.811
    "1_5_to_2_5": "high",      # 1.5-2.5   glass 2.225, aluminium 2.421
    "gt_2_5":     "high",      # > 2.5     stainless steel 3.95
}


@dataclass(frozen=True)
class DimensionSpec:
    """One scored dimension: which field holds its ground truth, and its bands."""
    name: str                       # canonical dimension name
    gt_field: str                   # hierarchy field holding the GT label
    bands: Sequence[str]            # ordinal band order
    vlm_field: str                  # field in the VLM response holding the prediction
    kind: str                       # 'retrieval' | 'perception' | 'undetermined'
    remap: Optional[Dict[str, str]] = None   # GT label -> band, when scales differ
    #: Field naming a per-material scope. v2.7 excludes materials from
    #: substrate_finish for two reasons — no meaningful specular class (carpet,
    #: water) and coating-not-substrate (the paint entries). An excluded
    #: material must return None so the pixel drops out with a counted reason,
    #: never a guessed band.
    scope_field: Optional[str] = None
    scope_scored_value: str = "scored"
    #: Field flagging entries whose own value range spans more than one band.
    contested_field: Optional[str] = None

    def gt_label(self, entry: dict) -> Optional[str]:
        """Read this dimension's GT out of a hierarchy entry. No fallbacks."""
        if self.scope_field is not None:
            if entry.get(self.scope_field) != self.scope_scored_value:
                return None
        raw = entry.get(self.gt_field)
        if raw is None:
            return None
        if self.remap is not None:
            return self.remap.get(raw)
        return raw

    def is_contested(self, entry: dict) -> bool:
        """Is this material's band decided by a judgement call rather than data?"""
        return bool(self.contested_field and entry.get(self.contested_field))


@dataclass(frozen=True)
class GroundTruthSpec:
    """A complete, named ground-truth configuration.

    Never construct one ad hoc in a script — add a preset below so that every
    run states which answer key it used and the choice is reviewable.
    """
    name: str
    hierarchy_path: Path
    dims: Dict[str, DimensionSpec]
    notes: str = ""

    def dimension(self, name: str) -> DimensionSpec:
        return self.dims[name]

    @property
    def dim_names(self) -> List[str]:
        return list(self.dims)


# ── PRESETS ────────────────────────────────────────────────────────────────────

#: v2.7 bands. vhc_class is now a THREE-band scheme carried directly in the
#: file, with edges at 0.72 and 1.90 chosen to sit in gaps in the observed value
#: distribution rather than at round numbers. That removes the 4->3 collapse we
#: were doing in code — which merged a 2.6x range into one band — and cuts
#: contested entries from 32/107 to 20/107.
BANDS_VHC_V27 = ["low", "medium", "high"]

#: Specular band of the substrate AS MANUFACTURED. Four bands, not three: mirror
#: is separated from gloss because a mirror finish is a different manufacturing
#: state, not merely a shinier one.
BANDS_SUBSTRATE_FINISH = ["matte", "semi_gloss", "gloss", "mirror"]

#: v2.7 — current. Three scoreable dimensions.
#:
#: reflectance is GONE, replaced by substrate_finish. The reason is worth
#: keeping: our ablation showed the model scored WORSE the more it knew about
#: the coating, because the key described the substrate while the prompt asked
#: about the outermost layer. the catalogue author then established that a per-finish gloss key
#: cannot be built — nine of the eleven finishes span two or three gloss bands,
#: painted alone runs <5 to >85 GU — so the dimension is redefined as a
#: substrate property instead of the routing being fixed.
SPEC_V27 = GroundTruthSpec(
    name="v2.7",
    hierarchy_path=config.HIERARCHY_V27,
    dims={
        "thermal_mass": DimensionSpec(
            name="thermal_mass", gt_field="vhc_class", bands=BANDS_VHC_V27,
            vlm_field="thermal_mass", kind="retrieval",
            contested_field="vhc_class_contested",
        ),
        "porosity": DimensionSpec(
            name="porosity", gt_field="legacy_porosity_label", bands=BANDS_POR,
            vlm_field="porosity", kind="retrieval",
        ),
        "substrate_finish": DimensionSpec(
            name="substrate_finish", gt_field="substrate_finish_class",
            bands=BANDS_SUBSTRATE_FINISH, vlm_field="substrate_finish",
            kind="retrieval", scope_field="substrate_finish_scope",
            contested_field="substrate_finish_contested",
        ),
    },
    notes=(
        "vhc_class is the 3-band v2.7 scheme read directly, no collapse. "
        "substrate_finish replaces reflectance and asks about the substrate as "
        "manufactured; 88 of 107 materials are in scope, 12 excluded as having "
        "no meaningful specular class and 7 as coatings rather than substrates. "
        "The model's outermost-layer answer is still collected but is NOT scored."
    ),
)

#: v2.6 — the catalogue version the Stage 1 photo selection read. Only vhc_class
#: differs from the earlier catalogue; porosity and reflectance labels are unchanged.
SPEC_V26 = GroundTruthSpec(
    name="v2.6",
    hierarchy_path=config.HIERARCHY_V26,
    dims={
        "thermal_mass": DimensionSpec(
            name="thermal_mass", gt_field="vhc_class", bands=BANDS_TM_3,
            vlm_field="thermal_mass", kind="retrieval", remap=VHC4_TO_TM3,
        ),
        "porosity": DimensionSpec(
            name="porosity", gt_field="legacy_porosity_label", bands=BANDS_POR,
            vlm_field="porosity", kind="undetermined",
        ),
        "reflectance": DimensionSpec(
            name="reflectance", gt_field="legacy_reflectance_label", bands=BANDS_REF,
            vlm_field="reflectance", kind="perception",
        ),
    },
    notes=(
        "Thermal mass GT CHANGED (vhc_class, 4 levels collapsed to 3 via "
        "VHC4_TO_TM3) so it is NOT comparable to the original run. Porosity and "
        "reflectance GT are unchanged from v2.5, so those two isolate the effect "
        "of the scoring change alone."
    ),
)

PRESETS: Dict[str, GroundTruthSpec] = {
    "v2.7": SPEC_V27,
    "v2.6": SPEC_V26,
}


# ── LOADING ────────────────────────────────────────────────────────────────────

def sha256_of(path: Union[str, Path]) -> str:
    with open(str(path), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_hierarchy(path: Union[str, Path]) -> Dict[str, dict]:
    """Return the `materials` sub-dict of a hierarchy file."""
    with open(str(path), "r") as f:
        return json.load(f)["materials"]


def load_hierarchy_header(path: Union[str, Path]) -> dict:
    with open(str(path), "r") as f:
        return json.load(f).get("header", {})


def load_lookup(path: Union[str, Path] = config.LOOKUP_TABLE) -> Dict[int, dict]:
    """Return {mpcat40_index: entry} keyed by int."""
    with open(str(path), "r") as f:
        data = json.load(f)
    return {int(k): v for k, v in data["lookup"].items()}


def load_unscored_classes(
    path: Union[str, Path] = config.UNSCORED_CLASSES,
) -> Dict[str, set]:
    """Map dimension name -> set of mpcat40 class names that must not be scored.

    A class whose valid set is uniform on a dimension hands out that dimension
    for free: every candidate material carries the same label, so the model
    cannot be wrong. Those classes are excluded per dimension, not per pixel.

    The file is keyed by GT field name (vhc_class, legacy_porosity_label,
    legacy_reflectance_label); this translates to dimension names.
    """
    with open(str(path), "r") as f:
        raw = json.load(f)
    field_to_dim = {
        "substrate_finish_class": "substrate_finish",
        "substrate_finish": "substrate_finish",
        "vhc_class": "thermal_mass",
        "legacy_porosity_label": "porosity",
        "legacy_reflectance_label": "reflectance",
        # tolerate the plain names too
        "thermal_mass": "thermal_mass",
        "porosity": "porosity",
        "reflectance": "reflectance",
    }
    out: Dict[str, set] = {"thermal_mass": set(), "porosity": set(),
                           "reflectance": set(), "substrate_finish": set()}
    for key, classes in raw.items():
        dim = field_to_dim.get(key)
        if dim:
            out[dim] |= set(classes)
    return out


# ── GROUND-TRUTH ACCESS ────────────────────────────────────────────────────────

def ground_truth(
    material_key: Optional[str],
    hierarchy: Dict[str, dict],
    spec: GroundTruthSpec,
) -> Dict[str, Optional[str]]:
    """Ground-truth labels for one material under one explicit spec.

    Returns {dimension_name: label_or_None}. A None means the hierarchy has no
    value for that dimension — the pixel is then excluded from that dimension's
    statistics rather than being scored against a guess.
    """
    out: Dict[str, Optional[str]] = {d: None for d in spec.dim_names}
    if not material_key or material_key not in hierarchy:
        return out
    entry = hierarchy[material_key]

    for dim_name, dim in spec.dims.items():
        out[dim_name] = dim.gt_label(entry)
    return out


def describe_spec(spec: GroundTruthSpec) -> str:
    """One-screen summary of exactly which fields a spec reads."""
    lines = [
        f"ground-truth spec : {spec.name}",
        f"hierarchy file    : {spec.hierarchy_path.name}",
    ]
    try:
        lines.append(f"sha256            : {sha256_of(spec.hierarchy_path)}")
    except OSError:
        lines.append("sha256            : <file not readable>")
    lines.append("dimensions:")
    for dim in spec.dims.values():
        remap = "  (remapped)" if dim.remap else ""
        lines.append(
            f"  {dim.name:<13} <- {dim.gt_field:<26} "
            f"[{dim.kind}] bands={list(dim.bands)}{remap}"
        )
    if spec.notes:
        lines.append(f"notes: {spec.notes}")
    return "\n".join(lines)
