"""Stage 2 text-only (forced-choice) wording and the helpers that strip stated physics from prompt text."""
from __future__ import annotations
from pathlib import Path
import sys
REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
from blockmind.level2 import dataset as dataset_mod, prompts, runner, spec  # noqa: E402
NS = spec.NOT_SURE
NOHINTS_DEFINITIONS = (
    "Scenario definitions (they apply to every scenario question):\n"
    "- FULLY OPEN: {open}\n"
    "- SEALED: {sealed}\n"
    "- If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
    "answer not_sure for it.\n"
    "- From above means that both sunlight and rain come straight down, vertically.\n"
    "- Use the stated hypothetical direction, not the weather visible in the photographs. All other walls, "
    "roofs and permanent obstacles stay exactly as they are in the photographs.")
NOHINTS_POINT_RULE = ("Judge that point, not the whole surface: \"hit\" means that sunlight (or rain) arriving from the "
                      "stated direction reaches that exact point directly. If other parts of the surface are hit but "
                      "the marked point is not, answer not_hit.")
NOHINTS_VERTICAL = spec.PASSAGE_VERTICAL_RULE.replace(" (apply the cover rule above)", "")
NOHINTS_HEATING = ("Base your answer on the material you would identify at each marker; you do not need to be certain "
                   "of it. Use not_sure only if you cannot tell what one of the surfaces is made of. Choose "
                   "about_the_same only if the two materials store about the same amount of heat per unit volume.")
FORCED_DEFINITIONS = spec.SCENARIO_DEFINITIONS.replace(
    "- If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
    "answer not_sure for it.\n", "")
FORCED_BLIND_NOTE = spec.BLIND_NOTE + " Give your best guess for every question; there is no \"not sure\" option."
FORCED_TEXT = [  # exact phrases of the frozen wording that offer not_sure, and their forced-choice replacement
    ('Answer ["nothing"] if none of these come through, or ["not_sure"] if you cannot decide; "nothing" and '
     '"not_sure" must be used alone.', 'Answer ["nothing"] if none of these come through; "nothing" must be used alone.'),
    ('or ["none"] if it is not visible in any of them, or ["not_sure"].', 'or ["none"] if it is not visible in any of them.'),
    (', "other" if none matches, or "not_sure".', ', or "other" if none matches.'),
    ("Use not_sure only if you cannot tell what one of the surfaces is made of. ", ""),
    ('Choose "not_sure" only when you cannot decide.',
     "Always give your best answer from the listed options; there is no \"not sure\" option."),
    (", not_sure", ""),
]
VARIANTS = {
    "nohints": {"phases": ("thinking",),
                "spec": {"SCENARIO_DEFINITIONS": NOHINTS_DEFINITIONS, "POINT_RULE": NOHINTS_POINT_RULE,
                         "PASSAGE_VERTICAL_RULE": NOHINTS_VERTICAL, "HEATING_GUIDANCE": NOHINTS_HEATING},
                "forced": False},
    "blindforced": {"phases": ("blind",),
                    "spec": {"SCENARIO_DEFINITIONS": FORCED_DEFINITIONS, "BLIND_NOTE": FORCED_BLIND_NOTE},
                    "forced": True},
}


def _strip_text(text):
    for a, b in FORCED_TEXT:
        text = text.replace(a, b)
    if NS in text:
        raise ValueError(f"forced choice: not_sure left in the wording: ...{text[max(0, text.find(NS) - 80):text.find(NS) + 40]}")
    return text


def _strip_schema(schema):
    if isinstance(schema, dict):
        out = {k: _strip_schema(v) for k, v in schema.items()}
        if isinstance(out.get("enum"), list):
            out["enum"] = [e for e in out["enum"] if e != NS]
        return out
    if isinstance(schema, list):
        return [_strip_schema(x) for x in schema]
    return schema
