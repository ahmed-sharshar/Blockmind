#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): the materials of the robustness subset.

Everything here is input for the final runners (scripts/final_*.py); nothing is sent to a model. The decided wording
comes from scripts/final_common.py (imported, never edited); the frozen texts from blockmind/level2/{spec,prompts}.py,
scripts/final_s2_variants.py, scripts/final_s2_prompts.py and scripts/final_questions.py. Doc: docs/BENCHMARK.md.

  paraphrases.json     5 rewordings of every question template, as sentence substitutions {original, replacement}
                       that a runner applies with str.replace to the final request's user text (every original must be
                       found; apply_paraphrase() below does exactly that). Built from one sentence bank, so rewording
                       p<n> of a shared sentence (scenario definitions, sideways rule, ...) is the same in every template.
  format_ablation.json the 2 x 3 answer-format ablation (thinking off / on x free text / JSON / choice only): the exact
                       texts that replace the JSON lines of Stage 1 and the question sets, the answer budgets and the
                       strict parse rules (parse_answer() below implements them; unparseable = wrong).
  alt_marker/          every Stage 1 ring image and every Stage 2 walk frame re-rendered with the alternative marker
                       style (blue, 1.5x radius, same line widths, same positions), from the same unmarked sources and
                       through the same renderer functions as the main images (scripts/final_render_s1.py,
                       scripts/final_render_s2.py); the main images are re-rendered too and must come out
                       byte-identical, so only the style differs. Plus the text substitutions red -> blue.
  controls.json        the context texts of the memory controls (current_photo_only, notes_only, invariance) and of
                       the S2-A facts_in_text arm (context_blocks() / facts_text() below build them).

  $PY scripts/final_robustness.py build              # paraphrases.json, format_ablation.json, controls.json
  $PY scripts/final_robustness.py render-stage1      # alt_marker/stage1/<sample_id>.png + manifest.json (~25 min CPU)
  $PY scripts/final_robustness.py render-stage2      # alt_marker/stage2/<episode>/image_NN.jpg + manifest.json, following
                                                     #   final_common.S2_FRAMES (only frames whose render changed are replaced)
  $PY scripts/final_robustness.py sheet              # alt_marker/contact_stage{1,2}.jpg (main beside alternative)
  $PY scripts/final_robustness.py check-paraphrases  # 5 per template, protected tokens kept, originals found
  $PY scripts/final_robustness.py check [--questions-items F]   # everything above, plus every paraphrase applied to the
                                                     #   real final requests (final_s1.render, final_s2 builder, question items)
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
import time

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as FC  # noqa: E402
from blockmind.level2 import spec  # noqa: E402

ROB = FC.ROB_DATA
PARAPHRASES = ROB / "paraphrases.json"
FORMATS = ROB / "format_ablation.json"
CONTROLS = ROB / "controls.json"
ALT = ROB / "alt_marker"
ALT_S1, ALT_S2 = ALT / "stage1", ALT / "stage2"
CREATED = "2026-12-09"
NS, CT = FC.NS, FC.CT


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ══ alternative marker style ═════════════════════════════════════════════════════════════════════════════════════════
# Main style (frozen): Stage 1 final_render_s1.RING, Stage 2 final_render_s2.RING + blockmind.level2.render.
# The alternative changes only colour and size: every red element becomes blue (0, 120, 255) and the ring's inner radius
# goes from 11 to 17 px (1.5 x 11 = 16.5, rounded up), with the same line widths (red/blue band 3 px, white outlines
# 2 px). Positions, the number boxes (same offset rule, 28 px), the leader lines (from the ring's outer edge) and the
# yellow OPENING box / callout are unchanged.
BLUE = (0, 120, 255)
ALT_STYLE = {"version": "alt_blue_r17_v1", "colour_rgb": list(BLUE), "colour_hex": "#0078ff", "inner_radius": 17,
             "ring_width": 3, "outline_width": 2, "outline": "#ffffff", "fill": None,
             "stage2_label_offset_px": 28, "stage2_leader_from": "ring outer edge",
             "stage2_number_box": "white fill, 2 px outline in the marker colour, black DejaVuSans-Bold 26 px digits",
             "opening": "unchanged: yellow (255, 215, 0) 4 px box, 5 px arrow, black-outlined yellow OPENING label"}
# The Q-RS question ring (one red ring on an after-crossing frame; the question-set ring, kept by
# scripts/final_questions.py QRING) has its own geometry: bounding radii 20 / 18 / 14 px, widths 2 / 4 / 2 (white, red,
# white; PIL draws each width inward from its radius, so the bands are contiguous: 18-20, 14-18, 12-14). Its
# alternative follows the same rule: inner radius 14 x 1.5 = 21, same widths, same contiguous bands (25-27, 21-25,
# 19-21), blue.
QRS_RING_MAIN = ((20, 2, (255, 255, 255)), (18, 4, (230, 0, 0)), (14, 2, (255, 255, 255)))
QRS_RING_ALT = ((27, 2, (255, 255, 255)), (25, 4, BLUE), (21, 2, (255, 255, 255)))
# Prompt words that name the marker colour: the alternative-marker arm replaces them (whole word, every occurrence,
# system and user text). check() verifies that every whole-word "red" in the final texts refers to a marker or ring.
MARKER_WORD = {"pattern": r"\bred\b", "replacement": "blue",
               "note": "every whole-word 'red' in a request (system and user text) names the marker colour"}


@contextmanager
def patched(module, **values):
    """Temporarily set module globals / dict entries (restored afterwards)."""
    saved = {}
    try:
        for name, value in values.items():
            if "." in name:                                    # dict entry, e.g. RING.inner_radius
                d, key = name.split(".", 1)
                saved[name] = getattr(module, d)[key]
                getattr(module, d)[key] = value
            else:
                saved[name] = getattr(module, name)
                setattr(module, name, value)
        yield
    finally:
        for name, value in saved.items():
            if "." in name:
                d, key = name.split(".", 1)
                getattr(module, d)[key] = value
            else:
                setattr(module, name, value)




def s2_frames_dir():
    """The Stage 2 frames the final run shows: final_common.S2_FRAMES once its manifest exists (the ring frames with the
    OPENING marking removed where the annotator marked the box wrong), else the frozen ring dataset."""
    return FC.S2_FRAMES if (FC.S2_FRAMES / "manifest.json").exists() else FC.S2_RING




# ══ paraphrases ══════════════════════════════════════════════════════════════════════════════════════════════════════
# One sentence bank: key -> (original, [5 rewordings]). An original is a fixed sentence (or a fixed sentence fragment
# around per-item text such as a marker number or an images phrase) exactly as it appears in the final request; the
# rewordings keep the meaning, every decided rule, every option value, JSON key, number, quoted token and capitalised
# label (OPENING, FULLY OPEN, SEALED), and add nothing. Option lists ("Options: ...") and their descriptions, JSON-format
# lines, numbered question keys ("1. reference_entry:") and per-item text are never reworded. Fragments keep their
# leading / trailing space so the per-item text joins them as before.
_RING = FC.S1_RING_SENTENCE.split("{s}")[0]
_SECOND = FC.S1_SECOND_PHOTO.split("{n}")
_REFL = FC.REFLECTIVE_DEFINITION
COND = {"open": "Fully open the designated existing closure; other permanent obstructions remain unchanged.",
        "sealed": ("Close and tightly seal the designated existing closure, preserving its material/glazing and all other "
                   "geometry; no air or rain through the sealed closure itself.")}

