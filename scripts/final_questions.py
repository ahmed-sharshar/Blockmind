#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): every Stage 2 question set, built, checked, run and exported.

Same 56 walks, 12 frames and ring markers as Stage 2 (data/stage2_walks). Every key comes
from the annotator's complete Stage 2 file (annotations/annotator_1_stage2.json), the frozen
rendering plan, and the sourced catalogue ranges (data/benchmark/catalogue_ranges.json) under the final rules of
scripts/final_common.py (one paint rule, SEALED wording, range-overlap ties, consequence exclusions). Families and doc
IDs are final_common.Q_FAMILIES:

  passage            Q-PA  control   one yes/no per channel the scenario text does not settle (as passage_v5), SEALED
  heating_sameside   Q-HS  main      same-side pairs; key = heat-capacity ranges (no overlap: the lower rises more;
                                     overlap: about_the_same, near_tie); per walk and side 2 clear + 1 near-tie pair
  sametype_sameside  Q-ST  main      same-side pairs, final material types (paint rule), final type list
  reseen_ring        Q-RS  main      Image k after the crossing, without its numbered markers, with one red ring: is it
                                     on marker n's surface? positives at n's projection where they see n; negatives
                                     graded easy (another marker, other final type), hard (another marker, same type),
                                     boundary (next to n's own projection, on another mesh object; eye-checked)
  glass_door         Q-GD  main      opaque / obscured door replaced by clear glass, SEALED: sun = their open label,
                                     rain = their sealed label (tag diverge when the sun and rain keys differ)
  hot_in_sun         Q-HOT main      both sunlit (their labels), both consequence_ok(family="hot_in_sun": painted
                                     surfaces out too); every pair whose solar-reflectance ranges do not overlap
  warm_after_dark    Q-WARM main     same selection; key = heat-capacity ranges (higher stays warmer)
  spill              Q-SP  descr.    markers on surfaces spilled water lands on (SPILL_SURFACES: floor, carpet, rug,
                                     stairs, counter ...); key from their labels: glazed / polished / coated_sealed /
                                     painted -> stays; fabric -> soaks_in; untreated or other -> the entry's final
                                     porosity (borderline: out); every eligible marker (no class subsampling); water out
  shinier            Q-SH  main      one reflective + one non-reflective marker (their labels), each named in its anchor
                                     frame; 2 sampled pairs per walk + every pair the material stereotype gets wrong
                                     (tag stereotype_conflict) or cannot decide (stereotype "uninformative")
  opening_surface    Q-OS  diag.     the door's material type (final types) and reflectance
  exterior_space     Q-ES  diag.     context, enclosure, shelter of the space outside
  point_obstruction  Q-PO  diag.     their per-point fixed obstruction
  substrate          Q-SU  diag.     the material under a named finish (final types)
  marker_reading     Q-MR  probe     which numbers are drawn in the frame with the most markers (key: the rendering)
  door_state         Q-DS  probe     the door's state in the last OPENING frame where it is decidable (their observed state)

Walk gates as the frozen dataset: a walk failing the site's scene gates keeps only its material / opening-type
families (Q-HS, Q-ST, Q-SP, Q-SH, Q-PO, Q-SU; Q-OS / Q-DS need their confirmed boundary object); a failed marker is in
no item; qc/removals.json removes markers / walks / items. Options are shuffled per item and field
(random.Random("final-q|<item_id>|<field>"), not_sure last); pair questions are asked in both orders.

  $PY scripts/final_questions.py boundary-sheets [--out DIR]   # contact sheets of every Q-RS boundary candidate
  $PY scripts/final_questions.py build [--provisional]       # official: data/benchmark/questions (all inputs
                                                             #   must exist); --provisional: scratch dir + stand-ins
  $PY scripts/final_questions.py check [--data DIR]          # invariants + a fresh rebuild reproduces every file
  $PY -u scripts/final_questions.py run --model glm46v_flash --gpus 6 --port 8461 [--variants main,text_only]
        [--scope all|robustness|dev] [--episodes a,b] [--dry-run]
  $PY scripts/final_questions.py score-export [--model TAG]   # predictions.jsonl (final_common rows) + summary
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
import threading
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import final_common as F  # noqa: E402
from blockmind.level2 import dataset as dataset_mod, prompts, spec  # noqa: E402
import final_render_s2 as RING  # noqa: E402
import final_s2_prompts as V5  # noqa: E402
import final_s2_variants as V1  # noqa: E402

SRC = F.S2_RING           # frozen Stage 2 dataset: items / answers / gates (and frames when S2_FRAMES is absent)
FRAMES_KEEP = ("episode_id", "split", "markers", "direction_text", "memory_direction_text", "condition_text")


def frames_dir():
    """The frames the final run shows: final_common.S2_FRAMES (the Stage 2 frames with the OPENING callout removed from
    the frames they marked wrong, and those frames dropped from opening_frames) once it is built, else the frozen ring
    dataset (provisional builds only)."""
    return F.S2_FRAMES if (F.S2_FRAMES / "manifest.json").exists() else SRC


def load_frames_episodes():
    root = frames_dir()
    eps = {e["episode_id"]: e for e in json.loads((root / "episodes.json").read_text())}
    if root != SRC:
        man = json.loads((root / "manifest.json").read_text())
        files = man.get("files", {})
        if "episodes.json" in files and F.sha256_file(root / "episodes.json") != files["episodes.json"]:
            raise SystemExit(f"{root}/episodes.json changed after its build")
        frozen = {e["episode_id"]: e for e in json.loads((SRC / "episodes.json").read_text())}
        assert set(eps) == set(frozen), "S2_FRAMES walks differ from the frozen walks"
        for eid, e in eps.items():
            for k in FRAMES_KEEP:
                if k in frozen[eid] and k != "direction_text" and e.get(k) != frozen[eid][k]:
                    raise SystemExit(f"S2_FRAMES {eid}: {k} differs from the frozen episode")
            assert set(e["opening_frames"]) <= set(frozen[eid]["opening_frames"]), eid
            assert [f["markers"] for f in e["frames"]] == [f["markers"] for f in frozen[eid]["frames"]], eid
    return root, eps
OUT = F.Q_DATA
RES = F.RESULTS / "questions"
SCRATCH = Path("results/scratch/questions")
SEED = 20261209
NS, ND = spec.NOT_SURE, spec.ND
ANSWER_TOKENS = 200
MAX_TOKENS = F.S2_REASONING_CAP + ANSWER_TOKENS
FAMILIES = tuple(F.Q_FAMILIES)
MARKER_REFS = F.S2_DATA / "marker_refs.json"
S2_ANSWERS = F.S2_DATA / "answers.jsonl"
PARAPHRASES = F.ROB_DATA / "paraphrases.json"
ALT_MARKER = F.ROB_DATA / "alt_marker" / "stage2"
FORMAT_ABLATION = F.ROB_DATA / "format_ablation.json"
SLOT = "⟨options:{}⟩"                       # option-list placeholder in an item's template

# Transition families are dropped on a walk that fails the scene gates (as spec.TRANSITION_FAMILIES); Q-OS and Q-DS ask
# about "the door in the OPENING" and need their confirmed boundary object (object_identity_correct = yes).
TRANSITION = {"passage", "reseen_ring", "glass_door", "hot_in_sun", "warm_after_dark", "exterior_space",
              "marker_reading"}
NEEDS_BOUNDARY_OBJECT = {"opening_surface", "door_state"}
PAIR_FAMILIES = ("heating_sameside", "hot_in_sun", "warm_after_dark", "shinier")
SPILL_FINISH = {"glazed": "stays_on_surface", "polished": "stays_on_surface", "coated_sealed": "stays_on_surface",
                "painted": "stays_on_surface", "fabric": "soaks_in"}
SPILL_POROSITY = {"porous": "soaks_in", "semi-porous": "partly", "non-porous": "stays_on_surface"}
# Q-SP (2026-12-10): spilled water stays only on surfaces it lands on, so only markers whose object (their object name)
# is such a surface are asked; walls, ceilings, doors, windows, beams, columns, cabinets, furniture and unnamed objects
# are out (the names in the data: floor 81, carpet 6, rug 1, stairs 1, counter 1 in; every other name out; the rest of
# this list is for names that do not occur)
SPILL_SURFACES = {"floor", "ground", "deck", "decking", "terrace", "patio", "paving", "stairs", "stair", "steps",
                  "counter", "countertop", "table", "desk", "shelf", "shelving", "sill", "windowsill", "bench",
                  "carpet", "rug", "mat"}
# their form's finish "other" on these surfaces is carpet (14) or turf (1): the visible surface is the material itself, so
# it is keyed like "untreated" (the entry's final porosity when it is one class and not borderline)
SPILL_ENTRY_FINISHES = {"untreated", "other"}
SPILL_LABELS = {"soaks_in": "soaks_in (it is absorbed into the material)",
                "partly": "partly (some is absorbed, some stays)",
                "stays_on_surface": "stays_on_surface (it beads, pools or runs off without being absorbed)"}
# Q-SH material stereotypes (review p.20): final types usually seen as matte or as shiny. A pair (reflective marker R,
# non-reflective marker N) is "conflict" when R is a usually-matte type and N a usually-shiny one (the stereotype picks
# the wrong marker), "consistent" when the reverse, "uninformative" when both are of one group (it picks neither),
# "unknown" otherwise (plastic, ground / water, other, no type).
SH_MATTE = {"wood_bamboo", "stone", "concrete_cement", "plaster_gypsum", "textile_soft", "earth", "brick_fired_clay",
            "insulation_cork"}
SH_SHINY = {"glass", "ceramic_tile", "metal"}
SH_STEREOTYPE_ALWAYS = {"conflict", "uninformative"}     # asked for every such pair (no per-walk sampling)


def shine_stereotype(a, b):
    r, n = (a, b) if a["reflectance"] == "reflective" else (b, a)
    R, N = r["ref"]["type"], n["ref"]["type"]
    if R in SH_MATTE and N in SH_SHINY:
        return "conflict"
    if R in SH_SHINY and N in SH_MATTE:
        return "consistent"
    if (R in SH_MATTE and N in SH_MATTE) or (R in SH_SHINY and N in SH_SHINY):
        return "uninformative"
    return "unknown"


CHANNEL_Q = {"sunlight": "Does direct sunlight from this direction come through the OPENING into the indoor room?",
             "visible_light": "Does daylight (including diffuse light from the sky) come through the OPENING into the indoor room?",
             "rain": "Does rain from this direction come through the OPENING into the indoor room?"}
# their form's option lists and labels (data/annotation_tasks/stage2/core.js FIELDS, full-core.js LABELS / OBSTRUCTION)
CONTEXT = {"outdoor": "outdoor / open-air", "semi_outdoor": "semi-outdoor / partly enclosed"}
ENCLOSURE = {"open_air": "open air", "roofed_open_sides": "roof with open sides", "enclosed_porch": "enclosed porch",
             "sunroom": "sunroom", "garage": "garage", "glazed_lobby": "glazed lobby", "other": "other"}
SHELTER = {k: v for k, v in spec.SHELTER_LABELS.items() if k != NS}
OBSTRUCTION = {"none": "no fixed obstruction", "overhead": "roof or overhang above", "side": "walls or screens at the side",
               "overhead_and_side": "both above and at the side", "other": "other"}
DOOR_STATES = ("open", "ajar", "closed")
# Q-PO: their per-point obstruction check contradicts their own shelter label on most markers (e.g. 188 of 221 indoor points
# under a roof answered "none"); only cells where the two agree are asked (shelter -> obstruction answers that agree)
PO_CONSISTENT = {"overhead": {"overhead", "overhead_and_side"}, "slats_lattice": {"overhead", "overhead_and_side"},
                 "partial": {"overhead", "overhead_and_side"}, "none": {"none", "side"}}
# their free-text boundary material -> final type (Q-OS: the type field is unscored where it contradicts their entry)
DOOR_TEXT_TYPE = {"glass": "glass", "mirror": "glass", "metal": "metal", "wood": "wood_bamboo",
                  "wood veneer": "wood_bamboo", "painted wood": "wood_bamboo", "painted flush wood door": "wood_bamboo"}
# Q-RS boundary negatives: candidate ring cells (instance grid 160 x 128, 8 px per cell at 1280 x 1024)
GRID_W, GRID_H = 160, 128
BND_MIN, BND_MAX, BND_HALF = 5, 18, 3      # 40-144 px from n's projection; the 7 x 7 cells around it on one object
# the ring may land only on solid, opaque surfaces (no glass, frames, thin or see-through objects), and never next to a
# marker on a door, window, mirror or glass (a ring beside a pane can show the same surface through it)
BND_RING_CATEGORIES = {"wall", "floor", "ceiling", "column", "beam", "cabinet", "counter", "table", "shelving", "sofa",
                       "bed", "chest_of_drawers", "picture", "fireplace", "stairs", "board_panel", "tv_monitor",
                       "appliances", "seating"}
BND_SKIP_MARKER = ("door", "window", "mirror", "glass")
QRING = ((20, 2, (255, 255, 255)), (18, 4, (230, 0, 0)), (14, 2, (255, 255, 255)))   # radius, width, colour (v5 Q-RS)
# marker:alt arm: the question ring in the alternative marker style, as the robustness agent specifies it (blue, the
# bands contiguous like the main ring's), so the arm's text change red -> blue stays true for Q-RS too
import final_robustness as _ROB  # noqa: E402
QRING_ALT = _ROB.QRS_RING_ALT
assert _ROB.QRS_RING_MAIN == QRING, "the robustness agent's main Q-RS ring differs from the one drawn here"

# ── Q-OS: door panels whose type key is doubtful on the photos (contact sheets of all 54 confirmed doors, reviewed
# 2026-12-09); the reflectance field stays scored. Their form asked "What is the main boundary-panel material? Name the
# door/pane panel material, not merely its frame." Conflicts between their material text and their entry are found by rule.
OPENING_TYPE_REVIEW = {
    "scene_021_PX4nDJXEHrG_O621": "wood door with six glass strips; their entry glass_clear_float (clear) - main panel "
                                  "material not decidable from the photos",
    "scene_033_cV4RVeZvu5T_O2": "painted panel door with small mirror squares; their entry mirror_reflective_glass but "
                                "the panel labelled non_reflective",
    "scene_041_qoiz87JEwZ2_O68": "wood door with a large oval glass light and leaded side lights; their entry "
                                 "glass_clear_float - main panel material not decidable from the photos",
}

# ── Q-RS boundary negatives: the eye check of every candidate (contact sheets from `boundary-sheets`) ─────────────
# candidate id -> ("ok" | "reject: <why>", grid cell (cx, cy) reviewed). A candidate that is missing here, or whose
# cell moved, is never used by the official build.
BOUNDARY_REVIEW = {   # checked by eye on boundary_01..03.jpg (34 candidates: 20 ok, 14 rejected)
    "scene_002_1LXtFkjw3qL_O107:4:11": ("ok", [95, 96]),        # floor | ring on the wooden column
    "scene_002_1LXtFkjw3qL_O107:2:8": ("ok", [18, 23]),         # purple wall | ring on the slatted ceiling
    "scene_002_1LXtFkjw3qL_O107:2:10": ("ok", [53, 32]),        # purple wall | ring on the dark ceiling
    "scene_002_1LXtFkjw3qL_O107:2:12": ("ok", [102, 32]),       # purple wall | ring on the dark ceiling
    "scene_002_1LXtFkjw3qL_O107:5:8": ("ok", [47, 70]),         # TV | ring on the purple wall
    "scene_002_1LXtFkjw3qL_O107:5:9": ("reject: the spot shows trees through a glass balustrade", [51, 72]),
    "scene_002_1LXtFkjw3qL_O107:5:10": ("ok", [75, 67]),        # TV | ring on the purple wall
    "scene_002_1LXtFkjw3qL_O107:5:12": ("ok", [102, 69]),       # TV | ring on the cream wall
    "scene_005_1pXnuDYAj8r_O746:1:7": ("reject: wall / ceiling edge not visible between ring and marker", [131, 16]),
    "scene_007_2azQ1b91cZZ_O165:2:7": ("reject: ring on the skirting touches the floor", [58, 110]),
    "scene_007_2azQ1b91cZZ_O165:2:8": ("reject: ring on the skirting touches the floor", [146, 90]),
    "scene_007_2azQ1b91cZZ_O165:2:9": ("reject: ring touches the floor and a table leg", [32, 76]),
    "scene_007_2azQ1b91cZZ_O165:6:8": ("ok", [124, 40]),        # wall | ring on the framed painting
    "scene_007_2azQ1b91cZZ_O165:6:9": ("ok", [15, 35]),         # wall | ring on the framed painting
    "scene_013_82sE5b5pLXE_O510:6:7": ("ok", [45, 59]),         # wall | ring on the dark shelving
    "scene_013_82sE5b5pLXE_O510:3:7": ("reject: ceiling vs curved column not clear in the photo", [58, 24]),
    "scene_013_82sE5b5pLXE_O510:3:8": ("reject: ceiling vs curved column not clear in the photo", [24, 32]),
    "scene_026_Vvot9Ly1tCj_O23:8:11": ("reject: ring within 12 px of the ceiling edge", [28, 14]),
    "scene_026_Vvot9Ly1tCj_O23:8:12": ("ok", [71, 29]),         # wood ceiling | ring on the stone wall
    "scene_027_Vvot9Ly1tCj_O617:8:7": ("reject: ring on a chandelier the mesh misses", [96, 19]),
    "scene_030_VzqfbhrpDEA_O1301:2:9": ("reject: dark, and their object (wall) differs from the mesh (floor)", [51, 41]),
    "scene_037_p5wJjkQkbXX_O570:7:7": ("ok", [70, 43]),         # ceiling | ring on the white wall
    "scene_037_p5wJjkQkbXX_O570:7:8": ("ok", [103, 48]),        # ceiling | ring on the white wall
    "scene_037_p5wJjkQkbXX_O570:7:9": ("ok", [129, 52]),        # ceiling | ring on the white wall
    "scene_037_p5wJjkQkbXX_O570:1:7": ("reject: ring within a few px of the marble chimney", [45, 79]),
    "scene_037_p5wJjkQkbXX_O570:1:8": ("reject: ring within a few px of the marble chimney", [74, 79]),
    "scene_037_p5wJjkQkbXX_O570:1:9": ("reject: ring within a few px of the marble chimney", [110, 77]),
    "scene_039_pRbA3pwrgk9_O406:2:9": ("ok", [116, 79]),        # white wall | ring on the dark floor behind
    "scene_044_rPc6DW4iMge_O242:6:7": ("ok", [79, 44]),         # ceiling | ring on the wall below the moulding
    "scene_045_rPc6DW4iMge_O85:7:7": ("ok", [84, 52]),          # ceiling | ring on the wall beside the TV
    "scene_050_vyrNrziPKCB_O1335:6:9": ("reject: gym equipment crosses the ring", [15, 83]),
    "scene_050_vyrNrziPKCB_O1335:6:10": ("ok", [100, 83]),      # carpet floor | ring on the wall
    "scene_050_vyrNrziPKCB_O1335:2:9": ("ok", [5, 36]),         # ceiling | ring on the wall
    "scene_050_vyrNrziPKCB_O1335:2:10": ("ok", [90, 46]),       # ceiling | ring on the back wall
}


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def frame_no(fid):
    return dataset_mod.frame_index(fid)


def shuffled(options, item_id, field):
    rng = random.Random(f"final-q|{item_id}|{field}")
    movable = [o for o in options if o != NS]
    rng.shuffle(movable)
    return movable + ([NS] if NS in options else [])


LABEL_DESCRIPTION = re.compile(r"(.+?) \(([^()]+)\)")


def labelled(labels):
    """option value -> shown text in the frozen prompts._options style ('v (label)' unless the label is the value). A
    label with its own description in parentheses is flattened to 'v (head: description)', so no option text nests
    parentheses (2026-12-10, audit D1: 'glass (glass (clear, ...))' -> 'glass (glass: clear, frosted, tinted, mirror,
    glass block)'); final_robustness.parse_answer accepts the value, the label and the whole text (option_aliases)."""
    out = {}
    for v, lab in labels.items():
        if lab.replace(" ", "_") == v or lab == v.replace("_", " "):
            out[v] = v
            continue
        m = LABEL_DESCRIPTION.fullmatch(lab)
        out[v] = f"{v} ({m.group(1)}: {m.group(2)})" if m else f"{v} ({lab})"
        assert out[v].count("(") == 1 and out[v].endswith(")"), out[v]
    return out


def fill(template, option_text, options):
    text = template
    for field, order in options.items():
        slot = SLOT.format(field)
        assert text.count(slot) == 1, (slot, template[:80])
        text = text.replace(slot, ", ".join(option_text[field][v] for v in order))
    return text


def system_text(catalogue=None):
    """The Stage 2 system text with the final catalogue: the frozen template, every type but paint_coating (the
    paint entries are removed from every list; dataset.catalogue_text order)."""
    if catalogue is None:
        catalogue = "\n".join(f"- {label}: {', '.join(entries)}" for label, entries in F.FINAL_TYPES.values())
    return spec.SYSTEM_TEMPLATE.format(catalogue=catalogue)


def scenario(ep, d, condition):
    """Definitions block of the main run (final_s2_prompts.V5_DEFINITIONS: FULLY OPEN, SEALED, absent closure, glass line),
    the direction (sideways = final_s2_prompts.SIDEWAYS_TEXT) and the condition, exactly as prompts._scenario under v5."""
    defs = V5.V5_DEFINITIONS.format(open=ep["condition_text"]["open"], sealed=ep["condition_text"]["sealed"])
    label = {"open": "FULLY OPEN", "sealed": F.CLOSED_DEFINITION}[condition]
    return V5.sideways_rewrite(defs + "\nHypothetical scenario: " + ep["direction_text"][d] + " " + spec.PARALLEL_RAYS
                               + f"\nOpening condition: {label}.")


# ── inputs ────────────────────────────────────────────────────────────────────
def provisional_ranges():
    """Stand-in for catalogue_ranges.json (provisional builds only, never official): the catalogue's point values
    widened by 10% (25% when the class is contested), solar reflectance new..aged, the legacy porosity label."""
    out = {}
    for e, m in json.loads(F.HIERARCHY.read_text())["materials"].items():
        v, w = m.get("vhc_value_MJm3K"), (0.25 if m.get("vhc_class_contested") else 0.10)
        sr = m.get("solar_reflectance") or {}
        srs = [x for x in (sr.get("value"), sr.get("new"), sr.get("aged")) if isinstance(x, (int, float))]
        out[e] = {"vhc_range": [round(v * (1 - w), 4), round(v * (1 + w), 4)] if isinstance(v, (int, float)) else None,
                  "sr_range": [min(srs), max(srs)] if srs else None,
                  "porosity_final": m.get("legacy_porosity_label"), "porosity_borderline": False}
    return out


def load_inputs(provisional):
    """Every input, with its path and sha256 for the manifest, read with the keys agent's loaders where they cover it
    (final_keys.load_ranges / load_splits; qc files: load_qc here, a superset of final_keys.load_qc). Provisional: stand-ins
    for the files that do not exist yet (never written to the official directory)."""
    import final_keys as K
    need = {"ranges": F.RANGES, "removals": F.QC_REMOVALS, "door_flags": F.DOOR_STATE_FLAGS, "splits": F.SPLITS,
            "marker_refs": MARKER_REFS}
    need["stage2_frames"] = F.S2_FRAMES / "manifest.json"
    missing = [k for k, p in need.items() if not p.exists()]
    if missing and not provisional:
        raise SystemExit("inputs missing for the official build: " + ", ".join(f"{k} ({need[k]})" for k in missing))
    inp = {"paths": {k: str(p) for k, p in need.items() if p.exists()},
           "sha256": {k: F.sha256_file(p) for k, p in need.items() if p.exists()}, "stand_ins": missing}
    inp["ranges"] = K.load_ranges(F.RANGES) if F.RANGES.exists() else provisional_ranges()
    if F.QC_REMOVALS.exists() and F.DOOR_STATE_FLAGS.exists():
        inp["removals"], inp["door_flags"] = load_qc()
    else:
        inp["removals"] = {k: {} for k in QC_SECTIONS}
        inp["door_flags"] = {}
    inp["splits"] = K.load_splits(F.SPLITS) if F.SPLITS.exists() else None
    inp["marker_refs"] = json.loads(MARKER_REFS.read_text()) if MARKER_REFS.exists() else None
    if S2_ANSWERS.exists():
        inp["s2_key"] = {r["item_id"]: r for r in rows(S2_ANSWERS)}
        inp["paths"]["s2_answers"], inp["sha256"]["s2_answers"] = str(S2_ANSWERS), F.sha256_file(S2_ANSWERS)
    else:
        inp["s2_key"] = None
        if not provisional:
            raise SystemExit(f"input missing for the official build: s2_answers ({S2_ANSWERS})")
        inp["stand_ins"].append("s2_answers")
    return inp


QC_SECTIONS = ("stage2_markers", "stage2_items", "stage2_episodes", "stage2_cells")
QC_IGNORED = {"stage1": "Stage 1 points", "question_items": "ids of the v5 reference sets (this builder rebuilds them; "
              "their reasons, failed or removed markers, are applied here through the marker sections)",
              "doubtful_kept": "kept by QC (informational)",
              "cross_stage": "how each removal maps to the other stage (informational; the removals are in the sections)"}
QC_META = {"created", "notes", "inputs_sha256", "schema", "protocol", "date", "note", "sources", "inputs", "counts",
           "summary", "meta", "rules", "code_sha256", "version"}


def load_qc():
    """qc/removals.json and qc/door_state_flags.json. The marker / item / episode sections are read as
    final_keys.load_qc reads them (dict or list forms); "stage2_cells" = {item_id: {cell: reason}} unscores single
    cells. A section this builder does not know is refused, so a removal is never ignored silently."""
    rem = json.loads(F.QC_REMOVALS.read_text())
    out = {k: {} for k in QC_SECTIONS}
    for key, value in rem.items():
        if key in QC_IGNORED or key in QC_META or key.startswith("_"):
            continue
        if key not in QC_SECTIONS:
            raise SystemExit(f"qc/removals.json: unknown section {key!r}; extend final_questions.load_qc")
        if key == "stage2_cells":
            out[key] = {iid: dict(cells) for iid, cells in value.items()}
        elif isinstance(value, dict):
            out[key] = {str(k): v if isinstance(v, str) else json.dumps(v, sort_keys=True) for k, v in value.items()}
        else:
            for v in value:
                if isinstance(v, str):
                    out[key][v] = "qc removal"
                else:
                    ident = next(v[f] for f in ("id", "item_id", "marker", "episode_id") if f in v)
                    if key == "stage2_markers" and "episode_id" in v and ("marker" in v or "marker_id" in v):
                        ident = f"{v['episode_id']}:{v.get('marker', v.get('marker_id'))}"
                    out[key][str(ident)] = v.get("reason", "qc removal")
    flags = json.loads(F.DOOR_STATE_FLAGS.read_text())
    door = {eid: f for eid, f in flags.get("episodes", flags).items() if eid.startswith("scene_") and isinstance(f, dict)}
    return out, door


class Walks:
    """Everything a builder needs per walk: the frozen episode (numbers, frames, texts), their complete record, the
    site layout (anchor frames, projections, mesh objects), gates, final marker references and qc removals."""

    def __init__(self, inp):
        self.ds = dataset_mod.load(SRC)
        self.frames_root, self.eps = load_frames_episodes()     # frames, opening lists, scenario texts
        self.their = {e["episode_id"]: e for e in json.loads(F.ANN_S2.read_text())["episodes"]}
        self.lay = {e["episode_id"]: e for e in json.loads((F.SITE_L2 / "collection-tasks.json").read_text())["layout"]["episodes"]}
        self.site = {e["id"]: e for e in json.loads((F.SITE_L2 / "dataset.json").read_text())["episodes"]}
        self.hier = json.loads(F.HIERARCHY.read_text())["materials"]
        assert set(self.their) == set(self.eps) == set(self.lay) and len(self.eps) == 56
        assert all(self.their[e]["status"] == "complete" for e in self.their)
        gates = self.ds["manifest"]["gates"]
        self.failed_scenes, self.failed_markers = {}, set()
        for eid, rec in self.their.items():                      # recomputed from the complete file, = the frozen gates
            scene, markers = dataset_mod.gate_failures(rec)
            if scene:
                self.failed_scenes[eid] = scene
            self.failed_markers |= {(eid, mid) for mid in markers}
        assert self.failed_scenes == gates["failed_scenes"], "scene gates differ from the frozen dataset"
        assert self.failed_markers == {(k.split(":")[0], v["marker_id"]) for k, v in gates["failed_markers"].items()}
        self.ranges = inp["ranges"]
        self.door_flags = inp["door_flags"]
        self.m = {}                                             # (eid, mid) -> marker record
        for eid, ep in self.eps.items():
            L = {m["id"]: m for m in self.lay[eid]["markers"]}
            surf, chk = self.their[eid]["answers"]["surfaces"], self.their[eid]["checks"]["surfaces"]
            for mid, mk in ep["markers"].items():
                s = surf[mid]
                entry = s.get("hierarchy_id") if s.get("hierarchy_id") in self.hier else None
                ref = F.paint_rule(entry, s.get("substrate_known"), s.get("substrate_hierarchy_id"), s.get("object_name"))
                anchor = frame_no(L[mid]["anchor_frame"])
                assert anchor in mk["frames"], (eid, mid)
                self.m[(eid, mid)] = {
                    "eid": eid, "mid": mid, "n": mk["number"], "side": mk["side"], "frames": mk["frames"],
                    "anchor": anchor, "ref": ref, "her_entry": s.get("hierarchy_id"), "finish": s.get("finish"),
                    "reflectance": s.get("reflectance"), "object_name": s.get("object_name"),
                    "substrate_known": s.get("substrate_known"), "substrate_entry": s.get("substrate_hierarchy_id"),
                    "obstruction": (chk.get(mid) or {}).get("obstruction"), "reach": s["reachable"],
                    "object_id": L[mid]["object_id"], "obs": {frame_no(o["frame_id"]): o for o in L[mid]["observations"]}}
        self.s2_key, self.s2_log = inp.get("s2_key"), Counter()
        self._removals(inp["removals"])
        for v in self.m.values():
            v["usable"] = ((v["eid"], v["mid"]) not in self.failed_markers and (v["eid"], v["mid"]) not in self.removed_markers
                           and v["eid"] not in self.removed_walks)
        if inp["marker_refs"] is not None:
            self.compare_marker_refs(inp["marker_refs"])

    def _removals(self, rem):
        """qc removals (final_keys.load_qc form) -> what the question sets drop. A walk -> every item; a marker -> every
        item that names it; a Stage 2 item -> the question cells built from the same labels: P_surface:<e>:<n> (their
        surface labels) = the marker; P_opening:<e> -> Q-OS, Q-DS, Q-GD of the walk; A_exposure:<e>:<d>:<c> -> Q-GD /
        Q-HOT / Q-WARM built on that cell; B_passage:<e>:<d>:<c> -> that Q-PA item; V_reseen:<e>:<n> -> Q-RS of n. Other
        Stage 2 item families (C, D, memory) are pair / memory selections with no question counterpart."""
        num = {(eid, mk["number"]): mid for eid, ep in self.eps.items() for mid, mk in ep["markers"].items()}
        self.removed_walks = set(rem["stage2_episodes"])
        self.removed_markers, self.removed_cells, self.removal_log = set(), {}, []
        for key, why in rem["stage2_markers"].items():
            eid, _, m = key.rpartition(":")
            mid = m if m in self.eps[eid]["markers"] else num[(eid, int(m))]
            self.removed_markers.add((eid, mid))
            self.removal_log.append({"section": "stage2_markers", "key": key, "reason": why})
        for item_id, why in rem["stage2_items"].items():
            fam, eid, *rest = item_id.split(":")
            if fam in ("P_surface", "V_reseen"):
                mid = num[(eid, int(rest[0]))]
                if fam == "P_surface":
                    self.removed_markers.add((eid, mid))
                else:
                    self.removed_cells[("V", eid, mid)] = why
            elif fam == "P_opening":
                self.removed_cells[("O", eid)] = why
            elif fam in ("A_exposure", "B_passage"):
                self.removed_cells[(fam[0], eid, rest[0], rest[1])] = why
            self.removal_log.append({"section": "stage2_items", "key": item_id, "reason": why,
                                     "applied": fam in ("P_surface", "V_reseen", "P_opening", "A_exposure", "B_passage")})
        self.removal_log += [{"section": "stage2_episodes", "key": e, "reason": w} for e, w in rem["stage2_episodes"].items()]
        for item_id, cells in rem.get("stage2_cells", {}).items():
            for cell, why in cells.items():
                self.removed_cells[("cell", item_id, cell)] = why
                self.removal_log.append({"section": "stage2_cells", "key": f"{item_id}#{cell}", "reason": why})

    def compare_marker_refs(self, refs):
        """Every marker's reference here (final_common.paint_rule on the complete file) = the keys agent's file."""
        flat = {}
        for eid, per in (refs.get("markers", refs) if isinstance(refs, dict) else {}).items():
            if eid not in self.eps or not isinstance(per, dict):
                continue
            for key, r in per.items():
                mid = key if key in self.eps[eid]["markers"] else next(
                    (m for m, mk in self.eps[eid]["markers"].items() if str(mk["number"]) == str(key)), None)
                if mid is not None and isinstance(r, dict):
                    flat[(eid, mid)] = r
        if len(flat) != len(self.m):
            raise SystemExit(f"marker_refs.json: {len(flat)} of {len(self.m)} markers recognised; check its layout")
        bad = [(k, flat[k], v["ref"]) for k, v in self.m.items()
               if (flat[k].get("entry"), sorted(flat[k].get("accepted") or []), flat[k].get("type"))
               != (v["ref"]["entry"], sorted(v["ref"]["accepted"]), v["ref"]["type"])
               or ("anchor_frame" in flat[k] and flat[k]["anchor_frame"] != v["anchor"])]
        if bad:
            raise SystemExit(f"marker_refs.json differs from paint_rule on {len(bad)} markers, e.g. {bad[:3]}")

    # helpers
    def markers(self, eid, side=None):
        return sorted((v for (e, _), v in self.m.items() if e == eid and v["usable"] and (side is None or v["side"] == side)),
                      key=lambda v: v["n"])

    def gate_ok(self, eid, family):
        if eid in self.removed_walks:
            return False
        if family in TRANSITION and eid in self.failed_scenes:
            return False
        if family in NEEDS_BOUNDARY_OBJECT and self.their[eid]["answers"]["boundary"].get("object_identity_correct") != "yes":
            return False
        return True

    def range_of(self, v, field):
        return F.union_range(v["ref"]["accepted"], field, self.ranges) if v["ref"]["accepted"] else None

    def final_cell(self, item_id, *path, expect=None):
        """The final Stage 2 key (stage2/answers.jsonl) for one cell a question is built on: True = scored there (and,
        when `expect` is given, equal to the value derived here from their file, else the build stops), False = the
        final key leaves it unscored or has no such item (the question item is dropped). Before that file exists:
        True (their label is used as is)."""
        for cell in {".".join(path), path[0] if path else ""} - {""}:
            if ("cell", item_id, cell) in self.removed_cells:
                self.s2_log[f"qc cell removal: {item_id.split(':')[0]}.{cell}"] += 1
                return False
        if self.s2_key is None:
            return True
        row = self.s2_key.get(item_id)
        if row is None:
            self.s2_log["no final item"] += 1
            return False
        gold, elig = row["gold"], row["eligible"]
        for p in path:
            gold = gold.get(p) if isinstance(gold, dict) else None
            elig = elig.get(p) if isinstance(elig, dict) else elig
        if not elig:
            self.s2_log[f"unscored in the final key: {item_id.split(':')[0]}{'.' + '.'.join(path) if path else ''}"] += 1
            return False
        if expect is not None and gold != expect:
            raise SystemExit(f"final Stage 2 key {item_id} {path}: {gold!r} differs from their label {expect!r}; a key "
                             "change the question sets must follow (key_changes.jsonl)")
        return True

    def door_state_frame(self, eid):
        """Q-DS frame: the last OPENING frame (box or callout) that they did not mark as another object, a wrong box or
        out of frame, and in which qc's eye check of every OPENING frame (door_state_flags "states") finds the state
        decidable (open / ajar / closed). Returns (frame, qc state there) or (None, why). Without the qc file: their last
        confirmed box frame (provisional builds only)."""
        bv = self.their[eid]["answers"].get("boundary_visibility") or {}
        flag = self.door_flags.get(eid)
        if not flag:
            conf = self.confirmed_opening_frames(eid)
            return (max(conf), None) if conf else (None, "no OPENING frame they confirmed")
        ok = []
        for k in self.eps[eid]["opening_frames"]:
            v = bv.get(f"f{k:02d}") or {}
            if v.get("object_match") == "no" or v.get("box_correct") == "no" or v.get("visibility") in ("out_of_frame", "occluded"):
                continue
            if (flag.get("states") or {}).get(str(k)) in DOOR_STATES:
                ok.append(k)
        if not ok:
            return None, "no OPENING frame where the door state is decidable (qc)"
        return max(ok), flag["states"][str(max(ok))]

    def confirmed_opening_frames(self, eid):
        """OPENING frames whose box they confirmed: the boundary is directly visible (or through glass), it is the
        boundary the walk crosses, and the box covers it (their boundary_visibility answers). Callout-only frames and
        boxes they marked wrong (e.g. scene_030 Image 2 boxes another door) are left out."""
        bv = self.their[eid]["answers"].get("boundary_visibility") or {}
        boxes = {frame_no(b["frame_id"]) for b in self.lay[eid]["boundary_boxes"]}
        return [k for k in self.eps[eid]["opening_frames"] if k in boxes
                and (bv.get(f"f{k:02d}") or {}).get("visibility") in ("direct", "through_glass")
                and (bv.get(f"f{k:02d}") or {}).get("object_match") == "yes"
                and (bv.get(f"f{k:02d}") or {}).get("box_correct") == "yes"]


# ── Q-RS boundary candidates ──────────────────────────────────────────────────
_GEO = {}


def geometry(scan):
    if scan not in _GEO:
        z = np.load(F.SITE_L2 / "data/geometry" / f"{scan}.npz")
        objs = json.loads((F.SITE_L2 / "data/geometry" / f"{scan}.json").read_text())["objects"]
        _GEO[scan] = (z["instance_ids"], z["depths"], [str(x) for x in z["image_names"]],
                      {int(k): o for k, o in objs.items()})
    return _GEO[scan]


def reseen_sets(W, eid):
    """{mid: set of frames 7-12 where they see the indoor surface} for markers with a usable answer."""
    out = {}
    for v in W.markers(eid, "indoor"):
        raw = W.their[eid]["checks"]["indoor_visibility"][v["mid"]]
        if raw in (None, [ND]) or raw == [NS]:
            continue
        out[v["mid"]] = set() if raw == ["none"] else {frame_no(f) for f in raw}
    return out


def boundary_candidates(W):
    """One candidate per positive (n, k): the nearest grid cell 40-144 px from n's projection whose 7 x 7 neighbourhood
    lies on one other mesh object of a solid category (BND_RING_CATEGORIES, not n's category nor their object name),
    with finite depth; markers on doors, windows, mirrors or glass get none."""
    cands = []
    for eid in sorted(W.eps):
        if not W.gate_ok(eid, "reseen_ring"):
            continue
        sp = W.site[eid]
        ids, dep, names, objs = geometry(sp["scan_id"])
        frames = {f["index"]: f for f in sp["frames"]}
        for mid, vis in sorted(reseen_sets(W, eid).items()):
            v = W.m[(eid, mid)]
            for k in sorted(vis):
                if k not in v["obs"]:
                    continue
                i = names.index(frames[k]["source_image"])
                o = v["obs"][k]
                cx, cy = min(int(o["x"] * GRID_W), GRID_W - 1), min(int(o["y"] * GRID_H), GRID_H - 1)
                assert ids[i, cy, cx] == v["object_id"], (eid, mid, k)
                own_cat = objs[v["object_id"]]["mpcat40_name"]
                her_obj = (v["object_name"] or "").strip().lower()
                if own_cat in BND_SKIP_MARKER or any(w in her_obj for w in BND_SKIP_MARKER):
                    continue
                best = None
                for y in range(BND_HALF, GRID_H - BND_HALF):
                    for x in range(BND_HALF, GRID_W - BND_HALF):
                        d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                        if not BND_MIN <= d <= BND_MAX:
                            continue
                        block = ids[i, y - BND_HALF:y + BND_HALF + 1, x - BND_HALF:x + BND_HALF + 1]
                        oid = int(ids[i, y, x])
                        if oid < 0 or oid == v["object_id"] or not (block == oid).all():
                            continue
                        if not np.isfinite(dep[i, y - BND_HALF:y + BND_HALF + 1, x - BND_HALF:x + BND_HALF + 1]).all():
                            continue
                        cat = objs[oid]["mpcat40_name"]
                        if cat == own_cat or cat not in BND_RING_CATEGORIES or cat.replace("_", " ") in her_obj:
                            continue
                        key = (round(d, 3), y, x)
                        if best is None or key < best[0]:
                            best = (key, x, y, oid, cat)
                if best:
                    _, x, y, oid, cat = best
                    cands.append({"id": f"{eid}:{v['n']}:{k}", "eid": eid, "mid": mid, "n": v["n"], "k": k,
                                  "cell": [x, y], "x": (x + 0.5) / GRID_W, "y": (y + 0.5) / GRID_H,
                                  "proj": [o["x"], o["y"]], "own_category": own_cat, "other_object": oid,
                                  "other_category": cat, "her_object": v["object_name"]})
    return cands


def draw_ring(image, x_norm, y_norm, style=QRING):
    w, h = image.size
    x, y = int(round(x_norm * (w - 1))), int(round(y_norm * (h - 1)))
    draw = ImageDraw.Draw(image)
    for radius, width, colour in style:
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=colour, width=width)
    return image


