"""Frozen Stage 2 specification: option values, wording and material classes.

Every option list mirrors the Level 2 annotation form annotator_1 answered
(data/annotation_tasks/stage2/full-core.js). "not_determinable" in their export becomes
"not_sure" in model answers; a reference "not_determinable" is never scored.
Changing anything here changes PROMPT_VERSION and therefore the run identity.

The scenario definitions the annotator saw (glass, sealed, absent closure) are part of every
question; exposure is asked per marked point with parallel rays; passage, finish and heating
options carry definitions; "from above" is vertical for both sun and rain; cover rule (slats,
lattice and clear roofs pass sun and stop rain from above); B counts a vertical ray as coming
through when it reaches the outdoor floor in front of the opening; polished excludes varnished
wood; C names the markers in its options, with order-swapped twins; thinking is the primary
condition, with repeated samples; the site's scene and marker gates apply.
"""
from __future__ import annotations

PROMPT_VERSION = "l2-pilot-v4"   # a label, part of every request id
ND = "not_determinable"
NOT_SURE = "not_sure"

# ── conditions ────────────────────────────────────────────────────────────────
L2_FAMILIES = ("P_surface", "P_opening", "A_exposure", "B_passage", "V_reseen",
               "D_same_type", "C_heating")
MEMORY_FAMILIES = ("M_recall", "M_applyA", "M_applyD")
# v3: every form rule is now a scenario definition, so the rules condition is retired.
RULES_FAMILIES = ()
# Thinking-on repeats (temperature must stay at the API default of 1 with thinking).
THINKING_FAMILIES = ("A_exposure", "B_passage", "C_heating")
THINKING_BUDGET = 4000
THINKING_SAMPLES = 3          # thinking runs at temperature 1: repeat and report the spread

# L2 conditions: all 12 frames (vision), text only (blind), all frames plus reasoning
# hints (rules), temperature-1 repeats of vision (variance) and thinking-on (thinking).
# Memory conditions: M0 all frames, M_full frames 1..k, M_note own notes + frame k,
# M_oracle_plain reference facts in plain words + frame k, M_oracle reference notes with
# catalogue entries + frame k, M_blind text only.
L2_CONDITIONS = ("blind", "vision", "rules", "variance", "thinking")
MEMORY_CONDITIONS = ("M_blind", "M0", "M_full", "M_note", "M_oracle_plain", "M_oracle")
# Thinking runs last: a provider refusal there cannot block the other phases.
PHASES = ("blind", "vision", "memory", "variance", "thinking")
VARIANCE_SAMPLES = 3
VARIANCE_FRACTION = 0.20
DEV_EPISODES = ("scene_003_1LXtFkjw3qL_O265", "scene_004_1LXtFkjw3qL_O162")
B_QC_EXCLUDED = {"scene_003_1LXtFkjw3qL_O265":
                 "Opening marked opaque with no glazing, yet sunlight/visible light pass when sealed"}

# The site's own readiness gates (full-core.js sceneValid and identity_certified).
# A scene failing a gate keeps only its material and opening items; a marker failing
# its identity checks is never scored.
SCENE_GATES = (("answers", "scene", "crossing_valid"), ("answers", "scene", "canonical_context_clear"),
               ("answers", "boundary", "object_identity_correct"), ("checks", "indoor_region_correct"),
               ("checks", "exterior_region_correct"))
MARKER_GATES = ("anchor_correct", "same_surface_across_frames")
TRANSITION_FAMILIES = ("A_exposure", "B_passage", "V_reseen", "M_recall", "M_applyA", "M_applyD")
# Volumetric heat capacity classes, frozen in material_hierarchy_v2_7 header.scored_dimensions.
VHC_BOUNDARIES = "low <0.72; medium 0.72-1.90; high >1.90"

# ── answer options (values, then labels shown to the model) ───────────────────
REFLECTANCE = ("reflective", "non_reflective", NOT_SURE)
FINISH = ("untreated", "painted", "coated_sealed", "glazed", "polished", "fabric",
          "composite", "other", NOT_SURE)