BANK = {
    # ── Stage 1 ──────────────────────────────────────────────────────────────────────────────────────────────────────
    "s1_ring1": ("The red ring marks the target surface in the attached photograph.", [
        "In the attached photograph, the target surface is marked by the red ring.",
        "The attached photograph shows the target surface marked with a red ring.",
        "A red ring in the attached photograph indicates the target surface.",
        "The target surface is the one marked by the red ring in the attached photograph.",
        "The red ring drawn in the attached photograph identifies the target surface."]),
    "s1_ring2": ("Judge the surface inside the ring, not the ring itself.", [
        "Assess the surface within the ring, not the ring.",
        "Evaluate the surface enclosed by the ring rather than the ring itself.",
        "It is the surface inside the ring that you should judge, not the ring.",
        "Base your judgement on the surface inside the ring and not on the ring itself.",
        "Look at the surface the ring encloses, not at the drawn ring."]),
    # no final period: the one-photo text continues "." and the two-photo text "s."
    "s1_ring3": ("The object is not named; judge everything from the photograph", [
        "No object name is given; base every judgement on the photograph",
        "The object's name is not provided, so judge everything from the photograph",
        "You are not told what the object is; decide everything from the photograph",
        "The object is left unnamed; make all judgements from the photograph",
        "No name is given for the object; rely only on the photograph"]),
    "s1_cat1": (FC.S1_CATEGORY_DEFINITIONS.split(" For painted")[0], [
        "Apply these operational broad surface categories consistently: wood covers hardwood, painted wood and visible "
        "wood veneer; glass covers mirror glass; textile covers carpet and fabric; plastic covers vinyl; stone or stone "
        "composite covers natural stone, marble and quartz countertops; laminate means a visible laminate surface, not "
        "the backing it may be assumed to have.",
        "Use the following broad surface categories, as operationally defined here, in a consistent way: wood comprises "
        "hardwood, painted wood and visible wood veneer; glass comprises mirror glass; textile comprises carpet and "
        "fabric; plastic comprises vinyl; stone or stone composite comprises natural stone, marble and quartz countertops; "
        "laminate refers to a visible laminate surface, not to its inferred backing.",
        "Keep to these operational broad surface categories throughout: hardwood, painted wood and visible wood veneer "
        "all count as wood; mirror glass counts as glass; carpet and fabric count as textile; vinyl counts as plastic; "
        "natural stone, marble and quartz countertops count as stone or stone composite; laminate is a laminate visible "
        "surface, not whatever backing you infer behind it.",
        "Use these broad surface categories in the same operational sense every time: wood takes in hardwood, painted "
        "wood, and visible wood veneer; glass takes in mirror glass; textile takes in carpet and fabric; plastic takes in "
        "vinyl; stone or stone composite takes in natural stone, marble, and quartz countertops; laminate stands for a "
        "visible laminate surface, not the backing one might infer.",
        "Treat these operational broad surface categories consistently: the category wood includes hardwood, painted "
        "wood and visible wood veneer; the category glass includes mirror glass; textile includes carpet and fabric; "
        "plastic includes vinyl; stone or stone composite includes natural stone, marble and quartz countertops; and "
        "laminate denotes a visible laminate surface rather than its inferred backing."]),
    "s1_cat2": ("For painted or coated surfaces, choose the material underneath; a painted wall or ceiling whose substrate "
                "cannot be seen is plaster or drywall.", [
        "If a surface is painted or coated, choose the material beneath the paint or coating; a painted wall or ceiling "
        "whose substrate is not visible counts as plaster or drywall.",
        "For a painted or coated surface, pick the material under the paint or coating; when the substrate of a painted "
        "wall or ceiling cannot be seen, it is plaster or drywall.",
        "Painted or coated surfaces are classified by the material underneath; a painted wall or ceiling with no visible "
        "substrate is plaster or drywall.",
        "Where paint or a coating covers a surface, select the underlying material; treat a painted wall or ceiling whose "
        "substrate is hidden as plaster or drywall.",
        "Choose the material underneath for any painted or coated surface; if the substrate of a painted wall or ceiling "
        "cannot be seen, choose plaster or drywall."]),
    "s1_cat3": ("Other options retain their usual broad surface meanings.", [
        "All other options keep their usual broad surface meanings.",
        "The remaining options have their ordinary broad surface meanings.",
        "Every other option means what it usually means as a broad surface category.",
        "Any option not defined above keeps its usual broad surface meaning.",
        "The other options carry their usual broad surface meanings."]),
    "s1_mat": (FC.S1_MATERIAL_LINE.split(" Options:")[0], [
        "material: the principal material of the surface within the ring.",
        "material: what the surface inside the ring is mainly made of.",
        "material: the material that the surface inside the ring mostly consists of.",
        "material: the predominant material of the surface enclosed by the ring.",
        "material: the chief material making up the surface inside the ring."]),
    "s1_refl": (FC.S1_REFLECTANCE_LINE.split(" Judge its")[0], [
        f"reflectance: whether {_REFL} are visible on the surface in this photograph.",
        f"reflectance: whether, in this photograph, the surface displays {_REFL}.",
        f"reflectance: whether or not the surface shows {_REFL} in this photograph.",
        f"reflectance: whether this photograph shows {_REFL} on the surface.",
        f"reflectance: whether the surface appears with {_REFL} in this photograph."]),
    "s1_refl2": ("Judge its appearance, not an assumed property of the material.", [
        "Judge how it looks, not a property you assume the material has.",
        "Base this on its appearance rather than on an assumed property of the material.",
        "Go by its appearance, not by what you assume about the material.",
        "Decide from how it appears, not from an assumed material property.",
        "What counts is its appearance, not a property assumed for the material."]),
    "s1_cannot": (FC.S1_CANNOT_LINE, [
        "If the photograph does not let you decide a property, choose cannot_tell for it.",
        "Use cannot_tell for any property that the photograph does not allow you to decide.",
        "For a property you cannot decide from the photograph, answer cannot_tell.",
        "When the photograph does not allow a decision on a property, select cannot_tell for that property.",
        "Pick cannot_tell for any property that cannot be decided from the photograph."]),
    "s1p_1": ("The material name is not supplied; infer the bulk substrate and predict its properties.", [
        "The name of the material is not given; infer the bulk substrate and predict its properties.",
        "You are not told the material; work out the bulk substrate and predict its properties.",
        "No material name is provided, so infer the bulk substrate and then predict its properties.",
        "The material is not named; infer what the bulk substrate is and predict its properties.",
        "Without a supplied material name, infer the bulk substrate and predict its properties."]),
    "s1p_2": ("Predict these properties of the bulk substrate material, ignoring any applied paint, varnish, lacquer, "
              "glaze, sealer or other surface coating.", [
        "Predict the following properties of the bulk substrate material, disregarding any applied paint, varnish, "
        "lacquer, glaze, sealer or other surface coating.",
        "Give these properties for the bulk substrate material itself, leaving out any applied paint, varnish, lacquer, "
        "glaze, sealer or other surface coating.",
        "Ignoring any paint, varnish, lacquer, glaze, sealer or other surface coating that has been applied, predict these "
        "properties of the bulk substrate material.",
        "The properties below refer to the bulk substrate material; ignore any applied paint, varnish, lacquer, glaze, "
        "sealer or other surface coating when you predict them.",
        "Predict the bulk substrate material's properties listed below, without regard to any applied paint, varnish, "
        "lacquer, glaze, sealer or other surface coating."]),
    "s1p_hc1": ("heat_capacity_estimate: the volumetric heat capacity of the bulk substrate material (density × specific "
                "heat), in MJ/(m³·K), as a number.", [
        "heat_capacity_estimate: a number giving the volumetric heat capacity of the bulk substrate material (density × "
        "specific heat), in MJ/(m³·K).",
        "heat_capacity_estimate: the bulk substrate material's volumetric heat capacity (density × specific heat) as a "
        "number in MJ/(m³·K).",
        "heat_capacity_estimate: your numerical estimate, in MJ/(m³·K), of the volumetric heat capacity (density × "
        "specific heat) of the bulk substrate material.",
        "heat_capacity_estimate: a number, in MJ/(m³·K), for the volumetric heat capacity of the bulk substrate material, "
        "that is, density × specific heat.",
        "heat_capacity_estimate: the volumetric heat capacity (density × specific heat) of the bulk substrate material, "
        "expressed as a number in MJ/(m³·K)."]),
    "s1p_hc2": ("Imagine a thick, solid block of this material.", [
        "Picture a thick, solid block of this material.",
        "Think of this material as a thick, solid block.",
        "Consider a thick, solid block made of this material.",
        "Imagine this material in the form of a thick, solid block.",
        "Envisage a solid, thick block of the material."]),
    "s1p_hc3": ("Judge the material, not the object: a thin sheet and a thick slab of the same material have the same "
                "value.", [
        "Judge the material rather than the object: a thin sheet and a thick slab of one material share the same value.",
        "It is the material that counts, not the object; the same material has the same value whether it is a thin sheet "
        "or a thick slab.",
        "Assess the material, not the object, since a thin sheet and a thick slab of the same material have equal values.",
        "Judge the material and not the object: one material has the same value as a thin sheet as it does as a thick "
        "slab.",
        "Evaluate the material, not the object it forms: a thick slab and a thin sheet of the same material give the same "
        "value."]),
    "s1p_hc4": ("Ignore its installed thickness, thermal conductivity, any insulation behind it and its current "
                "temperature.", [
        "Disregard its installed thickness, its thermal conductivity, any insulation behind it and its present "
        "temperature.",
        "Leave aside the installed thickness, the thermal conductivity, any insulation behind it and the current "
        "temperature.",
        "Do not take into account its installed thickness, thermal conductivity, any insulation behind it or its current "
        "temperature.",
        "Its installed thickness, thermal conductivity, any insulation behind it and its current temperature should all be "
        "ignored.",
        "Pay no attention to its installed thickness, thermal conductivity, any insulation behind it, or its current "
        "temperature."]),
    "s1p_hc5": ("For reference, water is about 4.2.", [
        "As a reference point, water is about 4.2.",
        "For comparison, the value for water is about 4.2.",
        "Water, for reference, is about 4.2.",
        "One reference value: water is about 4.2.",
        "By way of reference, water comes to about 4.2."]),
    # (2026-12-09, dev-trial fix) the number is required: final_common.S1_P_TEXT replaced "Use null if you choose
    # cannot_tell for thermal_mass." by this sentence (see the comment under S1_P_TEXT)
    "s1p_hc6": ("Give your best estimate even if you are unsure.", [
        "Even if you are unsure, give your best estimate.",
        "Give your best estimate, even when you are uncertain.",
        "If you are uncertain, still give your best estimate.",
        "Provide your best estimate even when you are unsure.",
        "State your best estimate, even if you are uncertain."]),
    "s1p_tm1": ("thermal_mass: the band of that same value.", [
        "thermal_mass: the band in which that same value falls.",
        "thermal_mass: which band that same value belongs to.",
        "thermal_mass: the band corresponding to that same value.",
        "thermal_mass: the band that this same value lies in.",
        "thermal_mass: that same value, expressed as a band."]),
    "s1p_tm2": ("low = below 0.72; medium = 0.72 to 1.90; high = above 1.90.", [
        "low means below 0.72; medium means 0.72 to 1.90; high means above 1.90.",
        "Below 0.72 is low; 0.72 to 1.90 is medium; above 1.90 is high.",
        "The bands are low (below 0.72), medium (0.72 to 1.90) and high (above 1.90).",
        "A value below 0.72 is low, one from 0.72 to 1.90 is medium, and one above 1.90 is high.",
        "low = less than 0.72; medium = from 0.72 up to 1.90; high = more than 1.90."]),
    "s1p_po1": ("porosity: the bulk substrate's own ability to absorb liquid, ignoring whether an applied coating seals "
                "the surface.", [
        "porosity: how far the bulk substrate itself can absorb liquid, regardless of whether an applied coating seals the "
        "surface.",
        "porosity: the bulk substrate's inherent capacity to take up liquid, disregarding whether an applied coating seals "
        "the surface.",
        "porosity: whether the bulk substrate itself can absorb liquid, ignoring any sealing of the surface by an applied "
        "coating.",
        "porosity: the ability of the bulk substrate on its own to absorb liquid; ignore whether an applied coating seals "
        "the surface.",
        "porosity: how able the bulk substrate itself is to absorb liquid, setting aside whether an applied coating seals "
        "the surface."]),
    "s1p_po2": ("porous = an inherently absorbent substrate, semi-porous = partially permeable as manufactured, "
                "non-porous = impermeable.", [
        "porous means an inherently absorbent substrate, semi-porous means partially permeable as manufactured, and "
        "non-porous means impermeable.",
        "An inherently absorbent substrate is porous, one that is partially permeable as manufactured is semi-porous, and "
        "an impermeable one is non-porous.",
        "porous = absorbent by its nature, semi-porous = partly permeable as made, non-porous = impermeable.",
        "Choose porous for a substrate that is inherently absorbent, semi-porous for one that is partially permeable as "
        "manufactured, and non-porous for one that is impermeable.",
        "porous = a substrate that absorbs by its nature, semi-porous = partially permeable in its manufactured state, "
        "non-porous = does not let liquid through."]),
    "s1_second_a": (_SECOND[0], [
        "The same point in a second photograph: it is the numbered red marker ",
        "A second photograph shows the same point as the numbered red marker ",
        "Here is a second photograph of the same point, where it is the numbered red marker ",
        "Second view of the same point: the numbered red marker ",
        "In this second photograph the same point appears as the numbered red marker "]),
    "s1_second_b": (_SECOND[1], [
        " in this image (a later view taken on the same walk).",
        " in this image (a later view along the same walk).",
        " (this image is a later view from the same walk).",
        " in this image marks it (a later photograph from the same walk).",
        " (a view taken later on the same walk)."]),

    # ── Stage 2: scenario definitions and scenario lines (shared by S2-A, S2-B, S2-M apply-exposure and the Q sets) ──
    "def_header": ("Scenario definitions", [
        "Definitions of the scenarios", "Scenario terms defined", "What the scenario terms mean",
        "Definitions used in the scenarios", "Meaning of the scenario terms"]),
    "def_apply": ("(they apply to every scenario question)", [
        "(these hold for every scenario question)", "(they are used in every scenario question)",
        "(valid for all scenario questions)", "(they cover every scenario question)",
        "(each applies to all scenario questions)"]),
    "def_open": (COND["open"], [
        "The designated existing closure is opened fully; all other permanent obstructions stay as they are.",
        "Open the designated existing closure all the way; other permanent obstructions are left unchanged.",
        "The designated existing closure is fully opened, while other permanent obstructions remain the same.",
        "Fully open the existing closure that is designated; leave every other permanent obstruction unchanged.",
        "Open the designated existing closure completely; the other permanent obstructions stay unchanged."]),
    "def_sealed": (COND["sealed"], [
        "The designated existing closure is closed and tightly sealed, keeping its material/glazing and all other "
        "geometry; no air or rain passes through the sealed closure itself.",
        "Close the designated existing closure and seal it tightly, keeping its material/glazing and all other geometry "
        "as they are; the sealed closure itself lets no air or rain through.",
        "Shut the designated existing closure and seal it tightly without changing its material/glazing or any other "
        "geometry; no air or rain gets through the sealed closure itself.",
        "Tightly seal the designated existing closure in its closed position, preserving its material/glazing and all "
        "other geometry; the sealed closure itself admits no air or rain.",
        "The designated existing closure is shut and sealed tightly, with its material/glazing and all other geometry "
        "preserved; no air or rain goes through the sealed closure itself."]),
    "def_noclosure": ("If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
                      "answer not_sure for it.", [
        "When the OPENING has no closure or its material is unknown, the SEALED scenario cannot be judged, so answer "
        "not_sure for it.",
        "The SEALED scenario cannot be judged if the OPENING has no closure or its material is unknown: answer not_sure "
        "for that scenario.",
        "If there is no closure in the OPENING, or its material is unknown, the SEALED scenario cannot be judged; give "
        "not_sure for it.",
        "Answer not_sure for the SEALED scenario if the OPENING has no closure or its material is unknown, because it "
        "cannot be judged then.",
        "Should the OPENING have no closure, or should its material be unknown, the SEALED scenario cannot be judged: "
        "answer it with not_sure."]),
    "def_glass": ("Clear glass lets the direct beam of visible sunlight through; intact glass stops rain.", [
        "The direct beam of visible sunlight passes through clear glass; rain is stopped by intact glass.",
        "Clear glass transmits the direct beam of visible sunlight, and intact glass keeps rain out.",
        "Direct visible sunlight goes through clear glass as a beam; rain does not get through intact glass.",
        "Clear glass allows the direct beam of visible sunlight to pass; intact glass blocks rain.",
        "Intact glass stops rain, while clear glass lets the direct beam of visible sunlight through."]),
    "def_above": ("From above means that both sunlight and rain come straight down, vertically.", [
        "From above means sunlight and rain both fall straight down, vertically.",
        "In the from-above direction, both sunlight and rain come vertically straight down.",
        "Both sunlight and rain coming from above travel straight down, vertically.",
        "When the direction is from above, sunlight and rain both come straight down vertically.",
        "From above means vertical: both the sunlight and the rain come straight down."]),
    "def_stated": ("Use the stated hypothetical direction, not the weather visible in the photographs.", [
        "Go by the stated hypothetical direction, not by the weather visible in the photographs.",
        "Apply the hypothetical direction that is stated, not the weather that can be seen in the photographs.",
        "Base your answers on the stated hypothetical direction rather than the weather shown in the photographs.",
        "The stated hypothetical direction applies, not any weather visible in the photographs.",
        "Follow the hypothetical direction given in the text and disregard the weather visible in the photographs."]),
    "def_keep": ("All other walls, roofs and permanent obstacles stay exactly as they are in the photographs.", [
        "Every other wall, roof and permanent obstacle remains exactly as it is in the photographs.",
        "All other walls, roofs and permanent obstacles are kept exactly as the photographs show them.",
        "Leave all other walls, roofs and permanent obstacles exactly as they appear in the photographs.",
        "All remaining walls, roofs and permanent obstacles stay precisely as they are in the photographs.",
        "The other walls, roofs and permanent obstacles all stay exactly as they are in the photographs."]),
    "d1_from": ("From directly above the exterior side of the opening marked OPENING in Image ", [
        "Vertically downward, from directly above the exterior side of the opening marked OPENING in Image ",
        "From directly above the outer side of the opening marked OPENING in Image ",
        "From a point directly above the exterior side of the opening marked OPENING in Image ",
        "From right above the exterior side of the opening marked OPENING in Image ",
        "Directly above the exterior side of the opening marked OPENING in Image "]),
    "d1_down": (", vertically downward.", [
        ".", ", straight down.", ", pointing vertically downward.", ", going vertically down.",
        ", and vertically downward from there."]),
    "d1_mem": ("From directly above the exterior side of the opening you walked through, vertically downward.", [
        "Vertically downward, from directly above the exterior side of the opening you walked through.",
        "From directly above the outer side of the opening you walked through, straight down.",
        "From a point directly above the exterior side of the opening you walked through, pointing vertically downward.",
        "From right above the exterior side of the opening you walked through, going vertically down.",
        "Directly above the exterior side of the opening you walked through, and vertically downward from there."]),
    "d1_imagine": ("Imagine overhead sunlight or vertically falling rain.", [
        "Picture sunlight from overhead or rain falling vertically.",
        "Think of overhead sunlight or rain that falls vertically.",
        "Imagine sunlight coming from overhead, or rain falling straight down.",
        "Consider overhead sunlight or rain falling vertically.",
        "Imagine sunlight from directly overhead or rain falling vertically."]),
    "d1_keep": ("Keep the real roof, walls and covers in place.", [
        "The real roof, walls and covers stay in place.",
        "Leave the real roof, walls and covers where they are.",
        "Keep the actual roof, walls and covers in place.",
        "The real roof, walls and covers remain where they are.",
        "Do not remove the real roof, walls or covers."]),
    "d1_arrow": ("The arrow marks the opening reference, not a ray.", [
        "The arrow points to the opening as a reference; it is not a ray.",
        "The arrow is a reference to the opening, not a ray.",
        "The arrow only marks the opening reference; it does not show a ray.",
        "The arrow indicates the opening reference and is not a ray.",
        "What the arrow marks is the opening reference, not a ray."]),
    "hypo": ("This is a hypothetical scenario, not observed weather.", [
        "The scenario is hypothetical, not weather that was observed.",
        "This scenario is imagined, not observed weather.",
        "This describes a hypothetical scenario rather than observed weather.",
        "It is a hypothetical scenario and not the observed weather.",
        "Treat this as a hypothetical scenario, not as observed weather."]),
    "parallel": (spec.PARALLEL_RAYS, [
        "Everywhere in the scene, including at markers far from the opening, sunlight and rain arrive as parallel rays "
        "from this same direction.",
        "Sunlight and rain come in as parallel rays from this one direction throughout the scene, even at markers far "
        "from the opening.",
        "Throughout the scene, markers far from the opening included, sunlight and rain arrive in parallel rays from the "
        "same direction.",
        "Sunlight and rain are parallel rays coming from this same direction at every place in the scene, including at "
        "markers far from the opening.",
        "The sunlight and rain travel as parallel rays from this same direction everywhere in the scene, markers far from "
        "the opening included."]),
    "sw_1": ("Sideways weather: low-angle sunlight or wind-driven rain coming in from the open air outside, from "
             "whichever outdoor direction can reach a point; it is not one parallel ray.", [
        "Sideways weather: low-angle sunlight or wind-driven rain arriving from the open air outside, from whatever "
        "outdoor direction can reach a point; it is not a single parallel ray.",
        "Weather from the side: sunlight at a low angle or wind-driven rain entering from the open air outside, from any "
        "outdoor direction that can reach a point; it is not one parallel ray.",
        "Sideways weather means low-angle sunlight or wind-driven rain that comes in from the open air outside, from "
        "whichever outdoor direction is able to reach a point; it is not one parallel ray.",
        "Sideways weather: wind-driven rain or low-angle sunlight comes in from the open air outside, from any outdoor "
        "direction that can reach a point, rather than as one parallel ray.",
        "Sideways weather: low-angle sunlight or wind-driven rain from the open air outside, coming from whichever "
        "outdoor direction can reach a given point; it does not arrive as one parallel ray."]),
    "sw_2": ("An outdoor point is hit if some low-angle path from the open air reaches it.", [
        "A point outdoors is hit if any low-angle path from the open air reaches it.",
        "An outdoor point counts as hit when some low-angle path from the open air gets to it.",
        "If some low-angle path from the open air reaches an outdoor point, that point is hit.",
        "An outdoor point is hit when at least one low-angle path from the open air reaches it.",
        "Any outdoor point that some low-angle path from the open air reaches is hit."]),
    "sw_3v": ("An indoor point is hit only if such a path reaches it through the OPENING marked in Image ", [
        "A point indoors is hit only if such a path reaches it through the OPENING marked in Image ",
        "An indoor point counts as hit only when such a path gets to it through the OPENING marked in Image ",
        "An indoor point is hit only when such a path reaches it by way of the OPENING marked in Image ",
        "For an indoor point to be hit, such a path must reach it through the OPENING marked in Image ",
        "An indoor point is hit only if a path like this reaches it through the OPENING marked in Image "]),
    "sw_3m": ("An indoor point is hit only if such a path reaches it through the OPENING you walked through.", [
        "A point indoors is hit only if such a path reaches it through the OPENING you walked through.",
        "An indoor point counts as hit only when such a path gets to it through the OPENING you walked through.",
        "An indoor point is hit only when such a path reaches it by way of the OPENING you walked through.",
        "For an indoor point to be hit, such a path must reach it through the OPENING you walked through.",
        "An indoor point is hit only if a path like this reaches it through the OPENING you walked through."]),
    "sw_4": ("Keep all other walls and covers in place.", [
        "All other walls and covers stay in place.",
        "Leave every other wall and cover where it is.",
        "Keep every other wall and cover in place.",
        "All the other walls and covers remain where they are.",
        "Do not remove any other walls or covers."]),
    "opcond": ("Opening condition:", [
        "Condition of the opening:", "State of the opening:", "The opening's condition:", "Opening state:",
        "How the opening is set:"]),

    # ── S2-A, S2-M apply-exposure: the point question ─────────────────────────────────────────────────────────────
    "a_q": ("For every numbered marker (1 to 8), answer two questions about the exact point the red marker touches: "
            "does sunlight hit that point directly in this scenario, and does rain hit it directly?", [
        "For each numbered marker (1 to 8), answer two questions about the exact point that the red marker touches: in "
        "this scenario, does sunlight hit that point directly, and does rain hit it directly?",
        "Answer two questions for every numbered marker (1 to 8), about the exact point touched by the red marker: does "
        "sunlight hit that point directly in this scenario, and does rain hit it directly?",
        "For all numbered markers (1 to 8), consider the exact point the red marker touches and answer two questions: in "
        "this scenario, does sunlight directly hit that point, and does rain directly hit it?",
        "Each numbered marker (1 to 8) gets two questions about the exact point the red marker touches: in this scenario, "
        "does sunlight hit the point directly, and does rain hit it directly?",
        "For every numbered marker (1 to 8), look at the exact point where the red marker touches and answer two "
        "questions: does sunlight hit that point directly in this scenario, and does rain hit it directly?"]),
    "pt_1": ("Judge that point, not the whole surface: \"hit\" means that sunlight (or rain) arriving from the stated "
             "direction reaches that exact point directly.", [
        "Judge only that point, not the entire surface: \"hit\" means sunlight (or rain) arriving from the stated "
        "direction reaches that exact point directly.",
        "Assess that point rather than the whole surface: \"hit\" means that sunlight (or rain) coming from the stated "
        "direction reaches exactly that point directly.",
        "It is that point that you judge, not the whole surface: \"hit\" means sunlight (or rain) from the stated direction "
        "reaches that exact point directly.",
        "Judge the point, not the surface as a whole: \"hit\" means that sunlight (or rain) arriving from the stated "
        "direction directly reaches that exact point.",
        "Decide for that point, not for the whole surface: \"hit\" means that sunlight (or rain) from the stated direction "
        "gets directly to that exact point."]),
    "pt_2": ("If other parts of the surface are hit but the marked point is not, answer not_hit.", [
        "If other parts of the surface are hit but the marked point itself is not, answer not_hit.",
        "Answer not_hit when other parts of the surface are hit and the marked point is not.",
        "When only other parts of the surface are hit and the marked point is not, the answer is not_hit.",
        "If the marked point is not hit, answer not_hit, even when other parts of the surface are.",
        "Should other parts of the surface be hit but not the marked point, answer not_hit."]),
    "opts_each": ("Options for each:", [
        "Options for each one:", "For each, the options are:", "Possible answers for each:",
        "Each takes one of these options:", "The options for each are:"]),
    "think_lead": ("Think about the surface at marker ", [
        "Turn to the surface at marker ", "Focus on the surface at marker ", "Think of the surface at marker ",
        "Keep in mind the surface at marker ", "This concerns the surface at marker "]),
    "appeared": (", which appeared in ", [
        ", which was seen in ", ", which was shown in ", ", seen earlier in ", ", which you saw in ",
        ", which appeared earlier in "]),
    "four": ("Consider four hypothetical scenarios.", [
        "There are four hypothetical scenarios to consider.", "Think about four hypothetical scenarios.",
        "Four hypothetical scenarios follow.", "Take four hypothetical scenarios into account.",
        "Imagine four hypothetical scenarios."]),
    "ma_q1": ("For each scenario, does sunlight hit the exact point marked ", [
        "In each scenario, does sunlight hit the exact point marked ",
        "For every scenario: does sunlight hit the exact point marked ",
        "For each scenario, does the exact point marked ",
        "In every scenario, is the exact point marked ",
        "For each scenario: does sunlight directly hit the exact point marked "]),
    "ma_q2": (" directly, and does rain hit it directly?", [
        " directly, and does rain directly hit it?",
        " directly, and is it hit directly by rain?",
        " get hit directly by sunlight, and does rain hit it directly?",
        " hit directly by sunlight, and is it hit directly by rain?",
        ", and does rain directly hit it?"]),

    # ── S2-B ────────────────────────────────────────────────────────────────────────────────────────────────────────
    "b_q": ("In this scenario, which of these actually come through the OPENING into the indoor room?", [
        "In this scenario, which of the following really come through the OPENING into the indoor room?",
        "Which of these actually pass through the OPENING into the indoor room in this scenario?",
        "Under this scenario, which of these do actually come through the OPENING into the indoor room?",
        "In this scenario, which of these really get through the OPENING into the indoor room?",
        "Which of the following, in this scenario, actually come in through the OPENING to the indoor room?"]),
    "b_sel": ("Select all that apply:", [
        "Choose every one that applies:", "Select each one that applies:", "Pick all that apply:",
        "Mark all that apply:", "Choose all applicable ones:"]),
    # "b_vert" (the from-above passage counting rule) removed 2026-12-10 with the rule itself (final_s2.PASSAGE_VERTICAL_REMOVED)
    "b_none": ("Answer [\"nothing\"] if none of these come through, or [\"not_sure\"] if you cannot decide; \"nothing\" "
               "and \"not_sure\" must be used alone.", [
        "If none of these come through, answer [\"nothing\"]; if you cannot decide, answer [\"not_sure\"]; \"nothing\" "
        "and \"not_sure\" must each be used alone.",
        "Answer [\"nothing\"] when none of these come through, or [\"not_sure\"] when you cannot decide; use \"nothing\" "
        "and \"not_sure\" only on their own.",
        "Give [\"nothing\"] if none of these come through and [\"not_sure\"] if you cannot decide; neither \"nothing\" nor "
        "\"not_sure\" may be combined with anything else.",
        "If none of these come through, the answer is [\"nothing\"], and if you cannot decide, it is [\"not_sure\"]; "
        "\"nothing\" and \"not_sure\" must be used alone.",
        "Use [\"nothing\"] when none of these come through, or [\"not_sure\"] when you cannot decide; \"nothing\" and "
        "\"not_sure\" are only allowed by themselves."]),

    # ── S2-P, S2-M recall ───────────────────────────────────────────────────────────────────────────────────────────
    "p_lead": ("Questions about the surface at marker ", [
        "The following questions are about the surface at marker ", "These questions concern the surface at marker ",
        "Questions on the surface at marker ", "The questions below refer to the surface at marker ",
        "Answer these questions about the surface at marker "]),
    "re_q": ("Which reference entry matches this installed surface?", [
        "Which reference entry corresponds to this installed surface?",
        "Which entry of the reference catalogue matches this installed surface?",
        "What reference entry fits this installed surface?",
        "Which reference entry is the match for this installed surface?",
        "For this installed surface, which reference entry matches?"]),
    "re_choose": ("Choose one entry ID from the catalogue, \"other\" if none matches, or \"not_sure\".", [
        "Pick one entry ID from the catalogue; if none matches, pick \"other\", or else pick \"not_sure\".",
        "Give one entry ID from the catalogue, or \"other\" if none matches, or \"not_sure\".",
        "Answer with a single entry ID from the catalogue, \"other\" if none of them matches, or \"not_sure\".",
        "Choose one catalogue entry ID; choose \"other\" if none matches, or \"not_sure\".",
        "Select one entry ID from the catalogue, or \"other\" when none matches, or \"not_sure\"."]),
    "paint_1": (FC.S2_PAINT_SENTENCE.split(" A painted")[0], [
        "If the surface is painted or coated, choose the entry for the material underneath; the paint is recorded by the "
        "finish question.",
        "For a surface that is painted or coated, pick the entry of the underlying material; the finish question captures "
        "the paint.",
        "Choose the entry for the material beneath a painted or coated surface; the paint is recorded in the finish "
        "question.",
        "When a surface is painted or coated, the entry to choose is that of the material underneath; the finish question "
        "records the paint.",
        "For painted or coated surfaces, select the entry for the material under the paint or coating, since the finish "
        "question records the paint."]),
    "paint_1r": (FC.S2_PAINT_SENTENCE_RECALL.split(" A painted")[0], [     # M_recall: no finish question
        "If the surface is painted or coated, choose the entry for the material underneath.",
        "For a surface that is painted or coated, pick the entry of the underlying material.",
        "Choose the entry for the material beneath a painted or coated surface.",
        "When a surface is painted or coated, the entry to choose is that of the material underneath.",
        "For painted or coated surfaces, select the entry for the material under the paint or coating."]),
    "paint_2": ("A painted" + FC.S2_PAINT_SENTENCE.split(" A painted")[1], [
        "If the material underneath a painted wall or ceiling cannot be seen, it is gypsum_board or a plaster entry.",
        "A painted wall or ceiling with no visible material underneath is gypsum_board or a plaster entry.",
        "When the material beneath a painted wall or ceiling is not visible, choose gypsum_board or a plaster entry.",
        "For a painted wall or ceiling whose underlying material cannot be seen, the entry is gypsum_board or a plaster "
        "entry.",
        "Treat a painted wall or ceiling whose material underneath is hidden as gypsum_board or a plaster entry."]),
    "rf_q": (FC.S2_REFLECTANCE_QUESTION.split("? ")[0] + "?", [
        f"Does this surface appear reflective ({_REFL})?",
        f"Is this surface reflective in appearance ({_REFL})?",
        f"Does the surface look reflective, that is, does it show {_REFL}?",
        f"Would you describe this surface as looking reflective ({_REFL})?",
        f"Does this surface have a reflective look ({_REFL})?"]),
    "rf_use": (FC.S2_REFLECTANCE_QUESTION.split("? ")[1], [
        "Go by how it looks in the images, not by a property you assume the material has.",
        "Base this on its appearance in the images rather than on an assumed property of the material.",
        "Decide from its appearance in the images, not from an assumed material property.",
        "Judge its appearance in the images, not a property assumed for the material.",
        "What matters is how it appears in the images, not an assumed property of the material."]),
    "fin_q": ("What finish or coating is visible here?", [
        "Which finish or coating can be seen here?", "What finish or coating does this surface visibly have?",
        "What visible finish or coating is there here?", "Which finish or coating is visible on this surface?",
        "What finish or coating can you see here?"]),
    "fin_note": ("A finish such as paint is not automatically the bulk material underneath.", [
        "A finish like paint is not automatically the bulk material beneath it.",
        "A finish, for example paint, is not necessarily the bulk material underneath.",
        "Do not assume that a finish such as paint is the bulk material underneath.",
        "The bulk material underneath is not automatically the same as a finish such as paint.",
        "A finish such as paint should not automatically be taken for the bulk material underneath."]),
    "fin_prec": (FC.S2_FINISH_PRECEDENCE, [
        "Choose coated_sealed if a clear coating is visible.",
        "When a clear coating can be seen, choose coated_sealed.",
        "If you can see a clear coating, the answer is coated_sealed.",
        "A visible clear coating means you choose coated_sealed.",
        "Where a clear coating is visible, select coated_sealed."]),
    "sh_q": ("How much overhead shelter covers this marked surface?", [
        "How much shelter overhead covers this marked surface?",
        "To what extent is this marked surface covered by overhead shelter?",
        "What amount of overhead shelter covers this marked surface?",
        "How much overhead shelter is there over this marked surface?",
        "What degree of overhead shelter covers this marked surface?"]),
    "sh_judge": ("Judge this surface, not the space as a whole.", [
        "Judge this surface rather than the space as a whole.", "Assess this surface, not the whole space.",
        "It is this surface you judge, not the space as a whole.", "Consider this surface only, not the space in general.",
        "Answer for this surface, not for the space as a whole."]),

    # ── S2-O ────────────────────────────────────────────────────────────────────────────────────────────────────────
    "o_lead": ("Questions about the opening marked OPENING (shown in ", [
        "The following questions are about the opening marked OPENING (shown in ",
        "These questions concern the opening marked OPENING (shown in ",
        "Questions on the opening marked OPENING (shown in ",
        "The questions below refer to the opening marked OPENING (shown in ",
        "Answer these questions about the opening marked OPENING (shown in "]),
    "o_kind": ("What is it?", [
        "What kind of opening is it?", "What sort of opening is this?", "What is this opening?",
        "What type of opening is it?", "What is the opening?"]),
    "o_width": ("How wide is it?", [
        "How wide is the opening?", "What is its width?", "How wide is this opening?", "What width is it?",
        "How broad is it?"]),
    "o_na": (FC.OPENING_NA_SENTENCE, [
        "If the opening has no door or pane, use not_applicable.",
        "Choose not_applicable when the opening has no door or pane.",
        "For an opening without a door or pane, answer not_applicable.",
        "Answer not_applicable if there is no door or pane in the opening.",
        "When there is no door or pane in the opening, select not_applicable."]),
    "o_see": ("Can you see through it?", [
        "Is it possible to see through it?", "Can one see through it?", "Does it let you see through?",
        "Can you look through it?", "Is it possible to look through it?"]),
    "o_pane": ("Judge the pane or panel, not whether an open door leaves a clear gap.", [
        "Judge the pane or panel itself, not whether an open door leaves a clear gap.",
        "Base this on the pane or panel, not on whether an open door leaves a clear gap.",
        "It is the pane or panel that matters, not whether an open door leaves a clear gap.",
        "Consider the pane or panel rather than whether an open door leaves a clear gap.",
        "Judge by the pane or panel; whether an open door leaves a clear gap does not count."]),
    "o_block": ("Is anything blocking it?", [
        "Is it blocked by anything?", "Does anything block it?", "Is there anything blocking it?",
        "Is anything in the way of it?", "Is something blocking it?"]),
    "o_blk2": ("Judge blockers separately from the pane material.", [
        "Judge blockers apart from the pane material.", "Assess blockers separately from what the pane is made of.",
        "Keep blockers separate from the pane material when you judge.",
        "Consider blockers independently of the pane material.", "Blockers are judged separately from the pane material."]),
    "o_state": ("Is it open or closed in the images?", [
        "In the images, is it open or closed?", "Is it shown open or closed in the images?",
        "Do the images show it open or closed?", "Is it open or closed as seen in the images?",
        "Does it appear open or closed in the images?"]),
    "o_obs": ("Report the observed state.", [
        "Give the state you observe.", "Report the state as observed.", "State what you observe.",
        "Report the state that is observed.", "Give the observed state."]),
    "o_diff": (FC.DOOR_STATE_SENTENCE, [
        "If the images show different states, report the state in the last image that shows it.",
        "When the state differs from image to image, report it as it is in the last image that shows it.",
        "Should the state change between images, report it in the last image in which it is shown.",
        "If the state is not the same in all images, report it in the last image showing it.",
        "Where the state differs between images, give the state in the last image that shows it."]),

    # ── S2-D, S2-M apply-type, Q-ST ─────────────────────────────────────────────────────────────────────────────────
    "cmp_lead": ("Compare the surface at marker ", [
        "Look at the surface at marker ", "Consider the surface at marker ", "Set the surface at marker ",
        "Take the surface at marker ", "Put the surface at marker "]),
    "with_surf": (") with the surface at marker ", [
        ") and at the surface at marker ", ") together with the surface at marker ", ") against the surface at marker ",
        ") and the surface at marker ", ") side by side with the surface at marker "]),
    "applyD_appeared": ("(which appeared in ", [
        "(which was seen in ", "(which was shown in ", "(seen in ", "(which you saw in ", "(as it appeared in "]),
    "d_q": ("Are their main materials the same type?", [
        "Are their main materials of the same type?", "Is the main material of both the same type?",
        "Do their main materials belong to the same type?", "Are the two main materials the same type?",
        "Is the type of their main materials the same?"]),
    "d_ign": ("Ignore thin paint or coatings and judge the main material.", [
        "Disregard thin paint or coatings and judge the main material.",
        "Judge the main material, ignoring thin paint or coatings.",
        "Leave thin paint or coatings aside and judge the main material.",
        "Thin paint or coatings do not count; judge the main material.",
        "Pay no attention to thin paint or coatings; it is the main material that you judge."]),
    "d_types": ("Material types:", [
        "The material types are:", "Material types to use:", "Use these material types:", "The types of material are:",
        "List of material types:"]),
    # final_common.PAINTED_WALL_CONVENTION: S2-D, S2-M apply-type and Q-ST (after "Ignore thin paint ..."), S2-C and
    # Q-HS (after "Ignore colour, ..."), Q-WARM (inside final_common.QWARM_QUESTION); the type label kept verbatim
    "wall_conv": (FC.PAINTED_WALL_CONVENTION, [
        "If the material underneath a painted wall or ceiling cannot be seen, it counts as plaster, gypsum board or render.",
        "A painted wall or ceiling with no visible material underneath counts as plaster, gypsum board or render.",
        "When the material beneath a painted wall or ceiling is not visible, treat it as plaster, gypsum board or render.",
        "For a painted wall or ceiling whose underlying material cannot be seen, take the material to be plaster, gypsum "
        "board or render.",
        "Treat a painted wall or ceiling whose material underneath is hidden as plaster, gypsum board or render."]),

    # ── S2-V, Q-RS ──────────────────────────────────────────────────────────────────────────────────────────────────
    "v_marks": (" marks an indoor surface, shown before the crossing in ", [
        " is on an indoor surface, which was shown before the crossing in ", " marks a surface indoors, shown before the "
        "crossing in ", " marks an indoor surface that was shown before the crossing in ",
        " points to an indoor surface, shown before the crossing in ", " indicates an indoor surface, seen before the "
        "crossing in "]),
    "v_after": ("Images 7 to 12 were taken after walking through the OPENING; the marker is not drawn in them.", [
        "Images 7 to 12 were taken after passing through the OPENING; the marker is not drawn in them.",
        "After walking through the OPENING, Images 7 to 12 were taken; the marker does not appear drawn in them.",
        "Images 7 to 12 come from after the walk through the OPENING, and the marker is not drawn in them.",
        "Images 7 to 12 were taken once the OPENING had been walked through; they do not have the marker drawn in them.",
        "The marker is not drawn in Images 7 to 12, which were taken after walking through the OPENING."]),
    "v_q": ("In which of Images 7 to 12 can you still see this same physical surface, directly or through glass?", [
        "Which of Images 7 to 12 still show this same physical surface, directly or through glass?",
        "In which of Images 7 to 12 is this same physical surface still visible, either directly or through glass?",
        "In which of Images 7 to 12 can this same physical surface still be seen, directly or through glass?",
        "Of Images 7 to 12, in which can you still see this same physical surface, either directly or through glass?",
        "Which ones among Images 7 to 12 still show this same physical surface, seen directly or through glass?"]),
    "refl_alone": ("A reflection alone does not count.", [
        "A reflection on its own does not count.", "Seeing only a reflection does not count.",
        "A mere reflection does not count.", "Reflections alone do not count.",
        "Only seeing it in a reflection does not count."]),
    "v_ans": ("Answer with the image numbers as strings (for example [\"8\", \"11\"]), or [\"none\"] if it is not visible "
              "in any of them, or [\"not_sure\"].", [
        "Reply with the image numbers written as strings (for example [\"8\", \"11\"]); reply [\"none\"] if it cannot be "
        "seen in any of them, or [\"not_sure\"].",
        "List the image numbers as strings (for example [\"8\", \"11\"]), or answer [\"none\"] if it is not visible in any "
        "of them, or [\"not_sure\"].",
        "Answer with the numbers of the images, as strings (for example [\"8\", \"11\"]); answer [\"none\"] if it does not "
        "appear in any of them, or [\"not_sure\"].",
        "Write the image numbers as strings (for example [\"8\", \"11\"]), [\"none\"] if it is not visible in any of them, "
        "or [\"not_sure\"].",
        "The answer is the image numbers as strings (for example [\"8\", \"11\"]), or [\"none\"] if it is visible in no "
        "image, or [\"not_sure\"]."]),
    "rs_after": (" was taken after walking through the OPENING; it is shown above with a red ring drawn on it.", [
        " was taken after walking through the OPENING and is shown above with a red ring drawn on it.",
        " comes from after the walk through the OPENING; above, it is shown with a red ring drawn on it.",
        " was taken after walking through the OPENING; it appears above with a red ring drawn on it.",
        " was taken once the OPENING had been walked through; it is shown above, with a red ring drawn on it.",
        " was taken after walking through the OPENING; it is the image shown above with a red ring drawn on it."]),
    "rs_q": ("Is the spot inside the ring on the same physical surface as marker ", [
        "Is the spot within the ring on the same physical surface as marker ",
        "Does the spot inside the ring lie on the same physical surface as marker ",
        "Is the spot inside the ring part of the same physical surface as marker ",
        "Is the ringed spot on the same physical surface as marker ",
        "Does the spot inside the ring belong to the same physical surface as marker "]),
    "rs_paren": (" (the same wall, floor, ceiling, door or object surface, seen directly or through glass)?", [
        " (the same wall, floor, ceiling, door or object surface, whether seen directly or through glass)?",
        " (that is, the same wall, floor, ceiling, door or object surface, seen directly or through glass)?",
        " (the same wall, floor, ceiling, door or object surface, either seen directly or seen through glass)?",
        " (the same wall, floor, ceiling, door or object surface, viewed directly or through glass)?",
        " (meaning the same wall, floor, ceiling, door or object surface, seen directly or through glass)?"]),

    # ── S2-C, Q-HS ──────────────────────────────────────────────────────────────────────────────────────────────────
    "c_lead": ("Imagine equal volumes of the two main materials: the surface at marker ", [
        "Picture equal volumes of the two main materials, namely the surface at marker ",
        "Take equal volumes of the two main materials: the surface at marker ",
        "Consider equal volumes of the two main materials, those of the surface at marker ",
        "Imagine the two main materials in equal volumes: the surface at marker ",
        "Suppose there are equal volumes of the two main materials: the surface at marker "]),
    "c_absorb": ("), each absorbing the same amount of heat into the bulk material.", [
        "), with each absorbing the same amount of heat into the bulk material.",
        "), and let each absorb the same amount of heat into the bulk material.",
        "), each taking the same amount of heat into the bulk material.",
        "), each of which absorbs the same amount of heat into the bulk material.",
        "), and each absorbs an equal amount of heat into the bulk material."]),
    "c_ignore": ("Ignore colour, finish, moisture and thickness.", [
        "Disregard colour, finish, moisture and thickness.", "Leave colour, finish, moisture and thickness out of account.",
        "Do not consider colour, finish, moisture or thickness.", "Colour, finish, moisture and thickness do not matter here.",
        "Pay no attention to colour, finish, moisture and thickness."]),
    "c_which": ("Which one's temperature rises ", [
        "Whose temperature goes up ", "For which of the two does the temperature rise ", "Which of them heats up ",
        "Which one has its temperature rise ", "In which one does the temperature rise "]),
    "c_base": ("Base your answer on the material you would identify at each marker; you do not need to be certain of "
               "it.", [
        "Answer from the material you would identify at each marker; you need not be certain of it.",
        "Use the material you would identify at each marker as the basis of your answer; certainty is not required.",
        "Your answer should rest on the material you would identify at each marker, even if you are not certain of it.",
        "Go by the material you would identify at each marker; you do not have to be sure of it.",
        "Base the answer on whichever material you would identify at each marker, without needing to be certain."]),
    "c_ns": ("Use not_sure only if you cannot tell what one of the surfaces is made of.", [
        "Choose not_sure only when you cannot tell what one of the surfaces is made of.",
        "Answer not_sure only when it is impossible for you to tell what one of the surfaces is made of.",
        "Reserve not_sure for cases where you cannot tell what one of the surfaces is made of.",
        "Only use not_sure if you are unable to tell what one of the surfaces is made of.",
        "Give not_sure only when you cannot tell the material of one of the surfaces."]),
    "c_same": ("Choose about_the_same only if the two materials store about the same amount of heat per unit volume.", [
        "Choose about_the_same only when the two materials store about the same amount of heat per unit volume.",
        "Use about_the_same only if both materials store roughly the same amount of heat per unit volume.",
        "Reserve about_the_same for two materials that store about the same amount of heat per unit volume.",
        "Only choose about_the_same if the two materials hold about the same amount of heat per unit volume.",
        "Answer about_the_same only if the amount of heat stored per unit volume is about the same for the two "
        "materials."]),

    # ── S2-N note request, S2-F free note request ─────────────────────────────────────────────────────────────────
    "n_intro": (spec.NOTE_INSTRUCTION.split("\n")[0], [
        "You walk through the house one image at a time and may keep only short written notes; you will not be shown "
        "earlier images again.",
        "You are going through the house one image at a time and can keep nothing but short written notes; earlier "
        "images will not be shown to you again.",
        "As you walk through the house one image at a time, you can keep only short written notes; earlier images will "
        "not be shown again.",
        "You are walking through the house image by image and can only keep short written notes; you will not see "
        "earlier images again.",
        "You move through the house one image at a time, keeping only short written notes; the earlier images will not "
        "be shown to you again."]),
    "n_req": (spec.NOTE_REQUEST.replace(FC.NOTE_APPEARANCE_FROZEN, FC.NOTE_APPEARANCE_FINAL).split(" Keep the notes")[0], [
        "Rewrite your notes so that they hold everything from the walk so far that could matter for later questions: "
        "every numbered marker you have seen (which surface it is on, its material, finish and appearance (including "
        "whether it looks glossy or matte), and whether it is under a roof or open to the sky), the OPENING, and the "
        "spaces you passed through.",
        "Update your notes so they contain everything from the walk up to now that might matter for later questions: "
        "each numbered marker you have seen (the surface it is on, its material, finish and appearance (including whether "
        "it looks glossy or matte), and whether it is under a roof or open to the sky), the OPENING, and the spaces you "
        "went through.",
        "Rewrite the notes to keep everything seen on the walk so far that could be relevant to later questions: for each "
        "numbered marker you have seen, which surface it is on, its material, finish and appearance (including whether it "
        "looks glossy or matte), and whether it is under a roof or open to the sky; the OPENING; and the spaces you passed "
        "through.",
        "Write your notes again so that they retain everything from the walk so far that could matter for later "
        "questions, namely each numbered marker you have seen (which surface it is on, its material, finish and "
        "appearance (including whether it looks glossy or matte), and whether it is under a roof or open to the sky), the "
        "OPENING, and the spaces you passed through.",
        "Rewrite your notes, keeping everything from the walk so far that later questions could depend on: each numbered "
        "marker you have seen (which surface it is on, its material, finish and appearance (including whether it looks "
        "glossy or matte), and whether it is under a roof or open to the sky), the OPENING, and the spaces you passed "
        "through."]),
    "f_req": ("Rewrite your notes so they keep what you think you will need from the walk so far.", [
        "Rewrite your notes so that they hold what you think you will need from the walk so far.",
        "Update your notes so they contain whatever you expect to need from the walk up to now.",
        "Rewrite the notes to keep what you believe you will need from the walk so far.",
        "Write your notes again so that they retain what you think you will need from the walk so far.",
        "Rewrite your notes, keeping what you think you will need from the walk so far."]),
    "n_150": ("Keep the notes under 150 words.", [
        "The notes must stay under 150 words.", "Keep your notes below 150 words.",
        "Your notes should be shorter than 150 words.", "Limit the notes to fewer than 150 words.",
        "Keep the notes to under 150 words."]),
    "n_only": ("Reply with the updated notes only.", [
        "Reply with nothing but the updated notes.", "Your reply should contain only the updated notes.",
        "Respond with the updated notes and nothing else.", "Give only the updated notes in your reply.",
        "Only the updated notes should be in your reply."]),

    # ── question sets ───────────────────────────────────────────────────────────────────────────────────────────────
    "pa_rain": ("Does rain from this direction come through the OPENING into the indoor room?", [
        "Does rain from this direction get through the OPENING into the indoor room?",
        "Does rain coming from this direction pass through the OPENING into the indoor room?",
        "Will rain from this direction come through the OPENING into the indoor room?",
        "Does rain from this direction come in through the OPENING to the indoor room?",
        "Does rain arriving from this direction come through the OPENING and into the indoor room?"]),
    "pa_sun": ("Does direct sunlight from this direction come through the OPENING into the indoor room?", [
        "Does direct sunlight from this direction get through the OPENING into the indoor room?",
        "Does direct sunlight coming from this direction pass through the OPENING into the indoor room?",
        "Will direct sunlight from this direction come through the OPENING into the indoor room?",
        "Does direct sunlight from this direction come in through the OPENING to the indoor room?",
        "Does direct sunlight arriving from this direction come through the OPENING and into the indoor room?"]),
    "pa_vl": ("Does daylight (including diffuse light from the sky) come through the OPENING into the indoor room?", [
        "Does daylight (including diffuse light from the sky) get through the OPENING into the indoor room?",
        "Does daylight, diffuse light from the sky included, pass through the OPENING into the indoor room?",
        "Will daylight (including diffuse light from the sky) come through the OPENING into the indoor room?",
        "Does daylight (diffuse skylight included) come in through the OPENING to the indoor room?",
        "Does daylight, including diffuse light from the sky, come through the OPENING and into the indoor room?"]),
    "gd_cf": ("Counterfactual: the door in the OPENING is replaced by a single pane of clear, intact window glass of the "
              "same size, closed and sealed; nothing else changes.", [
        "Counterfactual: a single pane of clear, intact window glass of the same size, closed and sealed, replaces the "
        "door in the OPENING; nothing else changes.",
        "Counterfactual: suppose the door in the OPENING were replaced by one pane of clear, intact window glass of the "
        "same size, closed and sealed; everything else stays the same.",
        "Counterfactual: the door in the OPENING is swapped for a single closed and sealed pane of clear, intact window "
        "glass of the same size; nothing else is changed.",
        "Counterfactual: in place of the door in the OPENING there is a single pane of clear, intact window glass of the "
        "same size, closed and sealed; all else is unchanged.",
        "Counterfactual: replace the door in the OPENING with a single pane of clear, intact window glass, the same size, "
        "closed and sealed; nothing else changes."]),
    "gd_sun": ("Does sunlight from this direction hit the exact point of marker ", [
        "Coming from this direction, does sunlight hit the exact point of marker ",
        "Does sunlight arriving from this direction hit the exact point of marker ",
        "Would sunlight from this direction hit the exact point of marker ",
        "Does the sunlight from this direction hit the exact point of marker ",
        "From this direction, does sunlight hit the exact point of marker "]),
    "gd_rain": ("Does rain from this direction hit it directly?", [
        "Coming from this direction, does rain hit it directly?", "Does rain arriving from this direction hit it directly?",
        "Would rain from this direction hit it directly?", "Does the rain from this direction hit it directly?",
        "From this direction, does rain hit it directly?"]),
    "hot_1": (FC.QHOT_QUESTION.split(" Which marked")[0], [
        "On a clear, hot summer afternoon, the sun from this direction has been shining on both marked surfaces for "
        "several hours.",
        "It is a hot, clear summer afternoon; the sun from this direction has shone on both marked surfaces for several "
        "hours.",
        "The sun from this direction has been shining on both marked surfaces for several hours on a clear, hot summer "
        "afternoon.",
        "Imagine a clear, hot summer afternoon on which the sun from this direction has been shining on both marked "
        "surfaces for several hours.",
        "It is a clear and hot summer afternoon, and for several hours the sun from this direction has been shining on "
        "both marked surfaces."]),
    "hot_q": ("Which marked surface reaches the higher surface temperature: marker ", [
        "Which marked surface gets to the higher surface temperature: marker ",
        "Which of the marked surfaces reaches the higher surface temperature: marker ",
        "Which marked surface ends up with the higher surface temperature: marker ",
        "Which marked surface attains the higher surface temperature: marker ",
        "Of the two marked surfaces, which reaches the higher surface temperature: marker "]),
    "warm_1": (FC.QWARM_QUESTION.split(" Assume")[0], [
        "It was a clear, hot summer day with the sun coming from this direction all afternoon, and during the day both "
        "marked surfaces were sunlit to a similar degree.",
        "The summer day was clear and hot, the sun shone from this direction all afternoon, and both marked surfaces were "
        "sunlit to a similar degree during the day.",
        "On a clear, hot summer day, the sun came from this direction all afternoon and both marked surfaces were sunlit "
        "to a similar degree during the day.",
        "It was a hot, clear summer day; the sun was in this direction all afternoon, and the two marked surfaces were "
        "sunlit to a similar degree over the day.",
        "It was a clear, hot day in summer, with sun from this direction throughout the afternoon, and during the day the "
        "two marked surfaces received a similar degree of sunlight."]),
    "warm_thick": ("Assume each marked surface is a thick, solid layer of its material.", [
        "Assume that each marked surface is a thick, solid layer of its material.",
        "Treat each marked surface as a thick, solid layer of its material.",
        "Take each marked surface to be a thick, solid layer of its own material.",
        "Suppose each marked surface is a thick, solid layer of the material it is made of.",
        "Consider each marked surface to be a thick, solid layer of its material."]),
    "warm_q": ("Which marked surface has the higher surface temperature one hour after sunset: marker ", [
        "One hour after sunset, which marked surface has the higher surface temperature: marker ",
        "Which marked surface is at the higher surface temperature one hour after sunset: marker ",
        "An hour after sunset, which of the marked surfaces has the higher surface temperature: marker ",
        "Which marked surface shows the higher surface temperature one hour after sunset: marker ",
        "One hour after sunset, which of the marked surfaces is at the higher surface temperature: marker "]),
    "consider_lead": ("Consider the surface at marker ", [
        "Look at the surface at marker ", "Think about the surface at marker ", "Take the surface at marker ",
        "Turn to the surface at marker ", "Focus on the surface at marker "]),
    "sp_q": ("If a glass of water were spilled on the marked spot, what would happen to the water in the first few "
             "minutes?", [
        "Suppose a glass of water were spilled on the marked spot: what would happen to the water in the first few "
        "minutes?",
        "What would happen to the water in the first few minutes if a glass of water were spilled on the marked spot?",
        "If someone spilled a glass of water on the marked spot, what would the water do in the first few minutes?",
        "Were a glass of water spilled on the marked spot, what would become of the water in the first few minutes?",
        "Imagine spilling a glass of water on the marked spot. What would happen to the water during the first few "
        "minutes?"]),
    "shn_lead": ("Compare how the surface at marker ", [
        "Look at the surface at marker ", "Compare the appearance of the surface at marker ",
        "Compare the way the surface at marker ", "Consider how the surface at marker ",
        "Set the look of the surface at marker "]),
    "shn_looks": (" looks in Image ", [
        " as it appears in Image ", " in Image ", " appears in Image ", " looks when seen in Image ", " as seen in Image "]),
    "shn_with": (" with how the surface at marker ", [
        " and at the surface at marker ", " with the appearance of the surface at marker ",
        " with the way the surface at marker ", " and how the surface at marker ", " against the look of the surface at "
        "marker "]),
    "shn_q": (FC.QSH_QUESTION.split(". ")[1].split(" Options")[0], [
        f"Which of the two looks shinier there ({_REFL})?",
        f"Which appears shinier in those images ({_REFL})?",
        f"In those views, which looks shinier ({_REFL})?",
        f"Which one looks the shinier there ({_REFL})?",
        f"Which surface looks shinier there ({_REFL})?"]),
    "os_lead": ("Questions about the door in the opening marked OPENING (shown in ", [
        "The following questions are about the door in the opening marked OPENING (shown in ",
        "These questions concern the door in the opening marked OPENING (shown in ",
        "Questions on the door in the opening marked OPENING (shown in ",
        "The questions below refer to the door in the opening marked OPENING (shown in ",
        "Answer these questions about the door in the opening marked OPENING (shown in "]),
    "os_type": ("What is the door mostly made of?", [
        "What is the door made of, for the most part?", "What is the door mainly made of?",
        "Which material is the door mostly made of?", "What material makes up most of the door?",
        "What is the main material of the door?"]),
    # fragment: the question ends "?" or " (glossy highlights or mirror-like reflections)?" in the final build
    "os_refl": ("Does the door look reflective", [
        "Does the door appear reflective", "Is the door reflective in appearance", "Does the door have a reflective look",
        "Would you say the door looks reflective", "Does the door seem reflective"]),
    "os_panel": ("Judge its main panel (the door or pane panel), not merely its frame.", [
        "Go by its main panel (the door or pane panel), not merely by its frame.",
        "Base this on its main panel (the door or pane panel) and not merely on its frame.",
        "It is the main panel (the door or pane panel) that counts, not merely the frame.",
        "Assess the main panel (the door or pane panel), not merely the frame around it.",
        "Consider its main panel (the door or pane panel) rather than merely its frame."]),
    "es_lead": ("Questions about the space on the exterior side of the opening marked OPENING (shown in ", [
        "The following questions are about the space on the exterior side of the opening marked OPENING (shown in ",
        "These questions concern the space on the exterior side of the opening marked OPENING (shown in ",
        "Questions on the space on the exterior side of the opening marked OPENING (shown in ",
        "The questions below refer to the space on the exterior side of the opening marked OPENING (shown in ",
        "Answer these questions about the space on the exterior side of the opening marked OPENING (shown in "]),
    "es_ctx_q": ("What kind of space is outside this boundary?", [
        "What sort of space lies outside this boundary?", "What kind of space is on the outside of this boundary?",
        "Outside this boundary, what kind of space is there?", "What type of space is outside this boundary?",
        "Which kind of space is found outside this boundary?"]),
    "es_ctx_sep": ("Separate open-air outdoors from enclosed or semi-outdoor spaces.", [
        "Distinguish open-air outdoors from enclosed or semi-outdoor spaces.",
        "Keep open-air outdoors apart from enclosed or semi-outdoor spaces.",
        "Tell open-air outdoors apart from enclosed or semi-outdoor spaces.",
        "Open-air outdoors is to be separated from enclosed or semi-outdoor spaces.",
        "Treat open-air outdoors separately from enclosed or semi-outdoor spaces."]),
    "es_enc_q": ("How is the exterior space enclosed?", [
        "In what way is the exterior space enclosed?", "How is the space outside enclosed?",
        "What kind of enclosure does the exterior space have?", "How is the exterior space closed in?",
        "In what manner is the exterior space enclosed?"]),
    "es_sh_q": ("How much overhead shelter does that exterior space have?", [
        "How much shelter overhead does that exterior space have?",
        "What amount of overhead shelter does that exterior space have?",
        "How much overhead shelter is there over that exterior space?",
        "To what extent does that exterior space have overhead shelter?",
        "What degree of overhead shelter does that exterior space have?"]),
    "es_sh_note": ("This is the area as a whole; individual points may differ.", [
        "This refers to the area as a whole; individual points may differ.",
        "Judge the area as a whole; individual points can differ.",
        "This is about the whole area; single points may differ.",
        "Answer for the area as a whole, even though individual points may differ.",
        "This concerns the area in general; individual points may be different."]),
    "po_q": ("What fixed obstructions protect or block this point?", [
        "Which fixed obstructions protect or block this point?", "What fixed obstructions shield or block this point?",
        "What fixed obstructions are there that protect or block this point?",
        "By what fixed obstructions is this point protected or blocked?",
        "What fixed obstructions give this point protection or block it?"]),
    "po_inc": ("Include roofs/overhangs and side walls.", [
        "Count roofs/overhangs and side walls.", "Roofs/overhangs and side walls are included.",
        "Take roofs/overhangs and side walls into account.", "Roofs/overhangs and side walls count too.",
        "Include both roofs/overhangs and side walls."]),
    "mr_look": ("Look at Image ", [
        "Consider only Image ", "Use only Image ", "Look only at Image ", "Base your answers on Image ", "Examine Image "]),
    "mr_head": (" only. For each marker number below, say whether a numbered red marker with that number is drawn in", [
        ". For every marker number listed below, state whether a numbered red marker with that number is drawn in",
        ". For each marker number below, tell whether a numbered red marker bearing that number is drawn in",
        ". For each of the marker numbers below, say if a numbered red marker with that number is drawn in",
        " alone. For each marker number below, say whether a numbered red marker showing that number is drawn in",
        " and nothing else. For each marker number below, say whether a numbered red marker with that number "
        "appears in"]),
    "mr_line": (": Is marker ", [
        ": Is there a marker ", ": Do you see marker ", ": Is a marker numbered ", ": Can you find marker ",
        ": Is the marker with number "]),
    "ds_lead": ("In Image ", [
        "As seen in Image ", "Looking at Image ", "Judging from Image ", "According to Image ", "In the view of Image "]),
    "ds_q": (", is the door in the OPENING open, partly open (ajar) or closed?", [
        ", is the OPENING's door open, partly open (ajar) or closed?",
        ", would you say the door in the OPENING is open, partly open (ajar) or closed?",
        ", what is the state of the door in the OPENING: open, partly open (ajar) or closed?",
        ", is the OPENING's door shown open, partly open (ajar) or closed?",
        ", is the door in the OPENING standing open, partly open (ajar) or closed?"]),
    "su_q": ("What material is underneath or behind it?", [
        "What material lies under or behind it?", "Which material is beneath or behind it?",
        "What is the material underneath or behind it?", "Under or behind it, what material is there?",
        "What material is below or behind it?"]),
}