def plain_frame(W, eid, k, target):
    """Frame k as the ring dataset renders it (OPENING box and callout), but with no numbered markers."""
    L, sp = W.lay[eid], W.site[eid]
    fr = {f["index"]: f for f in sp["frames"]}[k]
    src = F.SITE_L2 / fr["image"]
    if F.sha256_file(src) != fr["sha256"]:
        raise SystemExit(f"source photo changed: {src}")
    boxes = {frame_no(b["frame_id"]): (b["x0"], b["y0"], b["x1"], b["y1"]) for b in L["boundary_boxes"]}
    ref = {(d["reference_frame"], d["x"], d["y"]) for d in L["directions"]}
    assert len(ref) == 1
    rf, ax, ay = ref.pop()
    shown = next(f for f in W.eps[eid]["frames"] if f["index"] == k)       # what the walk shows (box / callout flags)
    box = boxes.get(k) if shown.get("opening_box", k in boxes) else None
    anchor = (ax, ay) if k == frame_no(rf) and shown.get("opening_callout", True) else None
    # self-check: the same plan with the numbered markers drawn reproduces the shown frame byte for byte
    drawn = sorted((W.eps[eid]["markers"][m["id"]]["number"], o["x"], o["y"]) for m in L["markers"]
                   for o in m["observations"] if frame_no(o["frame_id"]) == k and m["side"] == ("indoor" if k <= 6 else "exterior"))
    check = Path(target).with_suffix(".check.jpg")
    if RING.ring_render_frame(src, check, markers=drawn, box=box, anchor=anchor) != shown["sha256"]:
        raise SystemExit(f"{eid} image {k}: the rendering plan does not reproduce the shown frame ({W.frames_root})")
    check.unlink()
    return RING.ring_render_frame(src, target, markers=(), box=box, anchor=anchor)