# Definitions shown with the finish options (labels only on the form; checked against
# the annotator's usage: plain glass is "untreated", glaze is on tile).
FINISH_LABELS = {
    "untreated": "bare material with no visible coating, such as raw wood, bare concrete, brick, stone or plain glass",
    "painted": "opaque paint that hides the material underneath",
    "coated_sealed": "a clear or thin coating through which the material still shows, such as varnish, lacquer or sealer",
    "glazed": "ceramic glaze on tile or brick, not window glass",
    "polished": ("the material itself ground or buffed to a shine (stone, concrete, metal), with no added coating; "
                 "varnished or lacquered wood is coated_sealed"),
    "fabric": "textile covering",
    "composite": "factory-made laminate or composite panel surface",
    "other": "none of the above",
    NOT_SURE: "not sure",
}
SHELTER = ("overhead", "slats_lattice", "none", "partial", NOT_SURE)
SHELTER_LABELS = {"overhead": "solid roof / overhang", "slats_lattice": "slats or lattice, partial",
                  "none": "open sky", "partial": "other partial cover", NOT_SURE: "not sure"}
FINISH_PLAIN = {"untreated": "bare, no coating", "painted": "painted", "coated_sealed": "clear-coated or sealed",
                "glazed": "glazed", "polished": "polished", "fabric": "fabric-covered", "composite": "laminate or composite finish",
                "other": "other finish"}
SHELTER_PLAIN = {"overhead": "under a solid roof or overhang", "slats_lattice": "under slats or lattice",
                 "none": "open to the sky", "partial": "under other partial cover"}
KIND = ("door", "window", "open_passage", NOT_SURE)
WIDTH = ("single_door", "double_door", "wide_glass_wall", NOT_SURE)
SEE_THROUGH = ("clear", "obscured", "opaque", NOT_SURE)
SEE_THROUGH_LABELS = {"clear": "clear glass", "obscured": "frosted / tinted / patterned",
                      "opaque": "solid (can't see through)", NOT_SURE: "not sure"}
BLOCKING = ("none", "curtains", "blinds", "screen", "furniture", "multiple", "other", NOT_SURE)
STATE = ("open", "closed", "ajar", "no_closure", NOT_SURE)
STATE_LABELS = {"open": "open", "closed": "closed", "ajar": "partly open",
                "no_closure": "no door or closure exists", NOT_SURE: "not sure"}
HIT = ("hit", "not_hit", NOT_SURE)
PASSAGE = ("sunlight", "rain", "air", "visible_light", "nothing", NOT_SURE)
PASSAGE_CHANNELS = ("sunlight", "rain", "air", "visible_light")
EXTERIOR_IMAGES = ("7", "8", "9", "10", "11", "12")
RESEEN = EXTERIOR_IMAGES + ("none", NOT_SURE)
SAME_TYPE = ("same", "different", NOT_SURE)
HEATING = ("first", "second", "about_the_same", NOT_SURE)
SCENARIOS = (("S1", "d1", "open"), ("S2", "d1", "sealed"), ("S3", "d2", "open"), ("S4", "d2", "sealed"))

# Detailed door kinds from older form versions collapse to "door", as in the form.
DOOR_KINDS = {"door", "hinged_door", "sliding_door", "folding_door", "garage_door", "gate"}