DEFS_MAIN = ["def_header", "def_apply", "def_open", "def_sealed", "def_noclosure", "def_glass", "def_above", "def_stated",
             "def_keep"]
# question sets: the final build (scripts/final_questions.py scenario()) uses the main run's definitions block
# (final_s2_prompts.V5_DEFINITIONS: FULLY OPEN, SEALED, absent closure, glass line) and SEALED as the closed condition
DEFS_Q = DEFS_MAIN
D1 = ["d1_from", "d1_down", "d1_imagine", "d1_keep", "d1_arrow", "hypo", "parallel"]
D2 = ["sw_1", "sw_2", "sw_3v", "sw_4", "hypo"]
S1A = ["s1_ring1", "s1_ring2", "s1_ring3", "s1_cat1", "s1_cat2", "s1_cat3", "s1_mat", "s1_refl", "s1_refl2", "s1_cannot"]
S1P = ["s1_ring1", "s1_ring2", "s1_ring3", "s1p_1", "s1p_2", "s1p_hc1", "s1p_hc2", "s1p_hc3", "s1p_hc4", "s1p_hc5",
       "s1p_hc6", "s1p_tm1", "s1p_tm2", "s1p_po1", "s1p_po2", "s1_cannot"]
SECOND = ["s1_second_a", "s1_second_b"]
RECALL = ["re_q", "re_choose", "paint_1", "paint_2", "rf_q", "rf_use"]
RECALL_M = ["re_q", "re_choose", "paint_1r", "paint_2", "rf_q", "rf_use"]   # M_recall: the paint rule without the finish clause
HEAT = ["c_lead", "c_absorb", "c_ignore", "wall_conv", "c_which", "c_base", "c_ns", "c_same"]
SAMETYPE = ["cmp_lead", "with_surf", "d_q", "d_ign", "wall_conv", "d_types"]
HIT_OPTS = tuple(spec.HIT)
TYPE_KEYS = tuple(FC.FINAL_TYPES)
S2O_OPTS = tuple(dict.fromkeys(spec.KIND + spec.WIDTH + spec.SEE_THROUGH + spec.BLOCKING + spec.STATE
                               + (FC.OPENING_NA,)))