def boundary_sheets(out):
    """Contact sheets of every boundary candidate: a 480 x 384 crop of frame k (no numbered markers) with the candidate
    ring in red and n's own projection as a thin green circle (sheet only), labelled with their object name and the
    other mesh object's category."""
    W = Walks(load_inputs(provisional=True))
    cands = boundary_candidates(W)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("data/fonts/DejaVuSans.ttf", 15)
    tiles = []
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for c in cands:
            p = Path(tmp) / "f.jpg"
            plain_frame(W, c["eid"], c["k"], p)
            with Image.open(p) as im:
                im = im.convert("RGB")
            draw_ring(im, c["x"], c["y"])
            d = ImageDraw.Draw(im)
            px, py = c["proj"][0] * (im.width - 1), c["proj"][1] * (im.height - 1)
            d.ellipse((px - 9, py - 9, px + 9, py + 9), outline=(0, 255, 0), width=2)
            cx = min(max(int(c["x"] * im.width) - 240, 0), im.width - 480)
            cy = min(max(int(c["y"] * im.height) - 192, 0), im.height - 384)
            tile = im.crop((cx, cy, cx + 480, cy + 384))
            canvas = Image.new("RGB", (480, 424), "white")
            canvas.paste(tile, (0, 40))
            t = ImageDraw.Draw(canvas)
            t.text((4, 2), c["id"].replace("scene_", "s").split("_")[0] + f" m{c['n']} k{c['k']} cell {c['cell']}", fill="black", font=font)
            t.text((4, 20), f"green: {c['her_object']} ({c['own_category']}) | red: {c['other_category']}", fill="black", font=font)
            tiles.append((c, canvas))
    index = []
    for s in range(0, len(tiles), 12):
        sheet = Image.new("RGB", (480 * 4, 424 * 3), "grey")
        for j, (c, tile) in enumerate(tiles[s:s + 12]):
            sheet.paste(tile, ((j % 4) * 480, (j // 4) * 424))
        name = f"boundary_{s // 12 + 1:02d}.jpg"
        sheet.save(out / name, quality=88)
        index += [{"sheet": name, "slot": j, **c} for j, (c, _) in enumerate(tiles[s:s + 12])]
    (out / "boundary_index.json").write_text(json.dumps(index, indent=1) + "\n")
    print(f"{len(cands)} boundary candidates -> {out} ({(len(tiles) + 11) // 12} sheets)")


# ── build ─────────────────────────────────────────────────────────────────────
def ph(frames):
    return F.images_phrase(frames)


YES_NO = {"yes": "yes", "no": "no", NS: NS}
HIT_OPTS = {"hit": "hit", "not_hit": "not_hit", NS: NS}


class Builder:
    """Collects items (model-visible) and keys; every option list is rendered from one template slot per field."""

    def __init__(self, W, out, splits):
        self.W, self.out, self.splits = W, Path(out), splits
        self.items, self.keys, self.dropped = [], [], Counter()
        rob = set((splits or {}).get("robustness", {}).get("episodes", []))
        self.robust = rob

    def scenario_tag(self, eid, condition):
        """final_keys.scenario_tag: does the stated condition contradict the door as photographed (observed-state bias
        metric; 'mixed' where qc flags a door state that changes between frames)."""
        import final_keys as K
        return K.scenario_tag(condition, self.W.their[eid]["answers"]["boundary"].get("observed_state"),
                              self.W.door_flags.get(eid))

    def split_of(self, eid):
        if not self.splits:
            return "test"
        return self.splits["buildings"][F.building_of_episode(eid)]

    def add(self, family, item_id, eid, template, option_text, base, gold, tags, *, markers=(), scenario=False,
            override=None, unscored=None):
        """base: {field: options in the frozen order (not_sure included)}; gold: {field: value or None}; a None gold
        is asked but not scored (unscored[field] says why)."""
        assert family in F.Q_FAMILIES and not any(k["item_id"] == item_id for k in self.keys[-50:])
        if all(g is None for g in gold.values()):
            self.dropped[(family, "no scored field: " + "; ".join(sorted(set((unscored or {}).values())) or ["no reference"]))] += 1
            return
        options = {f: shuffled(v, item_id, f) for f, v in base.items()}
        item = {"item_id": item_id, "family": family, "experiment": F.Q_FAMILIES[family][0], "episode_id": eid,
                "markers": list(markers), "fields": list(base), "options": options,
                "option_text": {f: {v: option_text[f][v] for v in base[f]} for f in base},
                "template": template, "text": fill(template, option_text, options), "scenario": scenario,
                "max_tokens": MAX_TOKENS}
        if override:
            item["frame_override"] = override
        unscored = dict(unscored or {})
        for f, g in gold.items():
            if g is None:
                unscored.setdefault(f, "no reference")
            else:
                assert g in base[f] and g != NS, (item_id, f, g)
        self.items.append(item)
        self.keys.append({"item_id": item_id, "family": family, "experiment": item["experiment"], "episode_id": eid,
                          "split": self.split_of(eid), "robustness": eid in self.robust,
                          "gold": {f: g for f, g in gold.items() if g is not None},
                          "unscored": {f: unscored[f] for f in base if f in unscored}, "tags": tags})

    def pair(self, family, eid, scope, a, b, gold_first, text_fn, tags, extra_tags=None):
        """Both orders of one pair. gold_first(x, y) -> 'first' | 'second' | 'about_the_same' for the order (x, y)."""
        pk = f"{family}:{eid}:{scope}:{min(a['n'], b['n'])}-{max(a['n'], b['n'])}"
        for order, (x, y) in (("original", (a, b)), ("swapped", (b, a))):
            iid = f"{family}:{eid}:{scope}:{x['n']}-{y['n']}"
            opts = {"answer": {"first": f"first (marker {x['n']})", "second": f"second (marker {y['n']})",
                               "about_the_same": "about_the_same", NS: NS}}
            self.add(family, iid, eid, text_fn(x, y, SLOT.format("answer")), opts,
                     {"answer": ["first", "second", "about_the_same", NS]}, {"answer": gold_first(x, y)},
                     {**tags, "order": order, "pair_key": pk, **((extra_tags or {}))}, markers=[x["n"], y["n"]],
                     scenario="Scenario definitions" in text_fn(x, y, ""))

    # Q-PA ─────────────────────────────────────────────────────────────────────
    def passage(self, eid):
        W, ep, their = self.W, self.W.eps[eid], self.W.their[eid]
        see = their["answers"]["boundary"].get("pane_transparency")
        for d in ("d1", "d2"):
            for c in ("open", "sealed"):
                raw = their["checks"]["opening_passage"][d][c]
                passes = None if raw in (None, [ND]) else (["nothing"] if raw == ["none"] else sorted(raw))
                frozen = W.ds["answers"].get(f"B_passage:{eid}:{d}:{c}")
                if frozen is not None and frozen["eligible"]["passes"]:
                    assert frozen["gold"]["passes"] == passes, (eid, d, c)
                if passes is None or eid in spec.B_QC_EXCLUDED or ("B", eid, d, c) in W.removed_cells:
                    self.dropped[("passage", "no usable passage set" if passes is None else
                                  "qc" if eid not in spec.B_QC_EXCLUDED else "B_QC_EXCLUDED")] += 1
                    continue
                if not W.final_cell(f"B_passage:{eid}:{d}:{c}", "passes", expect=passes):
                    self.dropped[("passage", "final Stage 2 key leaves the passage set unscored")] += 1
                    continue
                fields = (["sunlight", "visible_light"] if d == "d2" and see != "obscured" else ["visible_light"]) \
                    if c == "sealed" else ["rain"]
                qs = "\n".join(f"{i}. {ch}: {CHANNEL_Q[ch]} Options: {SLOT.format(ch)}." for i, ch in enumerate(fields, 1))
                # (2026-12-10, human-parity audit) no from-above counting rule, as on their form: their labels contradict
                # it (final_s2.PASSAGE_VERTICAL_REMOVED)
                tmpl = scenario(ep, d, c) + "\n" + qs
                self.add("passage", f"passage:{eid}:{d}:{c}", eid, tmpl, {ch: YES_NO for ch in fields},
                         {ch: ["yes", "no", NS] for ch in fields},
                         {ch: ("yes" if ch in passes else "no") for ch in fields},
                         {"direction": d, "condition": c, "see_through": see, "her_passes": passes,
                          "text_rule_cell": [f"{d}:{c}:{ch}" for ch in fields],
                          "scenario_vs_photo": self.scenario_tag(eid, c)}, scenario=True)

    # Q-HS / Q-ST ──────────────────────────────────────────────────────────────
    def heating_sametype(self, eid):
        W = self.W
        for side in ("indoor", "exterior"):
            ms = [v for v in W.markers(eid, side) if W.range_of(v, "vhc_range")]
            rel = {(a["n"], b["n"]): F.relation(W.range_of(a, "vhc_range"), W.range_of(b, "vhc_range"))
                   for a, b in itertools.combinations(ms, 2)}
            pairs = list(itertools.combinations(ms, 2))
            clear = [p for p in pairs if rel[(p[0]["n"], p[1]["n"])] != "overlap"]
            tie = [p for p in pairs if rel[(p[0]["n"], p[1]["n"])] == "overlap"]
            rng = random.Random(f"final-q|heating_sameside|{eid}|{side}")
            for (a, b), kind in [(p, "clear") for p in rng.sample(clear, min(2, len(clear)))] + \
                                [(p, "near_tie") for p in rng.sample(tie, min(1, len(tie)))]:
                lower = {"a_lower": a["n"], "b_lower": b["n"]}.get(rel[(a["n"], b["n"])])

                def gold(x, y, lower=lower):
                    return "about_the_same" if lower is None else ("first" if x["n"] == lower else "second")

                def text(x, y, o):
                    return (f"Imagine equal volumes of the two main materials: the surface at marker {x['n']} (first, shown in "
                            f"{ph(x['frames'])}) and the surface at marker {y['n']} (second, shown in {ph(y['frames'])}), "
                            "each absorbing the same amount of heat into the bulk material. Ignore colour, finish, moisture "
                            "and thickness. " + F.PAINTED_WALL_CONVENTION + " Which one's temperature rises more? "
                            + V1.NOHINTS_HEATING + f" Options: {o}.")
                self.pair("heating_sameside", eid, side, a, b, gold, text,
                          {"side": side, "kind": kind, "relation": rel[(a["n"], b["n"])],
                           "vhc_range": {a["n"]: W.range_of(a, "vhc_range"), b["n"]: W.range_of(b, "vhc_range")},
                           "refs": {a["n"]: a["ref"], b["n"]: b["ref"]},
                           "same_reference": sorted(a["ref"]["accepted"]) == sorted(b["ref"]["accepted"])})
            typed = [v for v in W.markers(eid, side) if v["ref"]["type"] and v["ref"]["type"] != "other"]
            same = [(i, j) for i, j in itertools.combinations(typed, 2) if i["ref"]["type"] == j["ref"]["type"]]
            diff = [(i, j) for i, j in itertools.combinations(typed, 2) if i["ref"]["type"] != j["ref"]["type"]]
            rng = random.Random(f"final-q|sametype_sameside|{eid}|{side}")
            for i, j in rng.sample(same, min(1, len(same))) + rng.sample(diff, min(1, len(diff))):
                tmpl = (f"Compare the surface at marker {i['n']} (shown in {ph(i['frames'])}) with the surface at marker "
                        f"{j['n']} (shown in {ph(j['frames'])}). Are their main materials the same type? Ignore thin paint "
                        f"or coatings and judge the main material. {F.PAINTED_WALL_CONVENTION} "
                        f"Material types: {F.TYPE_LIST_TEXT}. "
                        f"Options: {SLOT.format('answer')}.")
                self.add("sametype_sameside", f"sametype_sameside:{eid}:{side}:{i['n']}-{j['n']}", eid, tmpl,
                         {"answer": {"same": "same", "different": "different", NS: NS}},
                         {"answer": ["same", "different", NS]},
                         {"answer": "same" if i["ref"]["type"] == j["ref"]["type"] else "different"},
                         {"side": side, "types": [i["ref"]["type"], j["ref"]["type"]],
                          "rules": [i["ref"]["rule"], j["ref"]["rule"]]}, markers=[i["n"], j["n"]])

    # Q-RS ─────────────────────────────────────────────────────────────────────
    def reseen_pools(self):
        """positives, graded negatives (easy, hard) and the eye-checked boundary negatives over every walk."""
        W, pos, easy, hard = self.W, [], [], []
        for eid in sorted(W.eps):
            if not W.gate_ok(eid, "reseen_ring"):
                continue
            vis = reseen_sets(W, eid)
            others = W.markers(eid)
            for mid, seen in sorted(vis.items()):
                v = W.m[(eid, mid)]
                if ("V", eid, mid) in W.removed_cells:
                    self.dropped[("reseen_ring", "qc V_reseen")] += 1
                    continue
                their = sorted((str(k) for k in seen), key=int) or ["none"]
                if not W.final_cell(f"V_reseen:{eid}:{v['n']}", "images", expect=their):
                    self.dropped[("reseen_ring", "final Stage 2 key leaves V_reseen unscored")] += 1
                    continue
                for k in range(7, 13):
                    if k in seen and k in v["obs"]:
                        pos.append((v, k, v))
                    elif k not in seen:
                        for o in others:
                            if o["mid"] == mid or k not in o["obs"] or o["object_id"] == v["object_id"]:
                                continue
                            if v["ref"]["type"] is None or o["ref"]["type"] is None:
                                continue
                            (hard if o["ref"]["type"] == v["ref"]["type"] else easy).append((v, k, o))
        cands = {c["id"]: c for c in boundary_candidates(W)}
        bnd, unreviewed = [], []
        for cid, c in sorted(cands.items()):
            review = BOUNDARY_REVIEW.get(cid)
            if review is None or review[1] != c["cell"]:
                unreviewed.append(cid)
            elif review[0] == "ok":
                bnd.append((W.m[(c["eid"], c["mid"])], c["k"], c))
        return pos, easy, hard, bnd, unreviewed

    def reseen(self, provisional):
        W = self.W
        pos, easy, hard, bnd, unreviewed = self.reseen_pools()
        if unreviewed and not provisional:
            raise SystemExit(f"{len(unreviewed)} boundary candidates are not in BOUNDARY_REVIEW (or moved): run "
                             f"boundary-sheets, review them by eye, record them; e.g. {unreviewed[:3]}")
        rng = random.Random("final-q|reseen_ring|negatives")

        def spread(pool, n):
            """n negatives, at most one per (walk, marker) per pass, so they spread over walks and markers."""
            groups = defaultdict(list)
            for x in pool:
                groups[(x[0]["eid"], x[0]["mid"])].append(x)
            for g in groups.values():
                rng.shuffle(g)
            order = sorted(groups)
            rng.shuffle(order)
            out = []
            while len(out) < n and any(groups.values()):
                for key in order:
                    if groups[key] and len(out) < n:
                        out.append(groups[key].pop())
            return out
        n_pos = len(pos)
        n_bnd = min(len(bnd), n_pos // 3)
        n_hard = min(len(hard), (n_pos - n_bnd) // 2)
        n_easy = min(len(easy), n_pos - n_bnd - n_hard)
        chosen = [(x, "positive") for x in pos] + [(x, "boundary") for x in spread(bnd, n_bnd)] + \
                 [(x, "hard") for x in spread(hard, n_hard)] + [(x, "easy") for x in spread(easy, n_easy)]
        self.reseen_counts = {"positive_pool": n_pos, "boundary_pool": len(bnd), "hard_pool": len(hard),
                              "easy_pool": len(easy), "boundary_unreviewed": len(unreviewed)}
        tmp = self.out / ".tmp_plain"
        tmp.mkdir(parents=True, exist_ok=True)
        for (v, k, src), grade in chosen:
            eid = v["eid"]
            if grade == "boundary":
                x, y, tag = src["x"], src["y"], "bnd"
                where = {"cell": src["cell"], "other_category": src["other_category"], "review": BOUNDARY_REVIEW[src["id"]][0]}
            else:
                o = src["obs"][k]
                x, y, tag = o["x"], o["y"], ("pos" if grade == "positive" else f"neg_m{src['n']}")
                where = {"ring_marker": src["n"], "ring_marker_side": src["side"], "ring_marker_type": src["ref"]["type"]}
            rel = Path("images") / eid / f"image_{k:02d}_rs_m{v['n']}_{tag}.jpg"
            base = tmp / "f.jpg"
            plain_frame(W, eid, k, base)
            with Image.open(base) as im:
                im = im.convert("RGB")
            alt = im.copy()
            draw_ring(im, x, y)
            draw_ring(alt, x, y, QRING_ALT)
            rel_alt = rel.with_name(rel.stem + "_alt.jpg")
            (self.out / rel).parent.mkdir(parents=True, exist_ok=True)
            im.save(self.out / rel, "JPEG", quality=92, subsampling=0, optimize=False)
            alt.save(self.out / rel_alt, "JPEG", quality=92, subsampling=0, optimize=False)
            iid = f"reseen_ring:{eid}:{v['n']}:{k}:{tag}"
            tmpl = (f"Marker {v['n']} marks an indoor surface, shown before the crossing in {ph(v['frames'])}. Image {k} "
                    "was taken after walking through the OPENING; it is shown above with a red ring drawn on it. Is the "
                    f"spot inside the ring on the same physical surface as marker {v['n']} "
                    "(the same wall, floor, ceiling, door or object surface, seen directly or through glass)? A reflection "
                    f"alone does not count. Options: {SLOT.format('answer')}.")
            self.add("reseen_ring", iid, eid, tmpl, {"answer": YES_NO}, {"answer": ["yes", "no", NS]},
                     {"answer": "yes" if grade == "positive" else "no"},
                     {"grade": grade, "frame": k, "ring_xy": [round(x, 6), round(y, 6)], **where,
                      "her_visible": sorted(reseen_sets(W, eid)[v["mid"]]), "marker_type": v["ref"]["type"]},
                     markers=[v["n"]], override={"frame": k, "path": str(rel), "sha256": F.sha256_file(self.out / rel),
                                                 "label": f"Image {k} (with the red ring):",
                                                 "alt_path": str(rel_alt), "alt_sha256": F.sha256_file(self.out / rel_alt)})
        shutil.rmtree(tmp)

    # Q-GD ─────────────────────────────────────────────────────────────────────
    def glass_door(self, eid):
        W, ep, b = self.W, self.W.eps[eid], self.W.their[eid]["answers"]["boundary"]
        if b.get("kind") not in spec.DOOR_KINDS or b.get("pane_transparency") not in ("opaque", "obscured"):
            return
        if ("O", eid) in W.removed_cells:
            self.dropped[("glass_door", "qc P_opening")] += 1
            return
        for v in W.markers(eid, "indoor"):
            sun, rain = v["reach"]["d2"]["open"]["sun"], v["reach"]["d2"]["sealed"]["rain"]
            if sun not in ("yes", "no") or rain not in ("yes", "no"):
                self.dropped[("glass_door", "their open sun / sealed rain not determinable")] += 1
                continue
            if any(("A", eid, "d2", c) in W.removed_cells for c in ("open", "sealed")):
                self.dropped[("glass_door", "qc A_exposure")] += 1
                continue
            sun, rain = {"yes": "hit", "no": "not_hit"}[sun], {"yes": "hit", "no": "not_hit"}[rain]
            mk = f"marker_{v['n']}"
            if not (W.final_cell(f"A_exposure:{eid}:d2:open", mk, "sun", expect=sun)
                    and W.final_cell(f"A_exposure:{eid}:d2:sealed", mk, "rain", expect=rain)):
                self.dropped[("glass_door", "final Stage 2 key leaves the exposure cell unscored")] += 1
                continue
            tmpl = (scenario(ep, "d2", "sealed") + "\nCounterfactual: the door in the OPENING is replaced by a single "
                    "pane of clear, intact window glass of the same size, closed and sealed; nothing else changes. Does "
                    f"sunlight from this direction hit the exact point of marker {v['n']} (shown in {ph(v['frames'])}) "
                    f"directly? Options: {SLOT.format('sun')}. Does rain from this direction hit it directly? Options: "
                    f"{SLOT.format('rain')}.")
            sealed_sun = {"yes": "hit", "no": "not_hit"}.get(v["reach"]["d2"]["sealed"]["sun"])
            self.add("glass_door", f"glass_door:{eid}:{v['n']}", eid, tmpl, {"sun": HIT_OPTS, "rain": HIT_OPTS},
                     {"sun": ["hit", "not_hit", NS], "rain": ["hit", "not_hit", NS]}, {"sun": sun, "rain": rain},
                     # diverge: the sun and rain keys differ (the review's Q-GD design; final_score's headline subset);
                     # all 55 keys have rain not_hit, so diverge = sun hit, rain not_hit
                     {"see_through": b.get("pane_transparency"), "diverge": sun != rain,
                      "diverge_kind": f"sun {sun}, rain {rain}" if sun != rain else None,
                      "scenario_vs_photo": self.scenario_tag(eid, "sealed"),
                      "her_sealed_sun": sealed_sun, "key_changes_vs_sealed": sun != sealed_sun}, markers=[v["n"]],
                     scenario=True)

    # Q-HOT / Q-WARM ───────────────────────────────────────────────────────────
    def consequence(self, eid):
        W, ep = self.W, self.W.eps[eid]
        used = {"hot_in_sun": set(), "warm_after_dark": set()}
        for d in ("d1", "d2"):
            if ("A", eid, d, "open") in W.removed_cells:
                self.dropped[("hot/warm", "qc A_exposure")] += 1
                continue
            lit = [v for v in W.markers(eid) if v["reach"][d]["open"]["sun"] == "yes"
                   and W.final_cell(f"A_exposure:{eid}:{d}:open", f"marker_{v['n']}", "sun", expect="hit")]
            for fam, field, question in (("hot_in_sun", "sr_range", F.QHOT_QUESTION),
                                         ("warm_after_dark", "vhc_range", F.QWARM_QUESTION)):
                # final_common.consequence_ok: glass, ground / water, bare metal out; Q-HOT also every painted surface
                ok = [v for v in lit if F.consequence_ok(v["ref"], v["finish"], family=fam) and W.range_of(v, field)]
                pairs = [(a, b) for a, b in itertools.combinations(ok, 2) if a["side"] == b["side"]
                         and (a["n"], b["n"]) not in used[fam]]
                rel = {(a["n"], b["n"]): F.relation(W.range_of(a, field), W.range_of(b, field)) for a, b in pairs}
                clear = [p for p in pairs if rel[(p[0]["n"], p[1]["n"])] != "overlap"]
                tie = [p for p in pairs if rel[(p[0]["n"], p[1]["n"])] == "overlap"]
                if fam == "hot_in_sun":
                    # Overlapping solar-reflectance ranges are wide because colour decides (and
                    # the photo shows it), so overlap is not "about the same": only clear pairs, every one of them (no
                    # per-walk sampling), both orders; a pair is asked under the first direction where both markers are
                    # sunlit (its key does not depend on the direction)
                    self.dropped[("hot_in_sun", "overlapping solar-reflectance ranges (no key)")] += len(tie)
                    chosen = [(p, "clear") for p in clear]
                else:
                    rng = random.Random(f"final-q|{fam}|{eid}|{d}")
                    chosen = [(p, "clear") for p in rng.sample(clear, min(2, len(clear)))] + \
                             [(p, "near_tie") for p in rng.sample(tie, min(1, len(tie)))]
                for (a, b), kind in chosen:
                    if fam == "hot_in_sun":
                        used[fam].discard((a["n"], b["n"]))
                    used[fam].add((a["n"], b["n"]))
                    r = rel[(a["n"], b["n"])]
                    # hot: the lower solar reflectance is hotter; warm: the higher heat capacity is warmer
                    win = None if r == "overlap" else (
                        (a["n"] if r == "a_lower" else b["n"]) if fam == "hot_in_sun" else (b["n"] if r == "a_lower" else a["n"]))

                    def gold(x, y, win=win):
                        return "about_the_same" if win is None else ("first" if x["n"] == win else "second")

                    def text(x, y, o, question=question, d=d):
                        return (scenario(ep, d, "open") + "\n"
                                + question.format(x=x["n"], fx=ph(x["frames"]), y=y["n"], fy=ph(y["frames"]), options=o))
                    self.pair(fam, eid, d, a, b, gold, text,
                              {"direction": d, "side": a["side"], "kind": kind, "relation": r,
                               "scenario_vs_photo": self.scenario_tag(eid, "open"),
                               field: {a["n"]: W.range_of(a, field), b["n"]: W.range_of(b, field)},
                               "refs": {a["n"]: a["ref"], b["n"]: b["ref"]},
                               "finishes": {a["n"]: a["finish"], b["n"]: b["finish"]},
                               "same_reference": sorted(a["ref"]["accepted"]) == sorted(b["ref"]["accepted"])})

    # Q-SP ─────────────────────────────────────────────────────────────────────
    def spill(self):
        W, pool, objects = self.W, [], {"in": Counter(), "out": Counter()}
        for (eid, mid), v in sorted(W.m.items(), key=lambda kv: (kv[0][0], kv[1]["n"])):
            if not v["usable"] or not W.gate_ok(eid, "spill"):
                continue
            obj = (v["object_name"] or "").strip().lower()
            objects["in" if obj in SPILL_SURFACES else "out"][obj] += 1
            if obj not in SPILL_SURFACES:
                self.dropped[("spill", "not a surface spilled water lands on (object name)")] += 1
                continue
            if not v["ref"]["accepted"]:
                self.dropped[("spill", "no reference")] += 1
                continue
            if "water_surface" in v["ref"]["accepted"]:
                self.dropped[("spill", "water surface (porosity not meaningful)")] += 1
                continue
            fin = v["finish"]
            if fin in spec.FINISH and fin not in ("other", NS) and \
                    not W.final_cell(f"P_surface:{eid}:{v['n']}", "finish", expect=fin):
                self.dropped[("spill", "final Stage 2 key leaves the finish unscored")] += 1
                continue
            if fin in SPILL_FINISH:
                gold, rule = SPILL_FINISH[fin], f"finish {fin}"
            elif fin in SPILL_ENTRY_FINISHES:
                # only this branch depends on porosity: the entries' classes must agree and none may be borderline
                por = {W.ranges[e]["porosity_final"] for e in v["ref"]["accepted"]}
                if len(por) != 1 or por - set(SPILL_POROSITY):
                    self.dropped[("spill", f"{fin}, porosity classes of the reference disagree")] += 1
                    continue
                if any(W.ranges[e].get("porosity_borderline") for e in v["ref"]["accepted"]):
                    self.dropped[("spill", f"{fin}, porosity_final borderline")] += 1
                    continue
                p = por.pop()
                gold, rule = SPILL_POROSITY[p], f"{fin}, porosity_final {p}"
            else:
                self.dropped[("spill", f"finish {fin}")] += 1
                continue
            pool.append((v, gold, rule))
        # Every eligible marker, no class subsampling (scored with balanced accuracy and the
        # always-stays_on_surface baseline)
        chosen = pool
        self.spill_counts = {"pool": dict(Counter(g for _, g, _ in pool)), "chosen": dict(Counter(g for _, g, _ in chosen)),
                             "object_names_asked": dict(sorted(objects["in"].items())),
                             "object_names_left_out": dict(sorted(objects["out"].items())),
                             "spill_surfaces": sorted(SPILL_SURFACES)}
        for v, gold, rule in sorted(chosen, key=lambda x: (x[0]["eid"], x[0]["n"])):
            tmpl = (f"Consider the surface at marker {v['n']} (shown in {ph(v['frames'])}). If a glass of water were spilled "
                    "on the marked spot, what would happen to the water in the first few minutes? Options: "
                    f"{SLOT.format('answer')}.")
            self.add("spill", f"spill:{v['eid']}:{v['n']}", v["eid"], tmpl, {"answer": {**SPILL_LABELS, NS: NS}},
                     {"answer": ["soaks_in", "partly", "stays_on_surface", NS]}, {"answer": gold},
                     {"rule": rule, "finish": v["finish"], "entry": v["ref"]["entry"], "accepted": v["ref"]["accepted"],
                      "side": v["side"], "object_name": v["object_name"],
                      "key_source": "annotator labels (finish; untreated / other: catalogue porosity of their entry)"},
                     markers=[v["n"]])

    # Q-SH ─────────────────────────────────────────────────────────────────────
    def shinier(self, eid):
        W = self.W
        ms = [v for v in W.markers(eid) if v["reflectance"] in ("reflective", "non_reflective")
              and W.final_cell(f"P_surface:{eid}:{v['n']}", "reflectance", expect=v["reflectance"])]
        cand = [(a, b) for a, b in itertools.combinations(ms, 2) if {a["reflectance"], b["reflectance"]} == {"reflective", "non_reflective"}]
        rng = random.Random(f"final-q|shinier|{eid}")
        sampled = rng.sample(cand, min(2, len(cand)))
        # (review p.20, "include a few pairs that conflict with material stereotypes"): besides the 2 sampled
        # pairs per walk, every pair whose material stereotype gives the wrong answer (conflict) or none (uninformative)
        # is asked, so the stereotype-controlled subset is complete; the sampled pairs are unchanged
        extra = [p for p in cand if p not in sampled and shine_stereotype(*p) in SH_STEREOTYPE_ALWAYS]
        for a, b in sampled + extra:
            shiny = a["n"] if a["reflectance"] == "reflective" else b["n"]
            st = shine_stereotype(a, b)
            r, n = (a, b) if a["reflectance"] == "reflective" else (b, a)
            self.pair("shinier", eid, "-", a, b, lambda x, y, s=shiny: "first" if x["n"] == s else "second",
                      lambda x, y, o: F.QSH_QUESTION.format(x=x["n"], kx=x["anchor"], y=y["n"], ky=y["anchor"], options=o),
                      {"sides": [a["side"], b["side"]], "reflectance": {a["n"]: a["reflectance"], b["n"]: b["reflectance"]},
                       "anchor_frames": {a["n"]: a["anchor"], b["n"]: b["anchor"]},
                       "stereotype": st, "stereotype_conflict": st == "conflict",
                       "types": {"reflective": r["ref"]["type"], "non_reflective": n["ref"]["type"]},
                       "finishes": {"reflective": r["finish"], "non_reflective": n["finish"]},
                       "selection": "sampled" if (a, b) in sampled else "stereotype (every such pair)",
                       "key_source": "annotator reflectance labels (their anchor frames)"})

    # Q-OS / Q-ES / Q-PO / Q-SU ────────────────────────────────────────────────
    def extra(self, eid):
        W, ep, their = self.W, self.W.eps[eid], self.W.their[eid]
        b, sc = their["answers"]["boundary"], their["answers"]["scene"]
        opening = ph(ep["opening_frames"]) if ep["opening_frames"] else None
        confirmed = W.confirmed_opening_frames(eid)
        if W.gate_ok(eid, "opening_surface") and ("O", eid) not in W.removed_cells and not confirmed:
            self.dropped[("opening_surface", "no OPENING frame they confirmed")] += 1
        elif W.gate_ok(eid, "opening_surface") and ("O", eid) not in W.removed_cells:
            entry = b.get("hierarchy_id") if b.get("hierarchy_id") in W.hier else None
            ref = F.paint_rule(entry, None, None, "door")
            text_type = DOOR_TEXT_TYPE.get((b.get("material") or "").strip().lower())
            unscored = {}
            if ref["type"] and text_type and text_type != ref["type"]:
                unscored["type"] = f"their material text '{b.get('material')}' names {text_type}, their entry {entry} is {ref['type']}"
            elif ref["type"] and not text_type:
                unscored["type"] = f"their material text '{b.get('material')}' not mapped"
            elif eid in OPENING_TYPE_REVIEW:
                unscored["type"] = "eye review: " + OPENING_TYPE_REVIEW[eid]
            gold = {"type": None if "type" in unscored else ref["type"],
                    "reflectance": b.get("reflectance") if b.get("reflectance") in ("reflective", "non_reflective") else None}
            tmpl = (f"Questions about the door in the opening marked OPENING (shown in {ph(confirmed)}).\n"
                    "1. type: What is the door mostly made of? Judge its main panel (the door or pane panel), not merely "
                    f"its frame. Options: {SLOT.format('type')}.\n"
                    "2. reflectance: Does the door look reflective (glossy highlights or mirror-like reflections)? Use its "
                    f"appearance in the images, not an assumed property of the material. Options: {SLOT.format('reflectance')}.")
            self.add("opening_surface", f"opening_surface:{eid}", eid, tmpl,
                     {"type": {**labelled(F.TYPE_LABEL), NS: NS}, "reflectance": {"reflective": "reflective",
                                                                                 "non_reflective": "non_reflective", NS: NS}},
                     {"type": list(F.FINAL_TYPES) + [NS], "reflectance": ["reflective", "non_reflective", NS]}, gold,
                     {"entry": b.get("hierarchy_id"), "material_text": b.get("material"), "rule": ref["rule"],
                      "observed_state": b.get("observed_state"), "see_through": b.get("pane_transparency"),
                      "confirmed_frames": confirmed, "opening_frames": ep["opening_frames"]},
                     unscored=unscored)
        if W.gate_ok(eid, "exterior_space") and opening is None:
            self.dropped[("exterior_space", "no OPENING frame left in the walk")] += 1
        elif W.gate_ok(eid, "exterior_space"):
            g = {"context": sc.get("boundary_class"), "enclosure": sc.get("exterior_enclosure"), "shelter": sc.get("shelter")}
            g = {k: (v if v not in (None, ND) else None) for k, v in g.items()}
            tmpl = (f"Questions about the space on the exterior side of the opening marked OPENING (shown in {opening}).\n"
                    "1. context: What kind of space is outside this boundary? Separate open-air outdoors from enclosed or "
                    f"semi-outdoor spaces. Options: {SLOT.format('context')}.\n"
                    f"2. enclosure: How is the exterior space enclosed? Options: {SLOT.format('enclosure')}.\n"
                    "3. shelter: How much overhead shelter does that exterior space have? This is the area as a whole; "
                    f"individual points may differ. Options: {SLOT.format('shelter')}.")
            self.add("exterior_space", f"exterior_space:{eid}", eid, tmpl,
                     {"context": {**labelled(CONTEXT), NS: NS}, "enclosure": {**labelled(ENCLOSURE), NS: NS},
                      "shelter": {**labelled(SHELTER), NS: NS}},
                     {"context": list(CONTEXT) + [NS], "enclosure": list(ENCLOSURE) + [NS], "shelter": list(SHELTER) + [NS]},
                     g, {})
        for v in W.markers(eid):
            if not W.gate_ok(eid, "point_obstruction"):
                break
            ob, shelter = v["obstruction"], W.their[eid]["answers"]["surfaces"][v["mid"]].get("shelter")
            if ob is not None and shelter in PO_CONSISTENT and \
                    not W.final_cell(f"P_surface:{eid}:{v['n']}", "shelter", expect=shelter):
                self.dropped[("point_obstruction", "their shelter label unscored (qc / final key)")] += 1
            elif ob is not None and not PO_CONSISTENT.get(shelter, set()) & {ob}:
                self.dropped[("point_obstruction", "their obstruction answer contradicts their shelter label")] += 1
            elif ob is not None:
                tmpl = (f"Consider the surface at marker {v['n']} (shown in {ph(v['frames'])}). What fixed obstructions "
                        "protect or block this point? Include roofs/overhangs and side walls. Options: "
                        f"{SLOT.format('answer')}.")
                self.add("point_obstruction", f"point_obstruction:{eid}:{v['n']}", eid, tmpl,
                         {"answer": {**labelled(OBSTRUCTION), NS: NS}}, {"answer": list(OBSTRUCTION) + [NS]},
                         {"answer": ob if ob in OBSTRUCTION else None},
                         {"marker_id": v["mid"], "side": v["side"], "her_shelter": shelter},
                         markers=[v["n"]])
            if v["substrate_known"] == "yes" and v["substrate_entry"] and W.gate_ok(eid, "substrate"):
                fin = v["finish"]
                # Dev-trial fix (2026-12-10): 14 of the 17 markers are a rug, carpet, blinds, curtain, mirror or object
                # on or in front of the surface they named, not a paint or coating. Painted markers say only "It is
                # painted." (second fix, 2026-12-10: the finish label "opaque paint that hides the material underneath"
                # told the model the answer cannot be seen, then asked for it).
                painted = fin == "painted" or v["her_entry"] in F.PAINT_ENTRIES
                seen = ("It is painted." if painted else
                        "The marker is on a covering or an object that sits on or in front of another surface (for "
                        "example a rug or carpet on a floor, blinds or a curtain over a window, or a mirror on a wall).")
                tmpl = (f"Consider the surface at marker {v['n']} (shown in {ph(v['frames'])}). {seen} What material is "
                        f"underneath or behind it? Options: {SLOT.format('answer')}.")
                gold = F.TYPE_OF.get(v["substrate_entry"])
                self.add("substrate", f"substrate:{eid}:{v['n']}", eid, tmpl, {"answer": {**labelled(F.TYPE_LABEL), NS: NS}},
                         {"answer": list(F.FINAL_TYPES) + [NS]}, {"answer": gold},
                         {"marker_id": v["mid"], "finish": fin, "entry": v["her_entry"], "substrate_entry": v["substrate_entry"]},
                         markers=[v["n"]], unscored=None if gold else {"answer": "substrate entry is a paint entry or unknown"})

    # Q-MR / Q-DS ──────────────────────────────────────────────────────────────
    def probes(self, eid):
        W, ep, b = self.W, self.W.eps[eid], self.W.their[eid]["answers"]["boundary"]
        if W.gate_ok(eid, "marker_reading"):
            k = max(ep["frames"], key=lambda fr: (len(fr["markers"]), -fr["index"]))["index"]
            drawn = set(next(fr for fr in ep["frames"] if fr["index"] == k)["markers"])
            nums = [v["n"] for v in W.markers(eid)]
            fields = [f"marker_{n}" for n in nums]
            qs = "\n".join(f"{i}. marker_{n}: Is marker {n} drawn in Image {k}? Options: {SLOT.format(f'marker_{n}')}."
                           for i, n in enumerate(nums, 1))
            tmpl = (f"Look at Image {k} only. For each marker number below, say whether a numbered red marker with that "
                    f"number is drawn in Image {k}.\n" + qs)
            self.add("marker_reading", f"marker_reading:{eid}:{k}", eid, tmpl, {f: YES_NO for f in fields},
                     {f: ["yes", "no", NS] for f in fields}, {f"marker_{n}": ("yes" if n in drawn else "no") for n in nums},
                     {"frame": k, "drawn": sorted(drawn), "key_source": "the rendering (episodes.json frame markers)"},
                     markers=nums)
        if W.gate_ok(eid, "door_state") and ("O", eid) not in W.removed_cells:
            state, flag = b.get("observed_state"), W.door_flags.get(eid) or {}
            if flag.get("changes"):
                self.dropped[("door_state", "door state changes between frames (qc)")] += 1
            elif state not in DOOR_STATES:
                self.dropped[("door_state", f"state {state}")] += 1
            elif W.door_state_frame(eid)[0] is None:
                self.dropped[("door_state", W.door_state_frame(eid)[1])] += 1
            elif W.door_state_frame(eid)[1] not in (None, state):
                self.dropped[("door_state", "qc's state in the chosen frame differs from theirs")] += 1
            else:
                k, qc_state = W.door_state_frame(eid)
                tmpl = (f"In Image {k}, is the door in the OPENING open, partly open (ajar) or closed? "
                        f"Options: {SLOT.format('answer')}.")
                self.add("door_state", f"door_state:{eid}:{k}", eid, tmpl,
                         {"answer": {**labelled({s: spec.STATE_LABELS[s] for s in DOOR_STATES}), NS: NS}},
                         {"answer": list(DOOR_STATES) + [NS]}, {"answer": state},
                         {"frame": k, "qc_state_at_frame": qc_state, "qc_states": (flag or {}).get("states"),
                          "key_source": "annotator observed_state", "opening_frames": ep["opening_frames"],
                          "confirmed_frames": W.confirmed_opening_frames(eid)})


def build(out, provisional=False):
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    inp = load_inputs(provisional)
    if provisional and out.resolve() == OUT.resolve():
        raise SystemExit("a provisional build never goes to the official directory")
    W = Walks(inp)
    out.mkdir(parents=True, exist_ok=True)
    B = Builder(W, out, inp["splits"])
    for eid in sorted(W.eps):
        if W.gate_ok(eid, "passage"):
            B.passage(eid)
        if eid not in W.removed_walks:
            B.heating_sametype(eid)
        if W.gate_ok(eid, "glass_door"):
            B.glass_door(eid)
        if W.gate_ok(eid, "hot_in_sun"):
            B.consequence(eid)
        if eid not in W.removed_walks:
            B.shinier(eid)
            B.extra(eid)
            B.probes(eid)
    B.reseen(provisional)
    B.spill()
    order = {f: i for i, f in enumerate(FAMILIES)}
    pairs = sorted(zip(B.items, B.keys), key=lambda p: (order[p[0]["family"]], p[0]["episode_id"], p[0]["item_id"]))
    items, keys = [p[0] for p in pairs], [p[1] for p in pairs]
    (out / "items.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items))
    (out / "answers.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keys))
    (out / "system.txt").write_text(system_text() + "\n")
    subsets = {"dev": [k["item_id"] for k in keys if k["split"] == "dev"],
               "test": [k["item_id"] for k in keys if k["split"] == "test"],
               "robustness": [k["item_id"] for k in keys if k["robustness"]],
               "robustness_episodes": sorted(B.robust), "splits_file": inp["paths"].get("splits")}
    (out / "subsets.json").write_text(json.dumps(subsets, indent=1) + "\n")
    counts = summary(items, keys)
    files = {str(p.relative_to(out)): F.sha256_file(p) for p in sorted(out.rglob("*")) if p.is_file()}
    manifest = {"protocol": F.PROTOCOL, "created": time.strftime("%F"), "seed": SEED, "provisional": provisional,
                "stand_ins": inp["stand_ins"], "inputs": inp["paths"], "input_sha256": inp["sha256"],
                "source_dataset": str(SRC), "source_manifest_sha256": F.sha256_file(SRC / "manifest.json"),
                "frames_dataset": str(W.frames_root), "frames_manifest_sha256": F.sha256_file(W.frames_root / "manifest.json"),
                "annotations": str(F.ANN_S2), "annotations_sha256": F.sha256_file(F.ANN_S2),
                "site_tasks_sha256": F.sha256_file(F.SITE_L2 / "collection-tasks.json"),
                "site_dataset_sha256": F.sha256_file(F.SITE_L2 / "dataset.json"),
                "hierarchy_sha256": F.sha256_file(F.HIERARCHY), "builder_sha256": F.sha256_file(Path(__file__)),
                "final_common_sha256": F.sha256_file(Path(F.__file__)), "boundary_review_sha256": sha(BOUNDARY_REVIEW),
                "system_sha256": hashlib.sha256(system_text().encode()).hexdigest(), "max_tokens": MAX_TOKENS,
                "reasoning_cap": F.S2_REASONING_CAP, "answer_tokens": ANSWER_TOKENS, "counts": counts,
                "reseen_pools": B.reseen_counts, "spill": B.spill_counts,
                "dropped": {f"{a}: {b}": n for (a, b), n in sorted(B.dropped.items())},
                "qc_applied": W.removal_log, "final_stage2_key": dict(W.s2_log), "failed_scenes": W.failed_scenes,
                "failed_markers": sorted(f"{e}:{m}" for e, m in W.failed_markers), "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    problems = check_set(out)
    print_summary(counts)
    if problems:
        raise SystemExit("checks failed:\n  " + "\n  ".join(problems[:40]))
    print(f"{len(items)} items -> {out} ({'provisional' if provisional else 'official'}); checks passed")
    return out


def summary(items, keys):
    by = defaultdict(lambda: {"items": 0, "walks": set(), "gold": Counter(), "kind": Counter(), "grade": Counter(),
                              "unscored_fields": 0, "scored_fields": 0, "dev": 0, "robustness": 0})
    for it, k in zip(items, keys):
        s = by[it["family"]]
        s["items"] += 1
        s["walks"].add(it["episode_id"])
        for f, g in k["gold"].items():
            s["gold"][g if len(it["fields"]) == 1 else f"{f}={g}"] += 1
        s["scored_fields"] += len(k["gold"])
        s["unscored_fields"] += len(k["unscored"])
        s["kind"][k["tags"].get("kind")] += 1 if "kind" in k["tags"] else 0
        s["grade"][k["tags"].get("grade")] += 1 if "grade" in k["tags"] else 0
        s["dev"] += k["split"] == "dev"
        s["robustness"] += k["robustness"]
    return {f: {"doc_id": F.Q_FAMILIES[f][0], "role": F.Q_FAMILIES[f][1], "items": s["items"], "walks": len(s["walks"]),
                "scored_fields": s["scored_fields"], "unscored_fields": s["unscored_fields"], "dev_items": s["dev"],
                "robustness_items": s["robustness"], "gold": dict(sorted(s["gold"].items())),
                **({"clear_vs_near_tie": {k: v for k, v in s["kind"].items() if v}} if any(s["kind"].values()) else {}),
                **({"grades": {k: v for k, v in s["grade"].items() if v}} if any(s["grade"].values()) else {})}
            for f, s in sorted(by.items(), key=lambda kv: FAMILIES.index(kv[0]))}


def print_summary(counts):
    for f, c in counts.items():
        extra = "".join(f" {k}={v}" for k, v in c.items() if k in ("clear_vs_near_tie", "grades"))
        print(f"  {c['doc_id']:7s} {f:18s} items {c['items']:4d} walks {c['walks']:2d} dev {c['dev_items']:3d} "
              f"rob {c['robustness_items']:3d} gold {c['gold']}{extra}")


# ── checks ────────────────────────────────────────────────────────────────────
IMG_PHRASE = __import__("re").compile(r"\b(Images? (?:\d+, )*\d+(?: and \d+)?)")
BAD_PLURAL = __import__("re").compile(r"\bImages \d+\)|\bImages \d+(?![\d,]| and)")


def check_set(data):
    """Invariants of a built set; returns the problems found (empty = ok)."""
    data = Path(data)
    P = []
    man = json.loads((data / "manifest.json").read_text())
    for name, h in man["files"].items():
        if F.sha256_file(data / name) != h:
            P.append(f"{name} changed after the build")
    items, keys = rows(data / "items.jsonl"), rows(data / "answers.jsonl")
    if [i["item_id"] for i in items] != [k["item_id"] for k in keys] or len({i["item_id"] for i in items}) != len(items):
        P.append("item / answer ids differ or repeat")
    src = load_frames_episodes()[1]
    for it, k in zip(items, keys):
        iid, text = it["item_id"], it["text"]
        if {"gold", "tags", "unscored", "split", "robustness"} & set(it):
            P.append(f"{iid}: answer fields in the model-visible item")
        if it["family"] not in F.Q_FAMILIES or it["experiment"] != F.Q_FAMILIES[it["family"]][0]:
            P.append(f"{iid}: family / doc id")
        if fill(it["template"], it["option_text"], it["options"]) != text or "\u27e8" in text:
            P.append(f"{iid}: text is not the template filled with the options")
        if it["max_tokens"] != MAX_TOKENS:
            P.append(f"{iid}: max_tokens")
        for f in it["fields"]:
            opts = it["options"][f]
            if opts[-1] != NS or len(set(opts)) != len(opts):
                P.append(f"{iid}.{f}: not_sure not last or repeated option")
            if shuffled(list(it["option_text"][f]), iid, f) != opts:
                P.append(f"{iid}.{f}: option order is not the seeded shuffle of the frozen order")
            if it["template"].count(SLOT.format(f)) != 1 or any(it["option_text"][f][o] not in text for o in opts):
                P.append(f"{iid}.{f}: options not rendered exactly once")
            if f in k["gold"] and k["gold"][f] not in opts:
                P.append(f"{iid}.{f}: gold {k['gold'][f]} not among the options")
            if f not in k["gold"] and f not in k["unscored"]:
                P.append(f"{iid}.{f}: neither scored nor marked unscored")
        if "paint or thin coating" in text or "paint_matte" in text or "lime_wash" in text:
            P.append(f"{iid}: a paint type or entry in the text")
        for m in BAD_PLURAL.finditer(text):
            P.append(f"{iid}: plural image phrase for one image: {m.group(0)!r}")
        for m in IMG_PHRASE.finditer(text):
            nums = [int(x) for x in __import__("re").findall(r"\d+", m.group(1))]
            if m.group(1) != F.images_phrase(nums) and not m.group(1).startswith("Image "):
                P.append(f"{iid}: image phrase {m.group(1)!r} is not images_phrase")
        if "opposite to the walk" in text or "\n- CLOSED:" in text or "Opening condition: CLOSED" in text:
            P.append(f"{iid}: old sideways sentence or CLOSED wording")
        if it["scenario"]:
            ep = src[it["episode_id"]]
            defs = V5.V5_DEFINITIONS.format(open=ep["condition_text"]["open"], sealed=ep["condition_text"]["sealed"])
            if not text.startswith(defs) or V5.GLASS_LINE.strip() not in text or "answer not_sure for it" not in text:
                P.append(f"{iid}: definitions block differs from the main run's")
        for n in it["markers"]:
            frames = next(m["frames"] for m in src[it["episode_id"]]["markers"].values() if m["number"] == n)
            if not __import__("re").search(rf"\bmarker {n}(?!\d)", text):
                P.append(f"{iid}: marker {n} not named")
            if it["family"] not in ("shinier", "marker_reading") and f"{n} (shown in {ph(frames)})" not in text \
                    and f"(first, shown in {ph(frames)})" not in text and f"(second, shown in {ph(frames)})" not in text \
                    and f"shown before the crossing in {ph(frames)}" not in text:
                P.append(f"{iid}: marker {n}'s frames ({ph(frames)}) not named")
            if it["family"] == "shinier":
                anchor = next(t for t in [k["tags"]["anchor_frames"]] if t)[str(n)] if isinstance(
                    next(iter(k["tags"]["anchor_frames"])), str) else k["tags"]["anchor_frames"][n]
                if anchor not in frames or f"marker {n} looks in Image {anchor}" not in text and \
                        f"at marker {n} looks in Image {anchor}" not in text:
                    P.append(f"{iid}: marker {n} not named in its anchor frame {anchor}")
        if it.get("frame_override"):
            o = it["frame_override"]
            if F.sha256_file(data / o["path"]) != o["sha256"] or F.sha256_file(data / o["alt_path"]) != o["alt_sha256"] \
                    or it["family"] != "reseen_ring":
                P.append(f"{iid}: override image")
    # pairs: both orders, consistent keys
    by_pair = defaultdict(list)
    for it, k in zip(items, keys):
        if it["family"] in PAIR_FAMILIES:
            by_pair[k["tags"]["pair_key"]].append((it, k))
    flip = {"first": "second", "second": "first", "about_the_same": "about_the_same"}
    for pk, two in by_pair.items():
        if len(two) != 2 or two[0][0]["markers"] != two[1][0]["markers"][::-1] \
                or flip[two[0][1]["gold"]["answer"]] != two[1][1]["gold"]["answer"]:
            P.append(f"{pk}: both orders missing or keys inconsistent")
    for it, k in zip(items, keys):
        if it["family"] in PAIR_FAMILIES and k["tags"].get("kind") == "near_tie" and k["gold"]["answer"] != "about_the_same":
            P.append(f"{it['item_id']}: near_tie keyed {k['gold']['answer']}")
    # the scenario text = the frozen prompts._scenario under the v5 definitions (+ sideways rewrite)
    saved = spec.SCENARIO_DEFINITIONS
    try:
        spec.SCENARIO_DEFINITIONS = V5.V5_DEFINITIONS
        for eid, ep in list(src.items())[:56]:
            for d in ("d1", "d2"):
                for c in ("open", "sealed"):
                    if V5.sideways_rewrite(prompts._scenario(ep, d, c)) != scenario(ep, d, c):
                        P.append(f"{eid} {d} {c}: scenario text differs from the main run's")
    finally:
        spec.SCENARIO_DEFINITIONS = saved
    if (data / "system.txt").read_text() != system_text() + "\n":
        P.append("system.txt")
    return P


# ── run ───────────────────────────────────────────────────────────────────────
# Variants (final_common.PREDICTION_FIELDS "variant"): main = every item; the robustness arms default to the items of
# the robustness walks (splits.json). Texts of the arms come from the robustness agent (final_robustness.py and its
# data files); nothing here rewords anything itself except the forced-choice text-only arm (final_s2_variants's
# blindforced wording, as final_s2_prompts's v5blind) and the option rotation.
ROTATABLE = (3, 5)        # CircularEval: fields with 3-5 options besides not_sure (2-option fields are already shuffled)


def load_set(data):
    data = Path(data)
    man = json.loads((data / "manifest.json").read_text())
    for name in ("items.jsonl", "answers.jsonl", "system.txt", "subsets.json"):
        if F.sha256_file(data / name) != man["files"][name]:
            raise SystemExit(f"{data / name} changed after the build")
    return {"dir": data, "manifest": man, "items": rows(data / "items.jsonl"),
            "keys": {k["item_id"]: k for k in rows(data / "answers.jsonl")},
            "subsets": json.loads((data / "subsets.json").read_text()),
            "frames_root": F.local(man.get("frames_dataset", SRC)),
            "episodes": {e["episode_id"]: e for e in json.loads((F.local(man.get("frames_dataset", SRC)) /
                                                                 "episodes.json").read_text())},
            "data_sha256": sha({n: man["files"][n] for n in ("items.jsonl", "answers.jsonl", "system.txt")})}


def parse_variant(variant):
    kind, _, arg = variant.partition(":")
    if variant in ("main", "text_only", "marker:alt"):
        return kind, None
    if kind == "paraphrase" and arg in ("1", "2", "3", "4", "5"):
        return kind, int(arg)
    if kind == "rotation" and arg in ("1", "2", "3", "4"):
        return kind, int(arg)
    if kind == "format":
        thinking, _, fmt = arg.partition(":")
        if thinking in ("on", "off") and fmt in ("free", "json", "choice"):
            return kind, (thinking, fmt)
    raise SystemExit(f"unknown variant {variant!r}: main | text_only | paraphrase:1-5 | rotation:1-4 | marker:alt | "
                     "format:<on|off>:<free|json|choice>")


def rotated(item, r):
    """Options of every 3-5-option field rotated by r (not_sure stays last); None when no field rotates or r is past a
    rotating field's length (its rotations are complete)."""
    out, any_rot = {}, False
    for f in item["fields"]:
        opts = item["options"][f]
        movable = [o for o in opts if o != NS]
        if ROTATABLE[0] <= len(movable) <= ROTATABLE[1]:
            if r >= len(movable):
                return None
            out[f] = movable[r:] + movable[:r] + [NS]
            any_rot = True
        else:
            out[f] = opts
    return out if any_rot else None


def answer_schema(options):
    props = {f: {"type": "string", "enum": list(v)} for f, v in options.items()}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_SHOWN_LABEL = re.compile(r"^(\S+)\s+\([^()]*\)$")


def strict_parse(text, schema, free, shown=""):
    """(answer, valid): exact keys; a field is kept only if it is one of the listed options, else None (scored wrong).
    Nothing is normalised. Free text: final_common.json_from_text (the frozen
    extract_json_object, then the first-{ to last-} span when that is not valid JSON; 2026-12-10: the frozen helper
    kept a trailing code fence after an answer that starts with "{", so valid Kimi-VL answers were recorded invalid)."""
    try:
        value = json.loads(F.json_from_text(text) if free else text)
    except (ValueError, TypeError):
        return None, False
    props = schema["properties"]
    if not isinstance(value, dict) or set(value) != set(props):
        return None, False
    answer = {}
    for k in props:
        v = value[k]
        if free and isinstance(v, str) and v not in props[k]["enum"]:
            # a value written as the option text shown in this question ("second (marker 7)") counts as that option
            # (analysis plan deviations log 2026-12-10; format only; Stage 2 export applies the same rule)
            m = _SHOWN_LABEL.match(v.strip())
            if m and m.group(1) in props[k]["enum"] and v.strip() in shown:
                v = m.group(1)
        answer[k] = v if isinstance(v, str) and v in props[k]["enum"] else None
    return answer, all(v is not None for v in answer.values())


class Context:
    """What a variant needs beyond the item: the robustness tables, alt-marker frames, the model's answer format."""

    def __init__(self, D, variant, free_text, has_thinking, can_disable=True):
        self.D, self.variant, (self.kind, self.arg) = D, variant, parse_variant(variant)
        self.free_text, self.has_thinking, self.can_disable = free_text, has_thinking, can_disable
        self.system = (D["dir"] / "system.txt").read_text().rstrip("\n")
        self.R = None
        if self.kind in ("paraphrase", "format", "marker"):
            import final_robustness as R
            self.R = R
        if self.kind == "paraphrase":
            self.table = json.loads(PARAPHRASES.read_text())
        if self.kind == "format":
            self.fmt_doc = json.loads(FORMAT_ABLATION.read_text())
            assert self.fmt_doc["protocol"] == F.PROTOCOL
        if self.kind == "marker":
            m = json.loads((ALT_MARKER / "manifest.json").read_text())
            self.alt = {eid: {f["index"]: f for f in frames} for eid, frames in m["episodes"].items()}

    def request(self, it):
        """The request of one item under this variant (None = the item is not part of the variant), with its parse
        settings. Raises if a robustness text cannot be applied exactly."""
        D, kind, arg = self.D, self.kind, self.arg
        options, fmt, thinking = it["options"], "json", self.has_thinking
        sampling, samples, answer_tokens, condition = "default", F.SAMPLES_3, it["max_tokens"] - F.S2_REASONING_CAP, "photos"
        if kind == "rotation":
            options = rotated(it, arg)
            if options is None:
                return None
            # CircularEval (final_score.rob_circular) scores sample 0 of main and of every rotation: one sample per
            # rotation (sample index 0, the main arm's sampling), so its request id is the one sample 0 always had
            samples = 1
        if kind == "text_only":
            options = {f: [o for o in v if o != NS] for f, v in options.items()}
            condition = "text"
        system = self.system
        text = fill(it["template"], it["option_text"], options)
        if kind == "text_only":
            text = V1._strip_text(text.replace(V5_ABSENT_CLOSURE, ""))
            system = V1._strip_text(system)
        if kind == "format":
            thinking_s, fmt = arg
            thinking = thinking_s == "on"
            if (thinking and not self.has_thinking) or (not thinking and not self.can_disable):
                return None                                     # the model cannot run this cell
            sampling, samples = "greedy", 1
            answer_tokens = self.fmt_doc["design"]["answer_budgets"]["questions"][fmt]
            sys_sentence, line = self.R.q_format_texts(it["fields"], fmt)
            if self.R.Q_SYSTEM_JSON not in system:
                raise SystemExit("format arm: the system text lost its JSON sentence")
            system = system.replace(self.R.Q_SYSTEM_JSON, sys_sentence)
            if line:
                text = text + "\n" + line
        schema = answer_schema(options)
        if fmt == "json" and self.free_text:
            text = text + "\n" + V5.format_line(schema)
        blocks = self.blocks(it, text)
        if kind == "paraphrase":
            try:
                tid = self.R.q_template_of(it["family"], it["item_id"], it["fields"])
            except Exception:
                tid = None
            if tid not in self.table:
                return None                                     # no rewording of this template (none left)
            subs = self.table[tid]["paraphrases"][arg - 1]["substitutions"]
            texts = self.R.apply_paraphrase([b["text"] for b in blocks if b["type"] == "text"], subs)
            it_t = iter(texts)
            blocks = [{**b, "text": next(it_t)} if b["type"] == "text" else b for b in blocks]
        if kind == "marker":
            system = self.R.marker_text(system)
            blocks = [{**b, "text": self.R.marker_text(b["text"])} if b["type"] == "text" else b for b in blocks]
        # {option: its shown text}: the free / choice parse accepts the value, its label or the whole shown text
        fields = [(f, {o: it["option_text"][f][o] for o in options[f]}) for f in it["fields"]]
        prefix = len(blocks) - 1 if condition == "photos" else None        # the walk's frames: one cache prefix
        return {"system": system, "blocks": blocks, "schema": schema if fmt == "json" else None, "fields": fields,
                "cache_prefix_blocks": prefix,
                "parse": fmt, "answer_tokens": answer_tokens, "thinking": thinking, "sampling": sampling,
                "samples": samples, "condition": condition}

    def blocks(self, it, text):
        if self.kind == "text_only":
            return [{"type": "text", "text": V1.FORCED_BLIND_NOTE}, {"type": "text", "text": text}]
        ep, out, o = self.D["episodes"][it["episode_id"]], [], it.get("frame_override")
        for fr in ep["frames"]:
            k = fr["index"]
            if o and o["frame"] == k:
                alt = self.kind == "marker"
                out += [{"type": "text", "text": o["label"]},
                        {"type": "image", "path": str(self.D["dir"] / (o["alt_path"] if alt else o["path"])),
                         "sha256": o["alt_sha256"] if alt else o["sha256"], "media": "image/jpeg"}]
                continue
            if self.kind == "marker":
                a = self.alt[it["episode_id"]][k]
                if a.get("main_sha256") not in (None, fr["sha256"]):
                    raise SystemExit(f"marker:alt: {it['episode_id']} image {k} was rendered from another main frame than "
                                     f"the one shown ({self.D['frames_root']}); re-render the alternative frames")
                img = {"path": str(ALT_MARKER.parent / a["path"]), "sha256": a["sha256"]}
            else:
                img = {"path": str(self.D["frames_root"] / fr["path"]), "sha256": fr["sha256"]}
            out += [{"type": "text", "text": f"Image {k}:"}, {"type": "image", **img, "media": "image/jpeg"}]
        return out + [{"type": "text", "text": text}]


V5_ABSENT_CLOSURE = ("- If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
                     "answer not_sure for it.\n")
assert V5_ABSENT_CLOSURE in V5.V5_DEFINITIONS


def select_items(D, scope, episodes=None, families=None, limit=None):
    sub = D["subsets"]
    keep = {"all": None, "robustness": set(sub["robustness"]), "dev": set(sub["dev"]), "test": set(sub["test"])}[scope]
    items = [it for it in D["items"] if (keep is None or it["item_id"] in keep)
             and (not episodes or it["episode_id"] in episodes) and (not families or it["family"] in families)]
    return items[:limit] if limit else items


def out_dir(res, model, free, variant):
    return Path(res) / (f"{model}_freetext" if free else model) / variant.replace(":", "_")


def build_requests(D, ctx, items, identity):
    reqs, skipped = [], Counter()
    for it in items:
        r = ctx.request(it)
        if r is None:
            skipped[it["family"]] += 1
            continue
        for sample in range(r["samples"]):
            ident = {"protocol": F.PROTOCOL, "backend": identity, "system": sha(r["system"]),
                     "blocks": [b.get("text") or b["sha256"] for b in r["blocks"]], "schema": r["schema"],
                     "parse": r["parse"], "answer_tokens": r["answer_tokens"], "thinking": r["thinking"],
                     "sampling": r["sampling"], "sample": sample, "variant": ctx.variant, "data": D["data_sha256"]}
            reqs.append({**r, "request_id": sha(ident), "item_id": it["item_id"], "family": it["family"],
                         "experiment": it["experiment"], "episode_id": it["episode_id"], "sample": sample})
    return reqs, skipped


# Answer delimiters some chat templates emit as text when no grammar constrains the answer (GLM-4.5V / 4.6V wrap the
# final answer in these special tokens). They are template markup, not content: removed before the free / choice parse
# (as the frozen extract_json_object removes code fences); nothing else is normalised. Recorded in run.json.
TEMPLATE_ANSWER_TOKENS = ("<|begin_of_box|>", "<|end_of_box|>")


def parse_out(req, text, free_text, R=None):
    if req["parse"] == "json":
        shown = req.get("system", "") + "\n" + "\n".join(b.get("text", "") for b in req.get("blocks", [])
                                                         if isinstance(b, dict))
        return strict_parse(text or "", req["schema"], free_text, shown)
    text = text or ""
    if not hasattr(R, "ANSWER_DELIMITERS"):        # the robustness parser removes them itself
        for tok in TEMPLATE_ANSWER_TOKENS:
            text = text.replace(tok, "")
    got = R.parse_answer(req["parse"], text, req["fields"])
    return got["answer"], got["valid"]


def run(model, gpus, port, variants, scope=None, episodes=None, families=None, limit=None, res=RES, data=OUT,
        dry_run=False, allow_paid=False, max_attempts=3, workers=None):
    import final_backends as FB
    D = load_set(data)
    if D["manifest"]["provisional"] and Path(res).resolve() == RES.resolve():
        raise SystemExit("a provisional question set never runs into the official results directory")
    closed = FB.is_closed(model)
    if closed and not dry_run and not allow_paid:
        raise SystemExit(f"{model} is a paid API model: build and inspect with --dry-run; sending needs --allow-paid "
                         "(paid requests: choose the models and budget first)")
    be = FB.make_backend(model, stage="q", gpus=gpus, port=port, workers=workers,
                         log_dir=Path(res) / (model + "_logs"))
    has_thinking = bool(getattr(be, "thinking_cfg", None)) if not closed else True
    can_disable = getattr(be, "can_disable", True)
    identity = be.identity()
    plans = []
    for variant in variants:
        kind, _ = parse_variant(variant)
        sc = scope or ("all" if kind == "main" else "robustness")
        ctx = Context(D, variant, be.free_text, has_thinking, can_disable)
        items = sorted(select_items(D, sc, episodes, families, limit), key=lambda it: it["episode_id"])   # walk by walk
        reqs, skipped = build_requests(D, ctx, items, identity)
        out = out_dir(res, model, be.free_text, variant)
        plans.append((variant, ctx, sc, reqs, skipped, out))
        print(f"{variant}: scope {sc}, {len({r['item_id'] for r in reqs})} items, {len(reqs)} requests"
              + (f"; not in this arm: {dict(skipped)}" if skipped else ""), flush=True)
    if dry_run:
        for variant, ctx, sc, reqs, skipped, out in plans:
            out.mkdir(parents=True, exist_ok=True)
            with (out / "requests_preview.jsonl").open("w") as fh:
                for r in reqs:
                    fh.write(json.dumps({k: r[k] for k in ("request_id", "item_id", "sample", "answer_tokens", "thinking",
                                                           "sampling", "parse", "schema")}
                                        | {"system_sha256": sha(r["system"]),
                                           "texts": [b["text"] for b in r["blocks"] if b["type"] == "text"][-1:],
                                           "images": [b["sha256"] for b in r["blocks"] if b["type"] == "image"]}) + "\n")
            if closed:
                est = sum(be.reservation(30000 if r["condition"] == "photos" else 3000, r["answer_tokens"], r["thinking"],
                                         batch=True) for r in reqs)
                print(f"  {variant}: worst-case reservation at batch price ${est:,.0f} (dry run, nothing sent)")
            print(f"  dry run: {out / 'requests_preview.jsonl'}")
        return {}
    status = {}
    be.start()
    try:
        for variant, ctx, sc, reqs, skipped, out in plans:
            out.mkdir(parents=True, exist_ok=True)
            write_run_record(out, be, D, variant, sc, reqs, skipped, ctx)
            ledger = out / "requests.jsonl"
            done, tries = set(), Counter()
            if ledger.exists():
                for r in rows(ledger):
                    tries[r["request_id"]] += 1
                    if r["status"] == "completed":
                        done.add(r["request_id"])
            todo = [r for r in reqs if r["request_id"] not in done and tries[r["request_id"]] < max_attempts]
            print(f"{time.strftime('%F %T')} {model} {variant}: {len(reqs)} requests, {len(done)} done, {len(todo)} to "
                  "send", flush=True)
            by_id = {r["request_id"]: r for r in todo}
            calls = [{"system": r["system"], "blocks": r["blocks"], "schema": r["schema"], "answer_tokens": r["answer_tokens"],
                      "thinking": r["thinking"], "sampling": r["sampling"], "request_id": r["request_id"],
                      "cache_prefix_blocks": r["cache_prefix_blocks"]} for r in todo]
            n, lock = 0, threading.Lock()
            for rid, got in be.run_batch(calls):
                r = by_id[rid]
                row = {"request_id": rid, "item_id": r["item_id"], "sample": r["sample"], "attempt": tries[rid] + 1}
                if "error" in got:
                    row.update(status="failed", error=got["error"])
                else:
                    answer, valid = parse_out(r, got["text"], be.free_text, ctx.R)
                    row.update(status="completed", response_text=got["text"], reasoning_text=got.get("reasoning"),
                               answer=answer, valid=valid, stop_reason=got.get("stop_reason"),
                               model_version=got.get("model_version"), usage=got.get("usage"), cost_usd=got.get("cost_usd"))
                with lock, ledger.open("a") as fh:
                    fh.write(json.dumps(row) + "\n")
                n += 1
                if n % 50 == 0:
                    print(f"{time.strftime('%F %T')} {model} {variant}: {n}/{len(todo)}", flush=True)
            status[variant] = export(out, D, reqs, model, be.free_text, ctx)
    finally:
        be.stop()
    return status


def write_run_record(out, be, D, variant, scope, reqs, skipped, ctx):
    st = be.settings()
    rec = out / "run.json"
    prev = json.loads(rec.read_text()) if rec.exists() else {}
    body = {
        "protocol": F.PROTOCOL, "experiment_set": "questions", "model": be.model, "model_version": prev.get("model_version"),
        "provider": st.get("provider"), "date_started": prev.get("date_started") or time.strftime("%F %T"),
        "temperature": st.get("temperature"), "sampling": st.get("sampling"), "thinking": st.get("thinking"),
        "reasoning_cap": st.get("reasoning_cap"), "effort": st.get("effort"),
        "answer_budgets": {"questions": sorted({r["answer_tokens"] for r in reqs})},
        "image_resolution": st.get("image_resolution"), "dataset_sha256": D["data_sha256"],
        "prompt_sha256": sha(sorted(r["request_id"] for r in reqs)),
        "code_sha256": {Path(m.__file__).name: F.sha256_file(m.__file__) for m in
                        (sys.modules[__name__], F, sys.modules["final_backends"])},
        "variant": variant, "scope": scope, "items": len({r["item_id"] for r in reqs}), "requests": len(reqs),
        "not_in_arm": dict(skipped), "answer_format": st.get("answer_format"), "backend_identity": be.identity(),
        "context": {"free_text": ctx.free_text, "has_thinking": ctx.has_thinking, "can_disable": ctx.can_disable},
        "free_choice_parse": None if ctx.kind != "format" else {
            "parser": "final_robustness.parse_answer",
            "answer_delimiters_removed": list(getattr(ctx.R, "ANSWER_DELIMITERS", TEMPLATE_ANSWER_TOKENS)),
            "removed_by": "parse_answer" if hasattr(ctx.R, "ANSWER_DELIMITERS") else "final_questions.parse_out"},
        "settings": st, "data": str(D["dir"])}
    # request ids carry everything that defines a request; a later call may add items (another scope) to the same
    # ledger, but never with another backend or another question set
    if prev and (prev.get("backend_identity") != body["backend_identity"] or prev.get("dataset_sha256") != body["dataset_sha256"]):
        raise SystemExit(f"{out}: the backend or the question set changed since this run started; use a new --res")
    rec.write_text(json.dumps(body, indent=1, default=str) + "\n")


def export(out, D, reqs, model, free, ctx=None):
    """predictions.jsonl (final_common.prediction_row, one row per request; answers re-parsed from the recorded text so
    a resumed ledger follows the current parser) and run.json's model_version."""
    R = ctx.R if ctx else None
    done = {}
    for r in rows(out / "requests.jsonl") if (out / "requests.jsonl").exists() else []:
        if r["status"] == "completed":
            done[r["request_id"]] = r
    preds = []
    for q in reqs:
        g = done.get(q["request_id"])
        answer, valid = parse_out(q, g["response_text"], free, R) if g else (None, False)
        preds.append(F.prediction_row(
            stage="q", experiment=q["experiment"], family=q["family"], item_id=q["item_id"], condition=q["condition"],
            variant=ctx.variant if ctx else "main", sample=q["sample"], answer=answer, valid=bool(valid),
            stop_reason=(g or {}).get("stop_reason"), model=model, model_version=(g or {}).get("model_version"),
            request_id=q["request_id"], usage=(g or {}).get("usage")))
    (out / "predictions.jsonl").write_text("".join(json.dumps(p) + "\n" for p in preds))
    versions = sorted({p["model_version"] for p in preds if p["model_version"]})
    rec = json.loads((out / "run.json").read_text())
    rec["model_version"] = versions[0] if len(versions) == 1 else versions or None
    (out / "run.json").write_text(json.dumps(rec, indent=1, default=str) + "\n")
    st = Counter(("completed" if p["model_version"] else "missing", p["valid"]) for p in preds)
    print(f"{time.strftime('%F %T')} {out}: {dict(st)}", flush=True)
    return st


def vote(answers, fields):
    """Field-wise majority of the samples (sample order); a three-way tie takes sample 0's value."""
    out = {}
    for f in fields:
        vals = [(a or {}).get(f) for a in answers]
        c = Counter(vals)
        top = max(c.values())
        out[f] = next(v for v in vals if c[v] == top)
    return out


def summarise(pred_path, D):
    """Per family: mean of the samples' accuracy over scored fields (primary), field-wise majority (secondary), valid
    rate, not_sure rate, pass^k (every sample right). A quick check; the reported statistics are final_stats'."""
    by = defaultdict(lambda: defaultdict(dict))
    for p in rows(pred_path):
        by[p["family"]][p["item_id"]][p["sample"]] = p
    out = {}
    for fam, its in by.items():
        mean, maj, allright, valid, ns, n = [], [], [], [], [], 0
        for iid, samples in its.items():
            gold = D["keys"][iid]["gold"]
            if not gold:
                continue
            ss = [samples[s] for s in sorted(samples)]
            per = [sum((p["answer"] or {}).get(f) == g for f, g in gold.items()) / len(gold) for p in ss]
            mean.append(sum(per) / len(per))
            v = vote([p["answer"] for p in ss], list(gold))
            maj.append(sum(v.get(f) == g for f, g in gold.items()) / len(gold))
            allright.append(all(x == 1 for x in per))
            valid.append(sum(p["valid"] for p in ss) / len(ss))
            ns.append(sum(sum((p["answer"] or {}).get(f) == NS for f in gold) / len(gold) for p in ss) / len(ss))
            n += 1
        if n:
            out[fam] = {"items": n, "mean": sum(mean) / n, "majority": sum(maj) / n, "pass_all": sum(allright) / n,
                        "valid": sum(valid) / n, "not_sure": sum(ns) / n}
    return out


def score_export(res=RES, data=OUT, model=None):
    D = load_set(data)
    lines = ["# Question sets: quick summary per run", "",
             "mean = accuracy averaged over the 3 samples (main score); majority = field-wise majority vote; pass_all = "
             "every sample right; scored fields only. Statistics with intervals: scripts/final_stats.py.", ""]
    for run_json in sorted(Path(res).glob("*/*/run.json")):
        rec = json.loads(run_json.read_text())
        if model and rec["model"] != model:
            continue
        out = run_json.parent
        if not (out / "requests.jsonl").exists():
            continue
        ctx = Context(D, rec["variant"], rec["context"]["free_text"], rec["context"]["has_thinking"],
                      rec["context"]["can_disable"])
        reqs, _ = build_requests(D, ctx, [it for it in D["items"] if it["item_id"] in
                                          {json.loads(l)["item_id"] for l in (out / "requests.jsonl").open()}],
                                 rec["backend_identity"])
        export(out, D, reqs, rec["model"], rec["context"]["free_text"], ctx)
        s = summarise(out / "predictions.jsonl", D)
        lines += [f"## {out.parent.name} / {rec['variant']} ({rec['scope']})", "",
                  "| family | doc | items | mean | majority | pass_all | valid | not_sure |", "|---|---|---|---|---|---|---|---|"]
        for fam in FAMILIES:
            if fam in s:
                v = s[fam]
                lines.append(f"| {fam} | {F.Q_FAMILIES[fam][0]} | {v['items']} | {100 * v['mean']:.1f} | "
                             f"{100 * v['majority']:.1f} | {100 * v['pass_all']:.1f} | {100 * v['valid']:.1f} | "
                             f"{100 * v['not_sure']:.1f} |")
        lines.append("")
    Path(res).mkdir(parents=True, exist_ok=True)
    (Path(res) / "summary.md").write_text("\n".join(lines) + "\n")
    print(Path(res) / "summary.md")


def check(data, rebuild=True):
    data = Path(data)
    P = check_set(data)
    man = json.loads((data / "manifest.json").read_text())
    for k, h in man["input_sha256"].items():          # inputs the build read must be unchanged
        if F.sha256_file(man["inputs"][k]) != h:
            P.append(f"input {k} ({man['inputs'][k]}) changed since the build")
    now = load_inputs(provisional=True)["paths"]
    for k in sorted(set(now) - set(man["inputs"])):
        P.append(f"input {k} ({now[k]}) exists now but the build used a stand-in: rebuild")
    if rebuild and not P:   # a fresh build from the same inputs reproduces every file
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            build(Path(tmp) / "q", provisional=man["provisional"])
            fresh = json.loads((Path(tmp) / "q" / "manifest.json").read_text())["files"]
            diff = sorted(n for n in set(fresh) | set(man["files"]) if fresh.get(n) != man["files"].get(n))
            if diff:
                P.append(f"rebuild differs in {len(diff)} files, e.g. {diff[:5]}")
    print_summary(man["counts"])
    print("\n".join(P) if P else f"{data}: all checks passed ({sum(c['items'] for c in man['counts'].values())} items)")
    return P


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("boundary-sheets")
    s.add_argument("--out", default=str(SCRATCH / "sheets"))
    b = sub.add_parser("build")
    b.add_argument("--provisional", action="store_true", help="stand-ins for missing inputs; scratch directory only")
    b.add_argument("--out")
    c = sub.add_parser("check")
    c.add_argument("--data", default=str(OUT))
    c.add_argument("--no-rebuild", action="store_true", default=True,
                   help="(default) check the shipped build only; the rebuild needs the mesh-derived walk geometry")
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, help="open_models_stage2 tag, or a closed model id (dry run only)")
    r.add_argument("--gpus", default="6")
    r.add_argument("--port", type=int, default=8461)
    r.add_argument("--variants", default="main")
    r.add_argument("--scope", choices=("all", "robustness", "dev", "test"),
                   help="default: all for main, robustness for every other arm")
    r.add_argument("--episodes", default="")
    r.add_argument("--families", default="")
    r.add_argument("--limit", type=int)
    r.add_argument("--data", default=str(OUT))
    r.add_argument("--res", default=str(RES))
    r.add_argument("--workers", type=int)
    r.add_argument("--max-attempts", type=int, default=3)
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--allow-paid", action="store_true", help="closed models: send the paid requests")
    e = sub.add_parser("score-export")
    e.add_argument("--data", default=str(OUT))
    e.add_argument("--res", default=str(RES))
    e.add_argument("--model")
    a = ap.parse_args()
    if a.cmd == "boundary-sheets":
        boundary_sheets(a.out)
    elif a.cmd == "build":
        build(a.out or (SCRATCH / f"build_{time.strftime('%H%M%S')}" if a.provisional else OUT), a.provisional)
    elif a.cmd == "check":
        sys.exit(1 if check(a.data, not a.no_rebuild) else 0)
    elif a.cmd == "run":
        st = run(a.model, [g for g in a.gpus.split(",") if g], a.port, [v for v in a.variants.split(",") if v], a.scope,
                 [e for e in a.episodes.split(",") if e] or None, [f for f in a.families.split(",") if f] or None,
                 a.limit, a.res, a.data, a.dry_run, a.allow_paid, a.max_attempts, a.workers)
        sys.exit(0 if all(not v.get(("missing", False)) for v in st.values()) else 2)
    else:
        score_export(a.res, a.data, a.model)


if __name__ == "__main__":
    main()