# ── coarse material types (frozen before any model call) ──────────────────────
# Used for scoring material at type level, for D (same type?) and in the prompt.
# Mapped per catalogue ID because some catalogue families are mixed
# (exterior_cladding holds clay tile, EIFS, painted metal ...).
MATERIAL_TYPES = {
    "wood_bamboo": ("wood or bamboo (solid wood, engineered wood, MDF, decking, bamboo)", (
        "engineered_wood", "hardwood_maple", "hardwood_oak", "mdf", "softwood_pine",
        "softwood_spruce", "glulam", "cross_laminated_timber_clt", "tropical_hardwood_ipe",
        "tropical_hardwood_merbau", "tropical_hardwood_teak", "thermally_modified_wood",
        "charred_wood_shou_sugi_ban", "timber_decking", "bamboo_finish", "bamboo_structural",
        "woven_bamboo_panel")),
    "glass": ("glass (clear, frosted, tinted, mirror, glass block)", (
        "glass_clear_float", "glass_curtain_wall", "glass_frosted", "glass_tempered",
        "glass_tinted", "mirror_reflective_glass", "glass_block")),
    "metal": ("metal (aluminium, steel, metal roofing or cladding)", (
        "aluminum", "stainless_steel", "steel_structural", "aluminum_composite_panel",
        "metal_roofing_copper", "metal_roofing_galvanized", "metal_roofing_zinc",
        "corrugated_metal_tropical", "painted_metal_exterior")),
    "stone": ("natural stone (granite, marble, slate, limestone, gravel)", (
        "stone_flagstone", "stone_granite", "stone_limestone", "stone_marble", "stone_slate",
        "stone_basalt_volcanic_mena", "polished_granite_chinese", "laterite_stone_block",
        "stone_coral_cut", "gravel_crushed_stone")),
    "concrete_cement": ("concrete or cement-based (concrete, fibre-cement board, terrazzo, concrete tile)", (
        "concrete_cast_in_place", "concrete_pavement", "concrete_precast", "aac_block_chinese",
        "exposed_aggregate_concrete", "polished_sealed_concrete_floor", "volcanic_pumice_concrete",
        "coral_aggregate_concrete", "fiber_cement_board", "concrete_roof_tile", "terrazzo_floor",
        "painted_concrete_exterior")),
    "brick_fired_clay": ("brick or fired clay (brick, clay roof tile)", (
        "brick_clay_facing", "brick_exterior_masonry", "chinese_gray_brick_qingzhuan",
        "uk_dense_engineering_brick", "clay_brick_tropical", "brick_sand_lime_calcium_silicate",
        "clay_roof_tile", "kawara_tile_japanese", "chinese_glazed_roof_tile")),
    "ceramic_tile": ("ceramic or porcelain tile", (
        "ceramic_tile_glazed", "ceramic_tile_porcelain", "ceramic_tile_unglazed", "zellige_mosaic_tile")),
    "earth": ("earth (adobe, rammed earth, cob, mud plaster, soil)", (
        "adobe", "compressed_earth_block", "cob", "rammed_earth", "stabilised_earth_tile",
        "mudbrick_mesopotamian", "mud_plaster_earthen", "soil_earth")),
    "plaster_gypsum": ("plaster, gypsum board or render", (
        "gypsum_board", "plaster_cement", "plaster_lime", "lime_surkhi_plaster", "tadelakt",
        "gypsum_plaster_juss", "eifs_stucco")),
    "paint_coating": ("paint or thin coating", ("paint_matte", "paint_semigloss", "lime_wash")),
    "textile_soft": ("textile or carpet", ("carpet", "fabric_upholstery", "tatami_mat")),
    "plastic_rubber": ("plastic, vinyl, linoleum or rubber", (
        "vinyl_lvt_linoleum", "rubber_flooring", "natural_linoleum", "vinyl_siding",
        "foam_insulation_exposed")),
    "insulation_cork": ("insulation, acoustic ceiling tile or cork", (
        "mineral_wool_stone_wool", "wood_fiber_insulation_board", "straw_bale", "hempcrete",
        "acoustic_ceiling_tile", "cork")),
    "ground_vegetation_water": ("ground cover, vegetation, asphalt or water", (
        "asphalt_bitumen", "grass_turf", "green_roof", "thatch", "palm_thatch", "water_surface")),
    "other": ("other", ("shoji_screen_washi",)),
}
# Types a D/C question may involve: a painted or unclassifiable surface has no
# well-defined "main material" from the reference alone.
D_EXCLUDED_TYPES = {"paint_coating", "other"}
C_EXCLUDED_ENTRIES = {"paint_matte", "paint_semigloss", "lime_wash",
                      "painted_concrete_exterior", "painted_metal_exterior"}


def material_type_of() -> dict:
    mapping = {}
    for type_id, (_, entries) in MATERIAL_TYPES.items():
        for entry in entries:
            if entry in mapping:
                raise ValueError(f"Material {entry} mapped twice")
            mapping[entry] = type_id
    return mapping


# ── wording ───────────────────────────────────────────────────────────────────
OPENING_LABEL = "OPENING"

SYSTEM_TEMPLATE = (
    "You are taking part in a building-science benchmark.\n"
    "You will see photographs labelled Image 1, Image 2, ... taken in order along one walk "
    "through a house. The walk passes once through one opening (for example a door) between an "
    "indoor space and an outdoor or semi-outdoor space. Numbered red markers point to specific "
    "surfaces; a marker number always refers to the same physical surface. The opening is called "
    "out in yellow with the label OPENING. The OPENING label marks the same single opening wherever it "
    "appears.\n"
    "Answer with the requested JSON only, using exactly the listed option values. Choose "
    "\"not_sure\" only when you cannot decide.\n\n"
    "Reference material catalogue (entry IDs, grouped by material type):\n{catalogue}"
)