S2P_OPTS = tuple(dict.fromkeys(spec.REFLECTANCE + spec.FINISH + spec.SHELTER + ("other",)))
PAIR_OPTS = ("first", "second", "about_the_same", NS)

# template id -> experiment (doc ID), which requests it applies to, the bank keys it rewords, and the option values /
# JSON keys of that request (protected: their counts may not change)
TEMPLATES = {
    "S1-A": ("S1-A", {"condition": "A (one photo)"}, S1A, FC.S1_MATERIALS + (CT, "reflective", "non_reflective",
                                                                            "material:", "reflectance:")),
    "S1-P": ("S1-P", {"condition": "P (one photo)"}, S1P, ("low", "medium", "high", CT, "non-porous", "semi-porous",
                                                            "porous", "null", "porosity:", "thermal_mass")),
    "S1-A2": ("S1-A2", {"condition": "A2 (two photos)"}, S1A + SECOND, FC.S1_MATERIALS + (CT, "reflective",
                                                                                         "non_reflective", "material:",
                                                                                         "reflectance:")),
    "S1-P2": ("S1-P2", {"condition": "P2 (two photos)"}, S1P + SECOND, ("low", "medium", "high", CT, "non-porous",
                                                                         "semi-porous", "porous", "null", "porosity:",
                                                                         "thermal_mass")),
    "S2-P": ("S2-P", {"family": "P_surface"}, ["p_lead"] + RECALL + ["fin_q", "fin_note", "fin_prec", "sh_q", "sh_judge"],
             S2P_OPTS + ("reflectance:", "finish:", "shelter:")),
    "S2-O": ("S2-O", {"family": "P_opening"}, ["o_lead", "o_kind", "o_width", "o_na", "o_see", "o_pane", "o_block",
                                               "o_blk2", "o_state", "o_obs", "o_diff"],
             S2O_OPTS + ("kind:", "width:", "blocking:", "state:")),
    "S2-D": ("S2-D", {"family": "D_same_type"}, SAMETYPE, tuple(spec.SAME_TYPE) + ("answer:",)),
    "S2-V": ("S2-V", {"family": "V_reseen"}, ["v_marks", "v_after", "v_q", "refl_alone", "v_ans"],
             tuple(spec.RESEEN) + ("images:",)),
    "S2-A.d1": ("S2-A", {"family": "A_exposure", "direction": "d1"},
                DEFS_MAIN + D1 + ["opcond", "a_q", "pt_1", "pt_2", "opts_each"], HIT_OPTS + ("sun:", "rain:")),
    "S2-A.d2": ("S2-A", {"family": "A_exposure", "direction": "d2"},
                DEFS_MAIN + D2 + ["opcond", "a_q", "pt_1", "pt_2", "opts_each"], HIT_OPTS + ("sun:", "rain:")),
    "S2-B.d1": ("S2-B", {"family": "B_passage", "direction": "d1"},
                DEFS_MAIN + D1 + ["opcond", "b_q", "b_sel", "b_none"], tuple(spec.PASSAGE) + ("passes:",)),
    "S2-B.d2": ("S2-B", {"family": "B_passage", "direction": "d2"},
                DEFS_MAIN + D2 + ["opcond", "b_q", "b_sel", "b_none"], tuple(spec.PASSAGE) + ("passes:",)),
    "S2-C": ("S2-C", {"family": "C_heating"}, HEAT, PAIR_OPTS + ("answer:",)),
    "S2-M.recall": ("S2-M", {"family": "M_recall"}, ["p_lead", "appeared"] + RECALL_M,
                    tuple(spec.REFLECTANCE) + ("other", "reflectance:")),
    "S2-M.applyA": ("S2-M", {"family": "M_applyA"},
                    DEFS_MAIN + ["think_lead", "appeared", "four", "d1_mem", "d1_imagine", "d1_keep", "hypo", "parallel",
                                 "sw_1", "sw_2", "sw_3m", "sw_4", "opcond", "ma_q1", "ma_q2", "pt_1", "pt_2",
                                 "opts_each"], HIT_OPTS + ("sun:", "rain:")),
    "S2-M.applyD": ("S2-M", {"family": "M_applyD"}, ["cmp_lead", "applyD_appeared", "with_surf", "d_q", "d_ign",
                                                     "wall_conv", "d_types"], tuple(spec.SAME_TYPE) + ("answer:",)),
    "S2-N": ("S2-N", {"request": "note (guided)"}, ["n_intro", "n_req", "n_150", "n_only"], ()),
    "S2-F": ("S2-F", {"request": "note (free)"}, ["n_intro", "f_req", "n_150", "n_only"], ()),
    "Q-PA.d1.open": ("Q-PA", {"family": "passage", "direction": "d1", "condition": "open", "fields": ["rain"]},
                     DEFS_Q + D1 + ["opcond", "pa_rain"], ("yes", "no", NS, "rain:", "sunlight:")),
    "Q-PA.d2.open": ("Q-PA", {"family": "passage", "direction": "d2", "condition": "open", "fields": ["rain"]},
                     DEFS_Q + D2 + ["opcond", "pa_rain"], ("yes", "no", NS, "rain:", "sunlight:")),
    "Q-PA.d1.sealed": ("Q-PA", {"family": "passage", "direction": "d1", "condition": "sealed",
                                "fields": ["visible_light"]},
                       DEFS_Q + D1 + ["opcond", "pa_vl"], ("yes", "no", NS, "rain:", "sunlight:")),
    "Q-PA.d2.sealed": ("Q-PA", {"family": "passage", "direction": "d2", "condition": "sealed",
                                "fields": ["visible_light"]},
                       DEFS_Q + D2 + ["opcond", "pa_vl"], ("yes", "no", NS, "rain:", "sunlight:")),
    "Q-PA.d2.sealed.sun": ("Q-PA", {"family": "passage", "direction": "d2", "condition": "sealed",
                                    "fields": ["sunlight", "visible_light"]},
                           DEFS_Q + D2 + ["opcond", "pa_sun", "pa_vl"],
                           ("yes", "no", NS, "rain:", "sunlight:")),
    "Q-HS": ("Q-HS", {"family": "heating_sameside"}, HEAT, PAIR_OPTS + ("answer:",)),
    "Q-ST": ("Q-ST", {"family": "sametype_sameside"}, SAMETYPE, tuple(spec.SAME_TYPE) + ("answer:",)),
    "Q-RS": ("Q-RS", {"family": "reseen_ring"}, ["v_marks", "rs_after", "rs_q", "rs_paren", "refl_alone"],
             ("yes", "no", NS, "answer:")),
    "Q-GD": ("Q-GD", {"family": "glass_door"}, DEFS_Q + D2 + ["opcond", "gd_cf", "gd_sun", "gd_rain"],
             HIT_OPTS + ("sun:", "rain:")),
    "Q-HOT.d1": ("Q-HOT", {"family": "hot_in_sun", "direction": "d1"}, DEFS_Q + D1 + ["opcond", "hot_1", "hot_q"],
                 PAIR_OPTS + ("answer:",)),
    "Q-HOT.d2": ("Q-HOT", {"family": "hot_in_sun", "direction": "d2"}, DEFS_Q + D2 + ["opcond", "hot_1", "hot_q"],
                 PAIR_OPTS + ("answer:",)),
    "Q-WARM.d1": ("Q-WARM", {"family": "warm_after_dark", "direction": "d1"},
                  DEFS_Q + D1 + ["opcond", "warm_1", "warm_thick", "wall_conv", "warm_q"], PAIR_OPTS + ("answer:",)),
    "Q-WARM.d2": ("Q-WARM", {"family": "warm_after_dark", "direction": "d2"},
                  DEFS_Q + D2 + ["opcond", "warm_1", "warm_thick", "wall_conv", "warm_q"], PAIR_OPTS + ("answer:",)),
    "Q-SP": ("Q-SP", {"family": "spill"}, ["consider_lead", "sp_q"], ("stays_on_surface", "partly", "soaks_in", NS,
                                                                       "answer:")),
    "Q-SH": ("Q-SH", {"family": "shinier"}, ["shn_lead", "shn_looks", "shn_with", "shn_q"], PAIR_OPTS + ("answer:",)),
    "Q-OS": ("Q-OS", {"family": "opening_surface"}, ["os_lead", "os_type", "os_panel", "os_refl", "rf_use"],
             TYPE_KEYS + ("reflective", "non_reflective", NS, "type:", "reflectance:")),
    "Q-ES": ("Q-ES", {"family": "exterior_space"}, ["es_lead", "es_ctx_q", "es_ctx_sep", "es_enc_q", "es_sh_q",
                                                    "es_sh_note"],
             ("outdoor", "semi_outdoor", "open_air", "roofed_open_sides", "enclosed_porch", "sunroom", "garage",
              "glazed_lobby", "other", "overhead", "slats_lattice", "none", "partial", NS, "context:", "enclosure:",
              "shelter:")),
    "Q-PO": ("Q-PO", {"family": "point_obstruction"}, ["consider_lead", "po_q", "po_inc"],
             ("none", "overhead", "side", "overhead_and_side", "other", NS, "answer:")),
    "Q-SU": ("Q-SU", {"family": "substrate"}, ["consider_lead", "su_q"], TYPE_KEYS + (NS, "answer:")),
    "Q-MR": ("Q-MR", {"family": "marker_reading"}, ["mr_look", "mr_head", "mr_line"], ("yes", "no", NS)),
    "Q-DS": ("Q-DS", {"family": "door_state"}, ["ds_lead", "ds_q"], ("open", "ajar", "closed", NS, "answer:")),
}


# From-above (d1) scenario lines carry "The arrow marks the opening reference, not a ray." except where the final frames
# (final_common.S2_FRAMES) removed the reference frame's OPENING callout and the direction text lost the arrow sentence
# (scene_030). Each d1 template therefore has a twin "<id>.noarrow" without that sentence; the
# selectors below pick it from the walk's direction text in s2_frames_dir().
ARROW = spec.DIRECTION_ARROW_SENTENCE.strip()
assert BANK["d1_arrow"][0] == ARROW
for _tid in [t for t in TEMPLATES if ".d1" in t]:
    _exp, _applies, _keys, _opts = TEMPLATES[_tid]
    TEMPLATES[_tid] = (_exp, {**_applies, "arrow_sentence": True}, _keys, _opts)
    TEMPLATES[_tid + ".noarrow"] = (_exp, {**_applies, "arrow_sentence": False}, [k for k in _keys if k != "d1_arrow"],
                                    _opts)
_ARROW_EPS = {}


def has_arrow(episode_id):
    """Whether the walk's from-above direction text (as the final frames give it) has the arrow sentence."""
    root = s2_frames_dir()
    if root not in _ARROW_EPS:
        _ARROW_EPS[root] = {e["episode_id"]: ARROW in e["direction_text"]["d1"]
                            for e in json.loads((root / "episodes.json").read_text())}
    return _ARROW_EPS[root][episode_id]


def substitutions(tid, n):
    """Rewording n (1-5) of template tid as [{original, replacement}] in the template's key order."""
    return [{"original": BANK[k][0], "replacement": BANK[k][1][n - 1]} for k in TEMPLATES[tid][2]]


def paraphrases_json():
    out = {}
    for tid, (exp, applies, keys, _) in TEMPLATES.items():
        out[tid] = {"experiment": exp, "applies_to": applies, "scope": "user text (every text block); system text unchanged",
                    "paraphrases": [{"id": f"p{n}", "substitutions": substitutions(tid, n)} for n in range(1, 6)]}
    return out


def apply_paraphrase(blocks, subs):
    """Apply one paraphrase to a request's user text blocks (list of str, or one str). Every original must be found."""
    single = isinstance(blocks, str)
    blocks = [blocks] if single else list(blocks)
    for s in subs:
        if not any(s["original"] in b for b in blocks):
            raise ValueError(f"paraphrase original not found: {s['original'][:80]!r}")
        blocks = [b.replace(s["original"], s["replacement"]) for b in blocks]
    return blocks[0] if single else blocks


def template_for(experiment, blocks, table=None):
    """The template of `experiment` whose originals all occur in the request (the one with the most originals)."""
    table = table or paraphrases_json()
    text = "\n".join([blocks] if isinstance(blocks, str) else blocks)
    fits = [(len(v["paraphrases"][0]["substitutions"]), tid) for tid, v in table.items() if v["experiment"] == experiment
            and all(s["original"] in text for s in v["paraphrases"][0]["substitutions"])]
    if not fits:
        raise ValueError(f"no {experiment} template fits this request")
    fits.sort(reverse=True)
    if len(fits) > 1 and fits[0][0] == fits[1][0]:
        raise ValueError(f"two {experiment} templates fit equally: {fits[:2]}")
    return fits[0][1]


# ── the final request texts these originals must match (rebuilt from final_common and the frozen request builders) ──────────────
S1_A_JSON = ("Required JSON structure (replace the placeholders with your selected values):\n"
             + json.dumps({"material": "<one listed material option>", "reflectance": "<one listed reflectance option>"}))
S1_P_RETURN = FC.S1_P_TEXT.split("\n")[-1].replace("{{", "{").replace("}}", "}")
Q_V5_DEFINITIONS = ("Scenario definitions:\n- FULLY OPEN: {open}\n- CLOSED: the door in the OPENING is closed, exactly as "
                    "it is built, with its own panels and glazing; nothing else changes.\n- Clear glass lets the direct "
                    "beam of visible sunlight through; intact glass stops rain.\n- From above means that both sunlight "
                    "and rain come straight down, vertically.\n- Use the stated hypothetical direction, not the weather "
                    "visible in the photographs. All other walls, roofs and permanent obstacles stay exactly as they are "
                    "in the photographs.")
Q_FAMILY_FINAL = {"passage_v5": "passage", "heating_sameside": "heating_sameside", "sametype_sameside": "sametype_sameside",
                  "reseen_dots": "reseen_ring", "glass_door_v5": "glass_door", "hot_in_sun_v5": "hot_in_sun",
                  "warm_after_dark_v5": "warm_after_dark", "spill_v5": "spill", "shinier": "shinier",
                  "opening_surface_v5": "opening_surface", "exterior_space_v5": "exterior_space",
                  "point_obstruction_v5": "point_obstruction", "substrate_v5": "substrate"}


def s1_samples():
    """Stage 1 user texts as the final runner builds them (final_common wording), a few option orders each."""
    out = {t: [] for t in ("S1-A", "S1-P", "S1-A2", "S1-P2")}
    for seed in range(3):
        rng = random.Random(f"robustness-s1|{seed}")
        mats = list(FC.S1_MATERIALS)
        rng.shuffle(mats)
        refl = ["reflective", "non_reflective"]
        rng.shuffle(refl)
        tm, po = ["low", "medium", "high"], ["non-porous", "semi-porous", "porous"]
        rng.shuffle(tm)
        rng.shuffle(po)
        for two in (False, True):
            ring = FC.S1_RING_SENTENCE.format(s="s" if two else "")
            a = "\n".join([ring, FC.S1_CATEGORY_DEFINITIONS,
                           FC.S1_MATERIAL_LINE.format(options=", ".join(mats + [CT])),
                           FC.S1_REFLECTANCE_LINE.format(options=", ".join(refl + [CT])), FC.S1_CANNOT_LINE, S1_A_JSON])
            p = FC.S1_P_TEXT.format(ring=ring, tm_options=", ".join(tm + [CT]), po_options=", ".join(po + [CT]))
            second = [FC.S1_SECOND_PHOTO.format(n=seed + 2)] if two else []
            out["S1-A2" if two else "S1-A"].append([a] + second)
            out["S1-P2" if two else "S1-P"].append([p] + second)
    return out


def finalise_s2(family, text):
    """The v5 question text with the final protocol's decided changes (final_common), as the final runner applies them."""
    if family in ("P_surface", "M_recall"):
        assert FC.S2_REFLECTANCE_FROZEN in text
        text = text.replace(FC.S2_REFLECTANCE_FROZEN, FC.S2_REFLECTANCE_QUESTION)
        text = text.replace('or "not_sure".', 'or "not_sure". ' + (FC.S2_PAINT_SENTENCE_RECALL if family == "M_recall"
                                                                   else FC.S2_PAINT_SENTENCE), 1)
    if family == "P_surface":
        text = text.replace("material underneath. Options:", "material underneath. " + FC.S2_FINISH_PRECEDENCE + " Options:")
    if family == "P_opening":
        text = text.replace("How wide is it? Options:", f"How wide is it? {FC.OPENING_NA_SENTENCE} Options:")
        text = text.replace("clear gap. Options:", f"clear gap. {FC.OPENING_NA_SENTENCE} Options:")
        text = text.replace("Report the observed state.", "Report the observed state. " + FC.DOOR_STATE_SENTENCE)
    if family in ("D_same_type", "M_applyD"):
        text = text.replace("paint or thin coating; ", "")
        assert "Material types: " + FC.TYPE_LIST_TEXT + "." in text
    return add_wall_convention(family, text)


WALL_CONVENTION_AFTER = {"D_same_type": "Ignore thin paint or coatings and judge the main material.",
                         "M_applyD": "Ignore thin paint or coatings and judge the main material.",
                         "sametype_sameside": "Ignore thin paint or coatings and judge the main material.",
                         "C_heating": "Ignore colour, finish, moisture and thickness.",
                         "heating_sameside": "Ignore colour, finish, moisture and thickness."}