BLIND_NOTE = ("The photographs are withheld in this control condition. Answer using only this text; "
              "references to images and markers describe photographs you cannot see.")

# Scenario definitions shown in every condition: the form showed the condition text, the
# glass rule and the absent-closure rule beside every scenario question.
SCENARIO_DEFINITIONS = (
    "Scenario definitions (they apply to every scenario question):\n"
    "- FULLY OPEN: {open}\n"
    "- SEALED: {sealed}\n"
    "- If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
    "answer not_sure for it.\n"
    "- Clear glass lets the direct beam of visible sunlight through; intact glass stops rain.\n"
    "- From above means that both sunlight and rain come straight down, vertically.\n"
    "- Slats, lattice and clear roofs (glass, polycarbonate) let direct sunlight through but stop rain falling "
    "from above; rain arriving sideways still reaches points under slats or lattice.\n"
    "- Use the stated hypothetical direction, not the weather visible in the photographs. All other walls, "
    "roofs and permanent obstacles stay exactly as they are in the photographs.")
PARALLEL_RAYS = ("Sunlight and rain arrive as parallel rays from this same direction everywhere in the scene, "
                 "including at markers far from the opening.")
POINT_RULE = ("Judge that point, not the whole surface: \"hit\" means the straight path from the point back "
              "toward the incoming direction is clear, applying the scenario definitions for glass. If other "
              "parts of the surface are hit but the marked point is not, answer not_hit.")
# Reasoning hints, shown only in the "rules" condition. The form's slats rule said "Not
# sure for rain"; the annotator answered not hit in all 12 such cells, so the hint
# states their practice (pending their confirmation).
EXPOSURE_HINTS = "Hints: For sideways rain, judge the visible path; it is not automatically hit."   # unused in v3
PASSAGE_CHANNEL_LABELS = {
    "sunlight": "direct sunlight arriving from the stated direction",
    "rain": "rain arriving from the stated direction",
    "air": "air moving through the opening, whatever the stated direction",
    "visible_light": "any daylight, including diffuse light from the sky",
}
# A vertical ray never crosses a vertical door plane, so B needs an explicit counting rule.
PASSAGE_VERTICAL_RULE = ("For sun or rain from directly above, count it as coming through the OPENING when it reaches "
                         "the outdoor floor directly in front of the opening without being blocked by a roof, overhang "
                         "or other cover (apply the cover rule above).")
HEATING_GUIDANCE = ("Base your answer on the material you would identify at each marker; you do not need to be "
                    "certain of it. Use not_sure only if you cannot tell what one of the surfaces is made of. "
                    "Choose about_the_same only if the two materials' volumetric heat capacities fall in the same "
                    "class: low (below 0.72 MJ/(m3 K)), medium (0.72 to 1.90) or high (above 1.90).")

DIRECTION_IMAGE_PHRASE = "the marked boundary opening in image {n}"
DIRECTION_ARROW_SENTENCE = "The arrow marks the opening reference, not a ray. "
MEMORY_DIRECTION_PHRASE = "the opening you walked through"

NOTE_INSTRUCTION = (
    "You are walking through the house one image at a time and can keep only short written notes; "
    "earlier images will not be shown to you again.\n"
    "Your notes so far:\n<<<\n{notes}\n>>>\n"
    "New view: Image {k}."
)
NOTE_REQUEST = (
    "Rewrite your notes so they keep everything from the walk so far that could matter for later "
    "questions: each numbered marker you have seen (which surface it is on, its material, finish and "
    "appearance, and whether it is under a roof or open to the sky), the OPENING, and the spaces you "
    "passed through. Keep the notes under 150 words. Reply with the updated notes only."
)
NOTE_MAX_TOKENS = 350

MAX_TOKENS = {"P_surface": 200, "P_opening": 200, "A_exposure": 700, "B_passage": 120,
              "V_reseen": 120, "D_same_type": 60, "C_heating": 60,
              "M_recall": 120, "M_applyA": 400, "M_applyD": 60}