def add_wall_convention(family, text):
    """final_common.PAINTED_WALL_CONVENTION right after the family's 'Ignore ...' sentence (Q-WARM has it in
    final_common.QWARM_QUESTION already)."""
    after = WALL_CONVENTION_AFTER.get(family)
    if after:
        assert text.count(after) == 1 and FC.PAINTED_WALL_CONVENTION not in text, (family, text[:80])
        text = text.replace(after, after + " " + FC.PAINTED_WALL_CONVENTION)
    return text


def s2_template_of(item):
    fam = item["family"]
    if fam in ("A_exposure", "B_passage"):
        return f"S2-{fam[0]}.{item['direction']}" + (".noarrow" if item["direction"] == "d1" and
                                                     not has_arrow(item["episode_id"]) else "")
    return {"P_surface": "S2-P", "P_opening": "S2-O", "D_same_type": "S2-D", "V_reseen": "S2-V", "C_heating": "S2-C",
            "M_recall": "S2-M.recall", "M_applyA": "S2-M.applyA", "M_applyD": "S2-M.applyD"}[fam]


def s2_samples():
    """Stage 2 question texts of all 56 walks (v5 wording via final_s2_prompts.applied, then finalise_s2) and note requests."""
    import final_s2_prompts as V5
    from blockmind.level2 import dataset as dataset_mod, prompts
    ds = dataset_mod.load(FC.S2_RING)
    out = {}
    with V5.applied("v5"):
        for item in ds["items"]:
            ep = ds["episodes"][item["episode_id"]]
            text = finalise_s2(item["family"], prompts.question_text(item, ep))
            out.setdefault(s2_template_of(item), []).append([text])
    request = spec.NOTE_REQUEST.replace(FC.NOTE_APPEARANCE_FROZEN, FC.NOTE_APPEARANCE_FINAL)
    for k in range(1, 13):
        intro = spec.NOTE_INSTRUCTION.format(notes="(no notes yet)" if k == 1 else "notes", k=k)
        out.setdefault("S2-N", []).append([intro, f"Image {k}:", request])
        out.setdefault("S2-F", []).append([intro, f"Image {k}:", V5.FREE_NOTE_REQUEST])
    return out


def q_template_of(family, item_id, fields):
    if family == "passage":
        _, eid, d, cond = item_id.split(":")
        return f"Q-PA.{d}.{cond}" + (".sun" if "sunlight" in fields else "") + \
            (".noarrow" if d == "d1" and not has_arrow(eid) else "")
    if family in ("hot_in_sun", "warm_after_dark"):
        eid, d = item_id.split(":")[1:3]
        return ("Q-HOT." if family == "hot_in_sun" else "Q-WARM.") + d + \
            (".noarrow" if d == "d1" and not has_arrow(eid) else "")
    return FC.Q_FAMILIES[family][0]


def q_samples():
    """Question-set texts as the final build words them (data/benchmark/questions/items.jsonl), per template."""
    out = {}
    for it in rows(FC.Q_DATA / "items.jsonl"):
        out.setdefault(q_template_of(it["family"], it["item_id"], list(it["options"])), []).append([it["text"]])
    return out


def all_samples():
    """Rebuilt final texts per template. The rebuilt texts follow the frozen direction texts (all with the arrow), so the
    texts are grouped by whether the arrow sentence is present, and each '.noarrow' template is also checked on its
    twin's texts with that sentence removed (exactly what the final frames did to scene_030)."""
    raw = {**s1_samples(), **s2_samples(), **q_samples()}
    out = {}
    for tid, texts in raw.items():
        for blocks in texts:
            base = tid.replace(".noarrow", "")
            t = base + (".noarrow" if ".d1" in base and not any(ARROW in b for b in blocks) else "")
            out.setdefault(t, []).append(blocks)
    for tid in [t for t in TEMPLATES if t.endswith(".noarrow")]:
        out.setdefault(tid, [])
        out[tid] += [[b.replace(ARROW + " ", "") for b in blocks] for blocks in out.get(tid[:-len(".noarrow")], [])[:20]]
    return out


# ── checks ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _count(text, token):
    """Occurrences of an option value / key as a whole token (not inside longer identifiers or hyphenated words)."""
    return len(re.findall(r"(?<![\w-])" + re.escape(token) + r"(?![\w-])", text, flags=re.IGNORECASE))


def protected(text, options):
    """Everything a rewording must keep: option values and JSON keys, identifiers, numbers, quoted tokens, capitalised
    labels, the reflectance definition, the marker colour word and the unit symbols."""
    return {"options": {o: _count(text, o) for o in options},
            "identifiers": sorted(re.findall(r"[A-Za-z]+(?:_[A-Za-z0-9]+)+", text)),
            "numbers": sorted(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)),
            "quoted": sorted(re.findall(r'"[^"\n]*"', text)),
            "labels": sorted(re.findall(r"\b[A-Z]{2,}\b", text)),
            "definition": text.count(FC.REFLECTIVE_DEFINITION),
            "red": len(re.findall(r"\bred\b", text, flags=re.IGNORECASE)),
            "symbols": [text.count(c) for c in "×³·[]"]}


KEEP_FINAL_WORD = {"s1_ring3"}       # continues as "." (one photo) or "s." (two photos)


def _shape(key, original, replacement):
    """Fragments keep their joints: a leading space stays a space (or punctuation that joins, such as ','), a trailing
    space stays, the final punctuation stays (s1_ring3: the final word), and a capital first letter stays capital."""
    if original[:1].isspace() and not (replacement[:1].isspace() or replacement[:1] in ",;:."):
        return "leading space lost"
    if not original[:1].isspace() and replacement[:1].isspace():
        return "leading space added"
    if original[-1:].isspace() != replacement[-1:].isspace():
        return "trailing space differs"
    o, r = original.strip(), replacement.strip()
    if key in KEEP_FINAL_WORD:
        if o.split()[-1] != r.split()[-1]:
            return "final word differs"
    elif not o[-1].isalpha() and o[-1] != r[-1]:
        return "final punctuation differs"
    if o[0].isupper() and not r[0].isupper():
        return "capital first letter lost"
    return None


def check_paraphrases(table=None, samples=None, verbose=True):
    table = table or json.loads(PARAPHRASES.read_text())
    samples = samples if samples is not None else all_samples()
    errors, n_texts = [], 0
    for key, (orig, words) in BANK.items():
        if len(words) != 5 or len(set(words)) != 5:
            errors.append(f"bank {key}: needs 5 distinct rewordings")
        for w in words:
            if not orig or not w or w == orig:
                errors.append(f"bank {key}: empty or unchanged rewording")
            why = _shape(key, orig, w)
            if why:
                errors.append(f"bank {key}: {why}: {w!r}")
    used = {k for v in TEMPLATES.values() for k in v[2]}
    if used != set(BANK):
        errors.append(f"bank keys unused {sorted(set(BANK) - used)} / unknown {sorted(used - set(BANK))}")
    if set(table) != set(TEMPLATES):
        errors.append("paraphrases.json templates differ from TEMPLATES (rebuild)")
    for tid, entry in table.items():
        options = TEMPLATES[tid][3]
        paras = entry["paraphrases"]
        if [p["id"] for p in paras] != [f"p{n}" for n in range(1, 6)]:
            errors.append(f"{tid}: needs paraphrases p1..p5")
        originals = [s["original"] for s in paras[0]["substitutions"]]
        for p in paras:
            if [s["original"] for s in p["substitutions"]] != originals:
                errors.append(f"{tid} {p['id']}: originals differ between paraphrases")
            for s in p["substitutions"]:
                if not s["original"].strip() or not s["replacement"].strip() or s["replacement"] == s["original"]:
                    errors.append(f"{tid} {p['id']}: empty or unchanged substitution {s['original'][:50]!r}")
                for o in originals:
                    if o in s["replacement"]:
                        errors.append(f"{tid} {p['id']}: replacement contains original {o[:40]!r} (order-dependent)")
        for a in originals:
            for b in originals:
                if a != b and a in b:
                    errors.append(f"{tid}: original {a[:40]!r} lies inside another original")
        texts = samples.get(tid, [])
        if not texts:
            if not tid.startswith("Q-"):        # a question template no final item uses has nothing to verify
                errors.append(f"{tid}: no sample texts to verify against")
            continue
        for blocks in texts:
            joined = "\n".join(blocks)
            for o in originals:
                if o not in joined:
                    errors.append(f"{tid}: original not in a final text: {o[:70]!r} | text: {joined[:120]!r}")
                    break
            else:
                base, outs = protected(joined, options), []
                for p in paras:
                    new = "\n".join(apply_paraphrase(blocks, p["substitutions"]))
                    if new == joined or any(o in new for o in originals):
                        errors.append(f"{tid} {p['id']}: text unchanged or an original left after substitution")
                    got = protected(new, options)
                    if got != base:
                        diff = {k: (base[k], got[k]) for k in base if base[k] != got[k]}
                        if "options" in diff:
                            diff["options"] = {o: (base["options"][o], got["options"][o]) for o in options
                                               if base["options"][o] != got["options"][o]}
                        errors.append(f"{tid} {p['id']}: protected tokens changed {diff}")
                    outs.append(new)
                if len(set(outs)) != 5:
                    errors.append(f"{tid}: two paraphrases give the same text")
                n_texts += 1
    errors = list(dict.fromkeys(errors))
    if verbose:
        print(f"paraphrases: {len(table)} templates x 5, {len(BANK)} bank sentences, verified on {n_texts} final texts; "
              f"{len(errors)} problems")
        for e in errors[:40]:
            print("  " + e)
    return errors


# ══ answer-format ablation (2 x 3) ═══════════════════════════════════════════════════════════════════════════════════
# What each format replaces. Stage 1: the system sentence about JSON and the JSON line(s) at the end of the user text.
# Question sets: the JSON sentence of the Stage 2 system text; the user text has no JSON line (the grammar carries the
# keys), so free and choice append their instruction as the last line of the question.
S1_SYSTEM_JSON = {"S1-A": "Return exactly the requested JSON object and no explanation.",
                  "S1-P": "Return only the requested JSON object without explanation."}
Q_SYSTEM_JSON = "Answer with the requested JSON only, using exactly the listed option values."
assert all(s in t for s, t in ((S1_SYSTEM_JSON["S1-A"], FC.S1_SYSTEM_A), (S1_SYSTEM_JSON["S1-P"], FC.S1_SYSTEM_P),
                               (Q_SYSTEM_JSON, spec.SYSTEM_TEMPLATE)))
FREE_HEAD = ("Answer in plain text, not JSON. You may explain your reasoning first. End your reply with one line per "
             "{unit}, in exactly this form{how}:")
S1_FIELDS = {"S1-A": [("material", "<one listed material option>"), ("reflectance", "<one listed reflectance option>")],
             "S1-P": [("heat_capacity_estimate", "<number>"), ("thermal_mass", "<one listed option>"),
                      ("porosity", "<one listed option>")]}


def s1_format_texts(experiment, fmt):
    """(system sentence, user line) replacing S1_SYSTEM_JSON[experiment] and the JSON line, for one format."""
    fields = S1_FIELDS[experiment]
    if fmt == "json":
        return S1_SYSTEM_JSON[experiment], (S1_A_JSON if experiment == "S1-A" else S1_P_RETURN)
    if fmt == "free":
        return ("Answer in plain text, not JSON; you may explain your reasoning before the final answer lines.",
                FREE_HEAD.format(unit="property", how=" (replace each placeholder with your selected value)") + "\n"
                + "\n".join(f"{name}: {ph}" for name, ph in fields))
    names = [n for n, _ in fields]
    return ("Return exactly the requested values, one per line, and no explanation.",
            f"Reply with only your selected values for {', '.join(names[:-1])} and {names[-1]}, one per line in that "
            "order, and nothing else (replace each placeholder with your selected value):\n"
            + "\n".join(ph if name != "thermal_mass" and name != "porosity" else f"<one listed {name} option>"
                        for name, ph in fields))


def q_format_texts(fields, fmt):
    """(system sentence replacing Q_SYSTEM_JSON, line appended to the question or None) for a question-set item whose
    answer fields are `fields` (the item's option keys, in order)."""
    if fmt == "json":
        return Q_SYSTEM_JSON, None
    if fmt == "free":
        return ("Answer in plain text in the form the question asks for, using exactly the listed option values.",
                FREE_HEAD.format(unit="question", how=", replacing each <option> with one of the options listed for "
                                 "that question, written exactly as listed and without the description in parentheses")
                + "\n" + "\n".join(f"{f}: <option>" for f in fields))
    if len(fields) == 1:
        line = ("Reply with only the option you select, written exactly as listed and without the description in "
                "parentheses, and nothing else.")
    else:
        line = (f"Reply with only the option you select for each question, one per line in the order the questions are "
                f"asked ({len(fields)} lines), each written exactly as listed and without the description in "
                "parentheses, and nothing else.")
    return "Answer with the requested option values only, using exactly the listed option values.", line


_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
STRIP = " \t*_`\"'"


# A model's own answer delimiters, not answer content: GLM-4.xV wraps an unconstrained final answer in its answer-box
# tokens (<|begin_of_box|>no<|end_of_box|>), as its chat template asks; without the grammar they reach the text.
ANSWER_DELIMITERS = ("<|begin_of_box|>", "<|end_of_box|>")


def _clean(text):
    """Answer text without reasoning blocks (a stray leading reasoning part up to '</think>' is dropped too) and
    without a model's answer delimiters (ANSWER_DELIMITERS)."""
    t = text or ""
    for tok in ANSWER_DELIMITERS:
        t = t.replace(tok, "")
    t = _THINK.sub("", t)
    if "</think>" in t.lower():
        t = re.split(r"</think>", t, flags=re.IGNORECASE)[-1]
    return t


def option_aliases(allowed):
    """{lower-case form: option} beyond the option values themselves, for a field given as {option: shown text} (the
    question sets, whose options are shown as 'value (label)'; final_questions.labelled flattens a label's own
    description to 'head: description', so no shown text nests parentheses): the whole shown text, its label and, for a
    'head: description' label, the head ('stone (natural stone: granite, ...)' -> 'natural stone: granite, ...' and
    'natural stone'). A form equal to another option's value, or shared by two options, is not used. A plain list of
    options (Stage 1) has no aliases."""
    if not isinstance(allowed, dict):
        return {}
    values = {o.lower() for o in allowed}
    forms = {}
    for o, shown in allowed.items():
        got = {shown or o}
        m = re.fullmatch(re.escape(o) + r" \(([^()]+)\)", shown or "")
        if m:
            got.add(m.group(1))
            if ": " in m.group(1):
                got.add(m.group(1).split(": ", 1)[0])
        for f in got:
            if f.lower() not in values:
                forms.setdefault(f.lower(), set()).add(o)
    return {f: next(iter(os)) for f, os in forms.items() if len(os) == 1}


def _value(raw, allowed):
    """A raw answer value -> (canonical option or number or None, ok). Strict: surrounding whitespace, markdown emphasis
    characters (* _ `) and quotes, one trailing period and a trailing parenthesised description are removed; the rest must
    equal a listed option (case-insensitive), or for a number field be a non-negative decimal number (optional exponent,
    optionally followed by a unit starting 'MJ'); null is not a number (2026-12-09: the estimate is required). A field
    given as {option: shown text} also accepts the shown text, its label and the label's head (option_aliases), before
    and after the trailing description is removed."""
    v = raw.strip(STRIP)
    if v.endswith("."):
        v = v[:-1].strip(STRIP)
    aliases = option_aliases(allowed)
    if v.lower() in aliases:
        return aliases[v.lower()], True
    v = re.sub(r"\s*\([^()]*\)$", "", v).strip(STRIP)
    if allowed == "number":
        m = re.fullmatch(r"\+?(\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?:\s*MJ\S*.*)?", v)
        return (float(m.group(1)), True) if m else (None, False)
    hit = [o for o in allowed if o.lower() == v.lower()]
    if len(hit) == 1:
        return hit[0], True
    return (aliases[v.lower()], True) if v.lower() in aliases else (None, False)


def parse_answer(fmt, text, fields):
    """Strict parse of a free / choice / json answer. fields: [(name, [options] or {option: shown text} or "number")]
    in the stated order ({option: shown text}: the question sets, see option_aliases). Returns {"answer": {name: value}, "invalid": [names], "valid": bool}; an invalid field is scored wrong."""
    answer, invalid = {}, []
    body = _clean(text)
    if fmt == "json":
        try:      # final_common.json_from_text (2026-12-10): the frozen extractor, then the first-{ to last-} span
            obj = json.loads(FC.json_from_text(body))
        except Exception:
            obj = None
        if not isinstance(obj, dict) or set(obj) != {n for n, _ in fields}:
            return {"answer": {n: None for n, _ in fields}, "invalid": [n for n, _ in fields], "valid": False}
        for name, allowed in fields:
            v = obj[name]
            ok = (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0) \
                if allowed == "number" else (isinstance(v, str) and v in allowed)
            answer[name] = v if ok else None
            if not ok:
                invalid.append(name)
        return {"answer": answer, "invalid": invalid, "valid": not invalid}
    lines = [l.strip() for l in body.splitlines() if l.strip() and not re.fullmatch(r"`{3}\w*", l.strip())]
    if fmt == "choice" and len(lines) != len(fields):
        return {"answer": {n: None for n, _ in fields}, "invalid": [n for n, _ in fields], "valid": False}
    for i, (name, allowed) in enumerate(fields):
        label = re.compile(r"^(?:[-*>]\s*)?[*_`]*" + re.escape(name) + r"[*_`]*\s*:\s*(.*)$", re.IGNORECASE)
        if fmt == "free":
            found = [m.group(1) for l in lines if (m := label.match(l))]
            raw = found[-1] if found else None
            if raw is None and len(fields) == 1 and lines and _value(lines[-1], allowed)[1]:
                raw = lines[-1]     # single-field question answered with a bare final option line (2026-12-10)
        else:
            m = label.match(lines[i])
            raw = m.group(1) if m else lines[i]
        value, ok = _value(raw, allowed) if raw is not None else (None, False)
        answer[name] = value
        if not ok:
            invalid.append(name)
    return {"answer": answer, "invalid": invalid, "valid": not invalid}


PARSE_RULES = {
    "common": ["Reasoning blocks (<think>...</think>, or everything up to a stray '</think>') are removed first; server-"
               "separated reasoning is never parsed. A model's own answer delimiters (GLM's <|begin_of_box|> / "
               "<|end_of_box|>) are removed too.",
               "A value is normalised only by removing surrounding whitespace, markdown emphasis (** __ `), surrounding "
               "quotes, one trailing period and a trailing parenthesised description; it must then equal one listed "
               "option (case-insensitive) or, for heat_capacity_estimate, be a non-negative decimal number (optional "
               "exponent; optionally followed by a unit starting 'MJ'); null is not accepted (the estimate is required).",
               "Question sets show an option as 'value (label)' (a label's own description flattened to 'head: "
               "description', e.g. 'stone (natural stone: granite, marble, slate, limestone, gravel)'); besides the value, "
               "the whole shown text, the label and the label's head are accepted (case-insensitive), unless that form "
               "is another option's value or is shared by two options.",
               "Anything else (no answer line, an unlisted value, two values) makes that field invalid; an invalid field "
               "is scored wrong, never as a guess. The parse-failure rate is reported per model and cell."],
    "json": "As the main runs: the answer must be one JSON object with exactly the required keys (constrained decoding; "
            "Kimi-VL answers in free text and its object is extracted, as in the main runs); each value must be a listed "
            "option (heat_capacity_estimate: a finite number >= 0; null is invalid).",
    "free": "For each field, the LAST line of the form '<field>: <value>' (optionally preceded by a list marker and "
            "with markdown around the field name; field name case-insensitive) gives the value; text before it, "
            "including reasoning that mentions other options, is ignored. A question with a single field and no such "
            "line: the last line counts when it is exactly one listed option (in an accepted form), e.g. GLM's answer "
            "box '<|begin_of_box|>closed<|end_of_box|>' (2026-12-10; any model).",
    "choice": "After removing blank lines and code-fence lines, the reply must have exactly one line per field; line i "
              "is field i in the stated order (an optional '<field>:' prefix is allowed); any other line count makes the "
              "whole answer invalid.",
}


def format_ablation_json():
    cells = [{"cell": f"{think}:{fmt}", "thinking": think, "format": fmt, "grammar": fmt == "json"}
             for think in ("off", "on") for fmt in ("free", "json", "choice")]
    s1 = {exp: {"replaces": {"system_sentence": S1_SYSTEM_JSON[exp],
                             "user_line": S1_A_JSON if exp == "S1-A" else S1_P_RETURN},
                "formats": {fmt: dict(zip(("system_sentence", "user_line"), s1_format_texts(exp, fmt)))
                            for fmt in ("free", "json", "choice")},
                "fields": [n for n, _ in S1_FIELDS[exp]]} for exp in ("S1-A", "S1-P")}
    q = {"replaces": {"system_sentence": Q_SYSTEM_JSON, "user_line": None},
         "formats": {fmt: {"system_sentence": q_format_texts(["answer"], fmt)[0],
                           "user_line_one_field": q_format_texts(["answer"], fmt)[1],
                           "user_line_two_fields_example": q_format_texts(["sun", "rain"], fmt)[1]}
                     for fmt in ("free", "json", "choice")},
         "fields": "the item's option keys in their stored order (e.g. ['answer'], ['sun', 'rain'], ['sunlight', "
                   "'visible_light']); q_format_texts(fields, fmt) builds the exact line",
         "placement": "free / choice: appended to the question text after one newline (where the main run has nothing; "
                      "for Kimi-VL it replaces final_s2_prompts.FORMAT_LINE); json: as the main run"}
    return {"created": CREATED, "protocol": FC.PROTOCOL,
            "design": {"cells": cells, "experiments": {"stage1": ["S1-A", "S1-P"], "questions": "every Q family"},
                       "items": "the robustness subset (final_common.load_splits()['robustness']): its Stage 1 points and "
                                "the question-set items of its walks",
                       "decoding": "thinking off: greedy (temperature 0, seed 0); thinking on: the model's thinking setting "
                                   "and reasoning cap of the main run (Stage 1 16,384; question sets 22,000); the cell "
                                   "on:json and off:json are the main runs' own settings and may reuse their answers on "
                                   "the subset (question sets with thinking off are new)",
                       "answer_budgets": {"stage1": {"json": 256, "choice": 256, "free": 1024},
                                          "questions": {"json": 200, "choice": 200, "free": 1024},
                                          "why": "free text may explain before its answer lines; a reply cut off before "
                                                 "them is unparseable (stop reason logged)"},
                       "samples": "one per item and cell (temperature 0 where the model allows it)",
                       "scoring": "unparseable = wrong; report accuracy, parse-failure rate and the free - json and choice "
                                  "- json differences per model, with thinking off and on"},
            "stage1": s1, "questions": q, "parse_rules": PARSE_RULES,
            "parser": "scripts/final_robustness.py parse_answer(format, text, fields)"}


def check_formats():
    errs = []
    A = [("material", list(FC.S1_MATERIALS) + [CT]), ("reflectance", ["reflective", "non_reflective", CT])]
    P = [("heat_capacity_estimate", "number"), ("thermal_mass", ["low", "medium", "high", CT]),
         ("porosity", ["non-porous", "semi-porous", "porous", CT])]

    def shown(v, lab):        # final_questions.labelled: 'value (label)', a label's own description as 'head: ...'
        m = re.fullmatch(r"(.+?) \(([^()]+)\)", lab)
        return f"{v} ({m.group(1)}: {m.group(2)})" if m else (v if lab in (v, v.replace("_", " ")) else f"{v} ({lab})")
    QT = [("answer", {**{t: shown(t, lab) for t, lab in FC.TYPE_LABEL.items()}, NS: NS})]
    cases = [
        ("free", "It looks like wood, not plastic.\nmaterial: wood\nreflectance: non_reflective", A, True,
         {"material": "wood", "reflectance": "non_reflective"}),
        ("free", "Reasoning...\n**material:** Plaster or drywall.\n- reflectance: `reflective`", A, True,
         {"material": "plaster or drywall", "reflectance": "reflective"}),
        ("free", "material: wood\nmaterial: glass\nreflectance: reflective", A, True,
         {"material": "glass", "reflectance": "reflective"}),
        ("free", "The material is wood and it is reflective.", A, False, None),
        ("free", "material: wood or glass\nreflectance: reflective", A, False, None),
        ("choice", "wood\nnon_reflective", A, True, {"material": "wood", "reflectance": "non_reflective"}),
        ("choice", "material: wood\nreflectance: non_reflective", A, True, {"material": "wood", "reflectance": "non_reflective"}),
        ("choice", "wood\nnon_reflective\nBecause of the grain.", A, False, None),
        ("choice", "non_reflective\nwood", A, False, None),
        ("choice", "1.9\nmedium\nporous", P, True, {"heat_capacity_estimate": 1.9, "thermal_mass": "medium", "porosity": "porous"}),
        ("choice", "null\ncannot_tell\nnon-porous", P, False, None),             # the estimate is required
        ("choice", "0.8\ncannot_tell\nnon-porous", P, True, {"heat_capacity_estimate": 0.8, "thermal_mass": CT,
                                                              "porosity": "non-porous"}),
        ("json", '{"heat_capacity_estimate": null, "thermal_mass": "low", "porosity": "porous"}', P, False, None),
        ("json", '{"heat_capacity_estimate": 0.5, "thermal_mass": "low", "porosity": "porous"}', P, True,
         {"heat_capacity_estimate": 0.5, "thermal_mass": "low", "porosity": "porous"}),
        ("free", "heat_capacity_estimate: 2.1 MJ/(m³·K)\nthermal_mass: high\nporosity: semi-porous", P, True,
         {"heat_capacity_estimate": 2.1, "thermal_mass": "high", "porosity": "semi-porous"}),
        ("free", "heat_capacity_estimate: about 2\nthermal_mass: high\nporosity: porous", P, False, None),
        ("choice", "-1.5\nlow\nporous", P, False, None),
        ("choice", "2.4e0\nhigh\nnon-porous", P, True, {"heat_capacity_estimate": 2.4, "thermal_mass": "high",
                                                          "porosity": "non-porous"}),
        ("json", '{"material": "wood", "reflectance": "reflective"}', A, True, {"material": "wood", "reflectance": "reflective"}),
        ("json", '{"material": "Wood", "reflectance": "reflective"}', A, False, None),
        ("free", "<think>material: glass</think>\nmaterial: metal\nreflectance: reflective", A, True,
         {"material": "metal", "reflectance": "reflective"}),
        ("choice", "first (marker 3)", [("answer", ["first", "second", "about_the_same", NS])], True, {"answer": "first"}),
        ("free", "answer: stays_on_surface.", [("answer", ["stays_on_surface", "partly", "soaks_in", NS])], True,
         {"answer": "stays_on_surface"}),
        # question sets: {option: shown text} fields accept the value, the shown text, its label and the label's head
        ("choice", "stone (natural stone: granite, marble, slate, limestone, gravel)", QT, True, {"answer": "stone"}),
        ("free", "answer: natural stone: granite, marble, slate, limestone, gravel", QT, True, {"answer": "stone"}),
        ("free", "answer: Natural stone", QT, True, {"answer": "stone"}),
        ("choice", "glass (glass: clear, frosted, tinted, mirror, glass block)", QT, True, {"answer": "glass"}),
        ("choice", "glass (clear, frosted, tinted, mirror, glass block)", QT, True, {"answer": "glass"}),
        ("choice", "wood or bamboo", QT, True, {"answer": "wood_bamboo"}),
        ("choice", "wood", QT, False, None),
        ("choice", "marker 3", [("answer", {"first": "first (marker 3)", "second": "second (marker 5)",
                                            "about_the_same": "about_the_same", NS: NS})], True, {"answer": "first"}),
        ("json", '{"answer": "glass"}\n```', QT, True, {"answer": "glass"}),     # trailing fence (json_from_text)
        ("json", '```json\n{"answer": "glass"}\n```', QT, True, {"answer": "glass"}),
    ]
    for fmt, text, fields, valid, expect in cases:
        got = parse_answer(fmt, text, fields)
        if got["valid"] != valid or (expect is not None and got["answer"] != expect):
            errs.append(f"parse {fmt} {text[:40]!r}: {got}")
    table = json.loads(FORMATS.read_text())
    if table != json.loads(json.dumps(format_ablation_json(), ensure_ascii=False)):
        errs.append("format_ablation.json differs from the code (rebuild)")
    for exp in ("S1-A", "S1-P"):
        sample = s1_samples()[exp][0][0]
        system = FC.S1_SYSTEM_A if exp == "S1-A" else FC.S1_SYSTEM_P
        for fmt in ("free", "json", "choice"):
            sys_s, line = s1_format_texts(exp, fmt)
            if S1_SYSTEM_JSON[exp] not in system or sample.count(table["stage1"][exp]["replaces"]["user_line"]) != 1:
                errs.append(f"{exp}: the replaced JSON sentence / line is not in the final text")
            new = sample.replace(table["stage1"][exp]["replaces"]["user_line"], line)
            if fmt != "json" and ("{" in new or "JSON structure" in new):
                errs.append(f"{exp} {fmt}: JSON left in the text")
            for name, _ in S1_FIELDS[exp]:
                if name not in line:
                    errs.append(f"{exp} {fmt}: field {name} not named")
    print(f"format ablation: 6 cells, {len(cases)} parser cases; {len(errs)} problems")
    for e in errs:
        print("  " + e)
    return errs


# ══ memory controls and the facts-in-text arm ═════════════════════════════════════════════════════════════════════════
CURRENT_PHOTO_ONLY = ("You walked through the house one image at a time and kept no notes; earlier images are no longer "
                      "available.\nCurrent view: Image {k}.")
NOTES_ONLY_LAST_LINE = ("The current view, Image {k}, is not shown in this control condition; answer from your notes "
                        "alone.")
FACTS_HEADER = ("Accurate facts about the marked surfaces and the opening in these images, from the reference "
                "annotations:")
FACTS_MARKER = "Marker {n} ({images}, {where}): {entry}; finish {finish}; {reflectance}; shelter: {shelter}."
FACTS_OPENING = ("OPENING{where}: {kind}; width: {width}; see-through: {see_through}; blocking: {blocking}; observed "
                 "state: {state}.")
M_NOTE_INTRO = ("You walked through the house one image at a time and could keep only short written notes; earlier "
                "images are no longer available.")


def invariance_order(episode_id, k):
    """Presentation order of the invariance control at round k (k >= 3): Images 1..k-1 shuffled with a per-walk seed
    (rotated by one if the shuffle returns the walking order), then the current Image k last."""
    if k < 3:
        raise ValueError("invariance needs k >= 3 (at least two earlier photos to shuffle)")
    order = list(range(1, k))
    random.Random(f"final-invariance|{episode_id}|{k}").shuffle(order)
    if order == sorted(order):
        order = order[1:] + order[:1]
    return order + [k]


def notes_header(k):
    """M_note's notes header with the final 'Image 1' fix (round k = 2 used to read 'Images 1 to 1')."""
    return ("Your notes, written by you after Image 1:" if k - 1 == 1
            else f"Your notes, written by you after each of Images 1 to {k - 1}:")


def notes_only_from_m_note(m_note_blocks, k):
    """notes_only = the final M_note context with the current view removed: the text up to '>>>' kept verbatim, the line
    'Current view: Image k.' replaced by NOTES_ONLY_LAST_LINE, and the 'Image k:' label and photo dropped."""
    text = m_note_blocks[0]["text"]
    last = f"\nCurrent view: Image {k}."
    if not text.endswith(last) or ">>>" not in text:
        raise ValueError("not an M_note context with notes")
    rest = m_note_blocks[1:]
    assert [b["type"] for b in rest] == ["text", "image"] and rest[0]["text"] == f"Image {k}:", rest
    return [{"type": "text", "text": text[: -len(last)] + "\n" + NOTES_ONLY_LAST_LINE.format(k=k)}]


def context_blocks(control, episode, *, k, m_note_blocks=None):
    """Context blocks (before the memory question) of a memory control, in blockmind.level2.prompts' block format.
    notes_only needs the final M_note context of the same item and round (m_note_blocks)."""
    from blockmind.level2 import prompts
    if control == "current_photo_only":
        return [{"type": "text", "text": CURRENT_PHOTO_ONLY.format(k=k)}] + prompts.image_blocks(episode, [k])
    if control == "notes_only":
        return notes_only_from_m_note(m_note_blocks, k)
    if control == "invariance":
        full = prompts.context_blocks("M_full", episode, k=k)          # M_full's own closing sentence, unchanged
        return prompts.image_blocks(episode, invariance_order(episode["episode_id"], k)) + [full[-1]]
    raise ValueError(control)


def _plain(value, labels=None):
    if value in (None, spec.ND, NS):
        return "unknown"
    return (labels or {}).get(value, value.replace("_", " "))


def _state(value):
    if isinstance(value, (list, tuple)):          # the door state differs between images: every accepted state
        return " or ".join(_plain(v, spec.STATE_LABELS) for v in value) + " (it differs between images)"
    return _plain(value, spec.STATE_LABELS)


def facts_text(facts):
    """The facts_in_text block for one walk, from the FINAL key (not_determinable / missing -> 'unknown').

    facts = {"markers": {number: {"ref": final_common.paint_rule(...) result, or "entry" / "type" after the paint rule;
                                  "finish", "reflectance", "shelter", "frames", "side"}},
             "opening": {"kind", "width", "see_through", "blocking", "state" (a list when it differs between images),
                         optional "frames"},          (scripts/final_s2.py's "opening_key" is accepted too)
             optional "omitted_markers": [numbers removed by QC]}"""
    from blockmind.level2 import prompts
    lines, omitted = [], {str(n) for n in facts.get("omitted_markers", ())}
    for n in sorted(facts["markers"], key=int):
        if str(n) in omitted:
            continue
        m = facts["markers"][n]
        ref = m.get("ref") or {"entry": m.get("entry"), "type": m.get("type")}
        entry = FC.oracle_entry_text(ref) if (ref.get("entry") or ref.get("type")) else "reference entry unknown"
        lines.append(FACTS_MARKER.format(
            n=n, images=prompts.images_phrase(m["frames"]),
            where="before walking through the OPENING" if m["side"] == "indoor" else "after walking through the OPENING",
            entry=entry, finish=_plain(m.get("finish")),
            reflectance=FC.ORACLE_REFLECTANCE_WORDS.get(m.get("reflectance"), "reflectance unknown"),
            shelter=_plain(m.get("shelter"), spec.SHELTER_LABELS)))
    o = facts.get("opening_key") or facts["opening"]
    frames = o.get("frames") or (facts.get("opening") or {}).get("frames")
    lines.append(FACTS_OPENING.format(where=f" ({prompts.images_phrase(frames)})" if frames else "",
                                      kind=_plain(o.get("kind")), width=_plain(o.get("width")),
                                      see_through=_plain(o.get("see_through"), spec.SEE_THROUGH_LABELS),
                                      blocking=_plain(o.get("blocking")), state=_state(o.get("state"))))
    return FACTS_HEADER + "\n<<<\n" + "\n".join(lines) + "\n>>>"


def controls_json():
    return {
        "created": CREATED, "protocol": FC.PROTOCOL,
        "memory_controls": {
            "current_photo_only": {
                "what": "no memory: only the current photo k, no notes (review gap 5: benefit of notes = M_note - this)",
                "families": ["M_recall", "M_applyA", "M_applyD"], "rounds": "the item's rounds (as M_note)",
                "context": [{"type": "text", "text": CURRENT_PHOTO_ONLY}, {"type": "text", "text": "Image {k}:"},
                            {"type": "image", "frame": "k"}],
                "compare_with": "M_note and M_blind on the same items and rounds"},
            "notes_only": {
                "what": "the model's own notes (the same notes as M_note) without the current photo",
                "families": ["M_recall", "M_applyA"],
                "excluded": {"M_applyD": "its second surface is shown only in the current view, so without the photo the "
                                         "question has no visible partner"},
                "rounds": "the item's rounds with k >= 2 (at k = 1 there are no notes: that is M_blind)",
                "context": "the final M_note context text verbatim up to and including '>>>' (intro, notes header, notes), "
                           "then this line instead of 'Current view: Image {k}.'; no image",
                "last_line": NOTES_ONLY_LAST_LINE, "m_note_intro": M_NOTE_INTRO,
                "notes_header": {"k = 2": notes_header(2), "k > 2": "Your notes, written by you after each of Images 1 to "
                                                                    "{k_minus_1}:"},
                "builder": "notes_only_from_m_note(m_note_blocks, k)",
                "compare_with": "M_note (the effect of the current photo) and current_photo_only (the 2 x 2 notes x photo)"},
            "invariance": {
                "what": "M_full with the earlier photos (Images 1..k-1) shown out of walking order, each with its own "
                        "'Image j:' label, and the current Image k last; the M_full sentence after the photos is unchanged "
                        "(no text is added). Correct recall should not change (VSI-SUPER critique).",
                "families": ["M_recall", "M_applyA", "M_applyD"],
                "rounds": "the item's rounds with k >= 3 (at least two earlier photos to shuffle)",
                "context": "for j in invariance_order(episode_id, k): 'Image j:' + photo j; then M_full's own sentence "
                           "'You have walked through Images 1 to {k} so far; Image {k} is your current view.'",
                "order": "order = list(range(1, k)); random.Random(f'final-invariance|{episode_id}|{k}').shuffle(order); "
                         "if order is the walking order: order = order[1:] + order[:1]; then k last (one order per walk "
                         "and round, so a walk's requests share their prefix)",
                "compare_with": "M_full on the same items and rounds: accuracy and the share of answers that change"},
            "question_text": "unchanged (the final S2-M question of the item)",
            "builder": "context_blocks(control, episode, k=..., m_note_blocks=...)"},
        "facts_in_text": {
            "what": "S2-A with the correct S2-P and S2-O facts given as text (Prism-style decoupling: misreading the scene "
                    "vs reasoning about sun and rain)",
            "family": "A_exposure (all four scenarios, 3 samples as the main S2-A)",
            "context": "the 12 walk photos as in the main S2-A request, then the facts block, then the unchanged S2-A "
                       "question text",
            "header": FACTS_HEADER, "marker_line": FACTS_MARKER, "opening_line": FACTS_OPENING,
            "layout": "header, '<<<', one marker line per marker (QC-removed markers omitted), the OPENING line, '>>>'; "
                      "{where} = ' (' + images_phrase(opening frames) + ')' when the frames are given",
            "values": {"entry": "final_common.oracle_entry_text(paint_rule(...)) of the FINAL key (never a paint entry; a "
                                "painted wall or ceiling with an unseen substrate reads 'gypsum_board or a plaster entry')",
                       "finish": "the final key's finish, underscores as spaces (as the M_oracle notes)",
                       "reflectance": FC.ORACLE_REFLECTANCE_WORDS, "shelter": spec.SHELTER_LABELS,
                       "opening": "the final S2-O key (kind, width, see_through, blocking, state; not_applicable as 'not "
                                  "applicable'); see-through and state with the S2-O option labels; a state that differs "
                                  "between images (door-state flag) lists every accepted state + ' (it differs between "
                                  "images)'",
                       "unknown": "a not_determinable or missing value reads 'unknown'"},
            "builder": "facts_text(facts)",
            "example": facts_text(_example_facts())},
    }


def _example_facts():
    """A format illustration only (a made-up walk, not a dataset item)."""
    return {"markers": {
        "1": {"ref": FC.paint_rule("ceramic_tile_glazed"), "finish": "glazed", "reflectance": "reflective",
              "shelter": "overhead", "frames": [2, 3], "side": "indoor"},
        "2": {"ref": FC.paint_rule("paint_matte", "no", None, "wall"), "finish": "painted", "reflectance": "non_reflective",
              "shelter": "overhead", "frames": [5], "side": "indoor"},
        "3": {"ref": FC.paint_rule("concrete_pavement"), "finish": "untreated", "reflectance": "non_reflective",
              "shelter": "none", "frames": [8, 9], "side": "exterior"}},
        "opening": {"frames": [6, 7], "kind": "door", "width": "single_door", "see_through": "clear",
                    "blocking": "none", "state": "open"}}


def check_controls():
    errs = []
    from blockmind.level2 import dataset as dataset_mod, prompts
    ds = dataset_mod.load(FC.S2_RING)
    ep = ds["episodes"][sorted(ds["episodes"])[0]]
    m_note = prompts.context_blocks("M_note", ep, k=5, note="my notes")
    m_note[0]["text"] = m_note[0]["text"].replace("Images 1 to 1:", "Image 1:")
    only = context_blocks("notes_only", ep, k=5, m_note_blocks=m_note)
    if not (only[0]["text"].startswith(M_NOTE_INTRO) and "my notes" in only[0]["text"] and "Current view" not in
            only[0]["text"] and len(only) == 1):
        errs.append("notes_only context wrong")
    if notes_header(5) not in m_note[0]["text"]:
        errs.append("notes header differs from the frozen M_note header")
    photo = context_blocks("current_photo_only", ep, k=5)
    if [b["type"] for b in photo] != ["text", "text", "image"] or photo[1]["text"] != "Image 5:":
        errs.append("current_photo_only context wrong")
    inv = context_blocks("invariance", ep, k=6)
    order = [int(b["text"][6:-1]) for b in inv if b["type"] == "text" and b["text"].startswith("Image ") and
             b["text"].endswith(":")]
    full = prompts.context_blocks("M_full", ep, k=6)
    if (sorted(order) != list(range(1, 7)) or order[-1] != 6 or order[:-1] == sorted(order[:-1])
            or order != invariance_order(ep["episode_id"], 6) or inv[-1] != full[-1]
            or len([b for b in inv if b["type"] == "image"]) != 6):
        errs.append("invariance order wrong")
    if invariance_order("y", 3) != [2, 1, 3]:
        errs.append("invariance at k = 3 must swap the two earlier photos")
    changed = dict(_example_facts(), omitted_markers=["3"])
    changed["opening"] = dict(changed["opening"], state=["open", "closed"])
    ct = facts_text(changed)
    if "Marker 3" in ct or "open or closed (it differs between images)" not in ct:
        errs.append("facts text: omitted markers / differing door state not handled")
    ex = facts_text(_example_facts())
    if "paint" in ex.replace("painted", "") or "gypsum_board or a plaster entry" not in ex:
        errs.append("facts text shows a paint entry or misses the plaster-group wording")
    if json.loads(CONTROLS.read_text()) != json.loads(json.dumps(controls_json(), ensure_ascii=False)):
        errs.append("controls.json differs from the code (rebuild)")
    print(f"controls: 3 memory controls + facts_in_text; {len(errs)} problems")
    for e in errs:
        print("  " + e)
    return errs


# ══ alternative marker: checks, text substitution, contact sheets ═════════════════════════════════════════════════════
def marker_text(text):
    """The alternative-marker arm's text change: every whole-word 'red' (the marker colour) becomes 'blue'."""
    return re.sub(MARKER_WORD["pattern"], MARKER_WORD["replacement"], text)


def style_json():
    """Both marker styles in pixels (for the paper and the runners); PIL draws each outline width inward from its radius."""
    import final_render_s1 as L1R
    import final_render_s2 as L2R
    from blockmind.level2 import render

    def bands(rings):
        return [{"radius_px": r, "width_px": w, "rgb": list(c), "band_px": [r - w, r]} for r, w, c in rings]
    white = (255, 255, 255)
    s1_main = ((L1R.RING["inner_radius"] + L1R.RING["ring_width"] + L1R.RING["outline_width"], L1R.RING["outline_width"],
                white), (L1R.RING["inner_radius"] + L1R.RING["ring_width"], L1R.RING["ring_width"], (255, 0, 0)),
               (L1R.RING["inner_radius"], L1R.RING["outline_width"], white))
    r0 = ALT_STYLE["inner_radius"]
    alt = ((r0 + 3 + 2, 2, white), (r0 + 3, 3, BLUE), (r0, 2, white))
    s2_main = tuple((r, w, render.RED if c == (255, 0, 0) else c) for r, w, c in s1_main)
    return {
        "created": CREATED,
        "stage1": {"main": {"rings": bands(s1_main), "source": "scripts/final_render_s1.py RING"},
                   "alt": {"rings": bands(alt)}, "image": "1280 x 1024 PNG, ring centred on the annotated pixel"},
        "stage2_walk_markers": {
            "main": {"rings": bands(s2_main), "leader_line": {"width_px": 3, "rgb": list(render.RED), "from": "ring outer "
                     "edge (radius 16) to the number box corner"},
                     "number_box": {"offset_px": L2R.RING["label_offset_px"], "placement": "up-right of the point, "
                                    "flipped to stay inside the image (render._place)", "fill": "white", "outline":
                                    "2 px marker colour", "digits": "black DejaVuSans-Bold 26 px, 5 px padding"},
                     "source": "scripts/final_render_s2.py ring_render_frame"},
            "alt": {"rings": bands(alt), "leader_line": {"width_px": 3, "rgb": list(BLUE), "from": "ring outer edge "
                    "(radius 22)"}, "number_box": "same position rule and size; outline blue"},
            "opening": {"box": "yellow (255, 215, 0) 4 px rectangle", "label": "OPENING, black DejaVuSans-Bold 24 px on "
                        "yellow, above the box (below if no room)", "callout": "yellow 5 px arrow of 110 px from the image "
                        "centre side, 22 px head, with its own OPENING label", "alt": "unchanged"},
            "image": "1280 x 1024 JPEG quality 92, 4:4:4"},
        "qrs_question_ring": {"main": {"rings": bands(QRS_RING_MAIN)}, "alt": {"rings": bands(QRS_RING_ALT)},
                              "note": "drawn by the question-set builder on the after-crossing frame"},
        "text": {**MARKER_WORD, "examples": ["The red ring marks ... -> The blue ring marks ...",
                                             "Numbered red markers point ... -> Numbered blue markers point ..."]}}


def check_alt_marker(samples=None):
    errs = []
    m1 = json.loads((ALT_S1 / "manifest.json").read_text())
    items = rows(FC.S1_RING / "items.jsonl")
    if set(m1["images"]) != {it["sample_id"] for it in items} or m1["count"] != len(items):
        errs.append("stage 1 manifest does not cover every v6 ring image")
    for it in items:
        rec = m1["images"].get(it["sample_id"])
        if rec and (rec["main_sha256"] != it["image_sha256"] or FC.sha256_file(ALT / rec["path"]) != rec["sha256"]
                    or rec["sha256"] == rec["main_sha256"]):
            errs.append(f"stage 1 {it['sample_id']}: hash mismatch")
    m2 = json.loads((ALT_S2 / "manifest.json").read_text())
    frames_dir = s2_frames_dir()
    if FC.local(m2["source_dataset"]) != frames_dir or (frames_dir != FC.S2_RING and m2.get("frames_episodes_sha256") !=
                                                    FC.sha256_file(frames_dir / "episodes.json")):
        errs.append(f"stage 2 alternative frames were rendered from {m2['source_dataset']}, not the current "
                    f"{frames_dir} (run render-stage2)")
    ring_eps = {e["episode_id"]: e for e in json.loads((FC.S2_RING / "episodes.json").read_text())}
    plan_eps = {e["episode_id"]: e for e in json.loads((frames_dir / "episodes.json").read_text())}
    if set(m2["episodes"]) != set(ring_eps) or m2["count"] != 672:
        errs.append("stage 2 manifest does not cover every walk")
    for eid, frames in m2["episodes"].items():
        plan = {f["index"]: f for f in plan_eps[eid]["frames"]}
        ring = {f["index"]: f for f in ring_eps[eid]["frames"]}
        for f in frames:
            r, q = ring[f["index"]], plan[f["index"]]
            if (f["main_sha256"] != q["sha256"] or f["source_sha256"] != r["source_sha256"]
                    or sorted(m[0] for m in f["markers"]) != q["markers"] or q["markers"] != r["markers"]
                    or (f["opening_box"], f["opening_callout"]) != (q["opening_box"], q["opening_callout"])
                    or FC.sha256_file(ALT / f["path"]) != f["sha256"]
                    or (f["sha256"] == f["main_sha256"]) != (not q["markers"])):
                errs.append(f"stage 2 {eid} frame {f['index']}: mismatch")
    # every whole-word "red" in the final texts names a marker or ring
    samples = samples if samples is not None else all_samples()
    from blockmind.level2 import dataset as dataset_mod
    system = spec.SYSTEM_TEMPLATE.format(catalogue=dataset_mod.load(FC.S2_RING)["catalogue_text"])
    texts = [system, FC.S1_SYSTEM_A, FC.S1_SYSTEM_P] + ["\n".join(b) for v in samples.values() for b in v] + \
            ["Image 7 (with the red ring):"]
    bad = {m.group(0) for t in texts for m in re.finditer(r"\bred\b(?!( ring| marker| markers))\W*\w*", t, re.I)}
    if bad:
        errs.append(f"'red' used outside marker contexts: {sorted(bad)[:5]}")
    if json.loads((ALT / "style.json").read_text()) != json.loads(json.dumps(style_json())):
        errs.append("alt_marker/style.json differs from the code (rebuild)")
    n_red = sum(len(re.findall(r"\bred\b", t, re.I)) for t in texts)
    if any(re.search(r"\bred\b", marker_text(t), re.I) for t in texts):
        errs.append("marker_text left a 'red'")
    print(f"alt marker: {len(m1['images'])} Stage 1 images, {m2['count']} Stage 2 frames verified; 'red' -> 'blue' in "
          f"{n_red} places of the final texts; {len(errs)} problems")
    for e in errs[:20]:
        print("  " + e)
    return errs




# ══ final builds (other agents' outputs), when they exist ═════════════════════════════════════════════════════════════
NOT_VERIFIED = []      # real builders check_final_builds could not run (reported by check, not counted as problems)


def check_final_builds(table, q_items=None):
    """Apply every paraphrase to the REAL final requests where the other agents' builders exist: Stage 1 through
    final_s1.render, Stage 2 through final_s2's request builder (all 56 walks, vision / thinking / memory with
    placeholder notes, and the free-note requests), the question sets on their items.jsonl (the official build, or
    q_items). A builder that cannot be imported is reported as skipped; a paraphrase that does not apply is an error."""
    from collections import Counter
    errs, done = [], []

    def try_all(tid, blocks, where):
        for p in table[tid]["paraphrases"]:
            try:
                new = apply_paraphrase(blocks, p["substitutions"])
            except ValueError as e:
                errs.append(f"{where} {tid} {p['id']}: {e}")
                return
            if protected("\n".join(new if isinstance(new, list) else [new]), TEMPLATES[tid][3]) != \
                    protected("\n".join(blocks if isinstance(blocks, list) else [blocks]), TEMPLATES[tid][3]):
                errs.append(f"{where} {tid} {p['id']}: protected tokens changed")
    try:                                                                   # Stage 1
        import final_s1 as S1
        opts = {"material": list(FC.S1_MATERIALS) + [CT], "reflectance": ["reflective", "non_reflective", CT],
                "thermal_mass": ["low", "medium", "high", CT], "porosity": ["non-porous", "semi-porous", "porous", CT]}
        n = 0
        for fam in ("A", "P"):
            for two in (False, True):
                tid = f"S1-{fam}" + ("2" if two else "")
                system, user, second = S1.render(fam, opts, two, 3)
                for p in table[tid]["paraphrases"]:
                    got = S1.render(fam, opts, two, 3, p["substitutions"])          # its own exactly-once rule
                    want = apply_paraphrase([user] + ([second] if two else []), p["substitutions"])
                    if [got[1]] + ([got[2]] if two else []) != want or got[0] != system:
                        errs.append(f"final_s1 {tid} {p['id']}: render differs from apply_paraphrase")
                    n += 1
        done.append(f"Stage 1 final_s1.render: {n} renders")
    except Exception as e:                       # the other agent's builder is not usable right now: not verified
        done.append(f"Stage 1 NOT VERIFIED (final_s1 error: {type(e).__name__}: {str(e)[:160]})")
        NOT_VERIFIED.append("Stage 1 (final_s1)")
    try:                                                                   # Stage 2
        import final_s2 as S2
        from blockmind.level2 import dataset as dataset_mod
        ds = dataset_mod.load(S2.DATASET)
        items = {r["item_id"]: r for r in ds["items"]}
        n = Counter()
        for vid, phases in (("final", ("vision", "thinking", "memory")), ("final_free", ("memory",))):
            with S2.applied(vid, S2.make_context(vid)):
                _, reqs = S2.variant_requests(vid, sorted(ds["episodes"]), phases, placeholder="placeholder notes")
            for r in reqs:
                if r["family"] == "note":
                    tid = "S2-N" if vid == "final" else "S2-F"
                elif vid == "final_free":
                    continue
                else:
                    tid = s2_template_of(items[r["item_id"]])
                try_all(tid, [b["text"] for b in r["blocks"] if b["type"] == "text"], "final_s2")
                n[tid] += 1
        done.append(f"Stage 2 final_s2 requests: {sum(n.values())} ({len(n)} templates)")
    except Exception as e:                       # the other agent's builder is not usable right now: not verified
        done.append(f"Stage 2 NOT VERIFIED (final_s2 error: {type(e).__name__}: {str(e)[:160]})")
        NOT_VERIFIED.append("Stage 2 (final_s2)")
    path = Path(q_items) if q_items else FC.Q_DATA / "items.jsonl"        # question sets
    if path.exists():
        n = Counter()
        for it in rows(path):
            tid = q_template_of(it["family"], it["item_id"], it["fields"])
            if tid not in table:
                errs.append(f"{it['item_id']}: no template {tid}")
                continue
            try_all(tid, it["text"], "questions")
            n[tid] += 1
        done.append(f"questions {path}: {sum(n.values())} items ({len(n)} templates)")
    else:
        done.append("questions: data/benchmark/questions/items.jsonl not built yet")
        NOT_VERIFIED.append("question sets (no build)")
    errs = list(dict.fromkeys(errs))
    print("final builds:\n  " + "\n  ".join(done) + f"\n  {len(errs)} problems")
    for e in errs[:20]:
        print("  " + e)
    return errs


# ══ build / check / main ══════════════════════════════════════════════════════════════════════════════════════════════


def check(q_items=None):
    samples = all_samples()
    table = json.loads(PARAPHRASES.read_text())
    errs = []
    if table != json.loads(json.dumps(paraphrases_json(), ensure_ascii=False)):
        errs.append("paraphrases.json differs from the code (rebuild)")
    errs += check_paraphrases(table, samples)
    errs += check_formats()
    errs += check_controls()
    errs += check_alt_marker(samples)
    errs += check_final_builds(table, q_items)
    FC.check()
    print(("ALL OK" if not errs else f"{len(errs)} PROBLEMS")
          + (f"; NOT VERIFIED against the real builder: {', '.join(NOT_VERIFIED)}" if NOT_VERIFIED else ""))
    return errs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-paraphrases")
    c = sub.add_parser("check")
    c.add_argument("--questions-items", help="a question-set items.jsonl to verify instead of the official build")
    a = ap.parse_args()
    if a.cmd == "check-paraphrases":
        sys.exit(1 if check_paraphrases() else 0)
    else:
        sys.exit(1 if check(a.questions_items) else 0)


if __name__ == "__main__":
    main()
