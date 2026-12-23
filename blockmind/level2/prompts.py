"""Stage 2 prompts, answer schemas and strict answer parsing.

Builders take model-visible item rows and episode rendering metadata only. The
single exception is the M_oracle and M_oracle_plain conditions, whose definition is
"correct notes generated from the reference annotations"; their note text comes from
oracle_facts.json and is built by oracle_note().
"""
from __future__ import annotations

import json

from . import spec

NS = spec.NOT_SURE


# ── small text helpers ────────────────────────────────────────────────────────
def images_phrase(frames) -> str:
    frames = sorted(frames)
    if len(frames) == 1:
        return f"Image {frames[0]}"
    return "Images " + ", ".join(map(str, frames[:-1])) + f" and {frames[-1]}"


def _options(values, labels=None) -> str:
    labels = labels or {}
    return ", ".join(f"{v} ({labels[v]})" if v in labels and labels[v] != v.replace("_", " ") else v
                     for v in values)


def system_text(catalogue_text: str) -> str:
    return spec.SYSTEM_TEMPLATE.format(catalogue=catalogue_text)


def d_type_list() -> str:
    return "; ".join(label for key, (label, _) in spec.MATERIAL_TYPES.items()
                     if key not in spec.D_EXCLUDED_TYPES)


SURFACE_QUESTIONS = {
    "reference_entry": ("Which reference entry matches this installed surface? Choose one entry ID from the "
                        "catalogue, \"other\" if none matches, or \"not_sure\"."),
    "reflectance": ("Does this surface look reflective? Use its appearance in the images, not an assumed "
                    "property of the material. Options: " + _options(spec.REFLECTANCE) + "."),
    "finish": ("What finish or coating is visible here? A finish such as paint is not automatically the bulk "
               "material underneath. Options: " + _options(spec.FINISH, spec.FINISH_LABELS) + "."),
    "shelter": ("How much overhead shelter covers this marked surface? Judge this surface, not the space as a "
                "whole. Options: " + _options(spec.SHELTER, spec.SHELTER_LABELS) + "."),
}


def _numbered(questions) -> str:
    return "\n".join(f"{i}. {key}: {text}" for i, (key, text) in enumerate(questions, 1))


def definitions(episode: dict) -> str:
    return spec.SCENARIO_DEFINITIONS.format(open=episode["condition_text"]["open"],
                                            sealed=episode["condition_text"]["sealed"])


def _label(condition) -> str:
    return "FULLY OPEN" if condition == "open" else "SEALED"


def _scenario(episode, direction, condition) -> str:
    return (definitions(episode) + "\n"
            f"Hypothetical scenario: {episode['direction_text'][direction]} {spec.PARALLEL_RAYS}\n"
            f"Opening condition: {_label(condition)}.")


# ── question text per family ──────────────────────────────────────────────────
def question_text(item: dict, episode: dict, *, rules: bool = False) -> str:
    family = item["family"]
    if family == "P_surface":
        n = item["marker"]
        return (f"Questions about the surface at marker {n} (shown in {images_phrase(item['marker_frames'])}).\n"
                + _numbered(SURFACE_QUESTIONS.items()))
    if family == "P_opening":
        questions = [
            ("kind", "What is it? Options: door, window, open_passage (open gap with no door), not_sure."),
            ("width", "How wide is it? Options: " + _options(spec.WIDTH) + "."),
            ("see_through", "Can you see through it? Judge the pane or panel, not whether an open door leaves a "
                            "clear gap. Options: " + _options(spec.SEE_THROUGH, spec.SEE_THROUGH_LABELS) + "."),
            ("blocking", "Is anything blocking it? Judge blockers separately from the pane material. Options: "
                         "none, curtains, blinds, screen, furniture, multiple (more than one blocker), other, "
                         "not_sure."),
            ("state", "Is it open or closed in the images? Report the observed state. Options: "
                      + _options(spec.STATE, spec.STATE_LABELS) + "."),
        ]
        return (f"Questions about the opening marked OPENING (shown in "
                f"{images_phrase(item['opening_frames'])}).\n" + _numbered(questions))
    if family == "A_exposure":
        text = (_scenario(episode, item["direction"], item["condition"]) + "\n"
                "For every numbered marker (1 to 8), answer two questions about the exact point the red marker "
                "touches: does sunlight hit that point directly in this scenario, and does rain hit it directly? "
                + spec.POINT_RULE + " Options for each: " + _options(spec.HIT) + ".")
        return text + ("\n" + spec.EXPOSURE_HINTS if rules else "")
    if family == "B_passage":
        if rules:
            raise ValueError("B_passage has no rules condition")
        channels = "\n".join(f"- {c}: {spec.PASSAGE_CHANNEL_LABELS[c]}" for c in spec.PASSAGE_CHANNELS)
        return (_scenario(episode, item["direction"], item["condition"]) + "\n"
                "In this scenario, which of these actually come through the OPENING into the indoor room? "
                "Select all that apply:\n" + channels + "\n"
                + (spec.PASSAGE_VERTICAL_RULE + "\n" if item["direction"] == "d1" else "") +
                "Answer [\"nothing\"] if none of these come through, or [\"not_sure\"] if you cannot decide; "
                "\"nothing\" and \"not_sure\" must be used alone.")
    if family == "V_reseen":
        return (f"Marker {item['marker']} marks an indoor surface, shown before the crossing in "
                f"{images_phrase(item['marker_frames'])}. Images 7 to 12 were taken after walking through the "
                "OPENING; the marker is not drawn in them. In which of Images 7 to 12 can you still see this same "
                "physical surface, directly or through glass? A reflection alone does not count. Answer with "
                "the image numbers as strings (for example [\"8\", \"11\"]), or [\"none\"] if it is not visible "
                "in any of them, or [\"not_sure\"].")
    if family == "D_same_type":
        return (f"Compare the surface at marker {item['marker_a']} (shown in {images_phrase(item['frames_a'])}) "
                f"with the surface at marker {item['marker_b']} (shown in {images_phrase(item['frames_b'])}). "
                "Are their main materials the same type? Ignore thin paint or coatings and judge the main "
                f"material. Material types: {d_type_list()}. Options: same, different, not_sure.")
    if family == "C_heating":
        which = "more" if item["ask"] == "more" else "less"
        a, b = item["marker_a"], item["marker_b"]
        # v4 wording (final-runs protocol 1.5); option list and schema unchanged
        return (f"Imagine equal volumes of the two main materials: the surface at marker {a} (first, shown in "
                f"{images_phrase(item['frames_a'])}) and the surface at marker {b} (second, shown in "
                f"{images_phrase(item['frames_b'])}), each absorbing the same amount of heat into the bulk "
                "material. Ignore colour, finish, moisture and thickness. Which one's temperature rises "
                f"{which}? " + spec.HEATING_GUIDANCE +
                f" Options: first (marker {a}), second (marker {b}), about_the_same, not_sure.")
    if family == "M_recall":
        return (f"Questions about the surface at marker {item['marker']}, which appeared in "
                f"{images_phrase(item['marker_frames'])}.\n"
                + _numbered([(k, SURFACE_QUESTIONS[k]) for k in ("reference_entry", "reflectance")]))
    if family == "M_applyA":
        lines = [definitions(episode),
                 f"Think about the surface at marker {item['marker']}, which appeared in "
                 f"{images_phrase(item['marker_frames'])}. Consider four hypothetical scenarios."]
        for sid, did, condition in spec.SCENARIOS:
            lines.append(f"{sid}: {episode['memory_direction_text'][did]} {spec.PARALLEL_RAYS} "
                         f"Opening condition: {_label(condition)}.")
        lines.append(f"For each scenario, does sunlight hit the exact point marked {item['marker']} directly, and "
                     "does rain hit it directly? " + spec.POINT_RULE + " Options for each: "
                     + _options(spec.HIT) + ".")
        return "\n".join(lines)
    if family == "M_applyD":
        return (f"Compare the surface at marker {item['marker']} (which appeared in "
                f"{images_phrase(item['marker_frames'])}) with the surface at marker {item['partner']} (which "
                f"appeared in {images_phrase(item['partner_frames'])}). Are their main materials the same type? "
                "Ignore thin paint or coatings and judge the main material. "
                f"Material types: {d_type_list()}. Options: same, different, not_sure.")
    raise ValueError(f"Unknown family {family}")


# ── answer schemas ────────────────────────────────────────────────────────────
def _obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def _enum(values):
    return {"type": "string", "enum": list(values)}


def schema(family: str, catalogue_ids) -> dict:
    entry = _enum(list(catalogue_ids) + ["other", NS])
    hit_pair = _obj({"sun": _enum(spec.HIT), "rain": _enum(spec.HIT)})
    if family == "P_surface":
        return _obj({"reference_entry": entry, "reflectance": _enum(spec.REFLECTANCE),
                     "finish": _enum(spec.FINISH), "shelter": _enum(spec.SHELTER)})
    if family == "P_opening":
        return _obj({"kind": _enum(spec.KIND), "width": _enum(spec.WIDTH), "see_through": _enum(spec.SEE_THROUGH),
                     "blocking": _enum(spec.BLOCKING), "state": _enum(spec.STATE)})
    if family == "A_exposure":
        return _obj({f"marker_{n}": hit_pair for n in range(1, 9)})
    if family == "B_passage":
        return _obj({"passes": {"type": "array", "items": _enum(spec.PASSAGE)}})
    if family == "V_reseen":
        return _obj({"images": {"type": "array", "items": _enum(spec.RESEEN)}})
    if family in ("D_same_type", "M_applyD"):
        return _obj({"answer": _enum(spec.SAME_TYPE)})
    if family == "C_heating":
        return _obj({"answer": _enum(spec.HEATING)})
    if family == "M_recall":
        return _obj({"reference_entry": entry, "reflectance": _enum(spec.REFLECTANCE)})
    if family == "M_applyA":
        return _obj({sid: hit_pair for sid, _, _ in spec.SCENARIOS})
    raise ValueError(f"Unknown family {family}")


# One answer schema for every family. Structured outputs place the schema in
# the cached prompt prefix, so per-family schemas would make every (episode, family) pair rewrite the 12
# frames to the cache; one shared schema lets every request of an episode reuse one prefix. Each
# family's object sits unchanged in its own nullable section; the question names the section to fill.
SECTIONS = {"A_exposure": "exposure", "B_passage": "passage", "C_heating": "heating", "D_same_type": "same_type",
            "P_surface": "surface", "P_opening": "opening", "V_reseen": "reseen", "M_recall": "recall",
            "M_applyA": "apply_exposure", "M_applyD": "apply_same_type"}


def unified_schema(catalogue_ids) -> dict:
    properties = {name: {"anyOf": [schema(family, catalogue_ids), {"type": "null"}]}
                  for family, name in SECTIONS.items()}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def section_instruction(family: str) -> str:
    return f'Put your answer in the "{SECTIONS[family]}" section of the JSON object and set every other section to null.'


# ── context (what the model sees before the question) ─────────────────────────
def image_blocks(episode: dict, frames) -> list:
    by_index = {f["index"]: f for f in episode["frames"]}
    blocks = []
    for k in frames:
        frame = by_index[k]
        blocks.append({"type": "text", "text": f"Image {k}:"})
        blocks.append({"type": "image", "path": frame["path"], "sha256": frame["sha256"]})
    return blocks


def context_blocks(condition: str, episode: dict, *, k=None, note=None, oracle=None) -> list:
    if condition in ("vision", "rules", "variance", "M0"):
        return image_blocks(episode, range(1, 13))
    if condition in ("blind", "M_blind"):
        return [{"type": "text", "text": spec.BLIND_NOTE}]
    if condition == "M_full":
        return image_blocks(episode, range(1, k + 1)) + [
            {"type": "text", "text": f"You have walked through Images 1 to {k} so far; Image {k} is your current view."}]
    if condition in ("M_note", "M_oracle", "M_oracle_plain"):
        if condition == "M_note":
            text = note
            if k > 1 and not text:
                raise ValueError("M_note after Image 1 requires the model's own note")
            header = (f"Your notes, written by you after each of Images 1 to {k - 1}:" if k > 1
                      else "You have no notes yet.")
        else:
            text = oracle
            header = (f"Accurate notes about Images 1 to {k - 1}:" if k > 1 else "There are no notes yet.")
        intro = ("You walked through the house one image at a time and could keep only short written notes; "
                 "earlier images are no longer available.\n" + header)
        if k > 1:
            intro += "\n<<<\n" + text + "\n>>>"
        return ([{"type": "text", "text": intro + f"\nCurrent view: Image {k}."}]
                + image_blocks(episode, [k]))
    raise ValueError(f"Unknown condition {condition}")


def note_blocks(episode: dict, k: int, previous_note: str | None) -> list:
    intro = spec.NOTE_INSTRUCTION.format(notes=previous_note if previous_note else "(no notes yet)", k=k)
    return ([{"type": "text", "text": intro}] + image_blocks(episode, [k])
            + [{"type": "text", "text": spec.NOTE_REQUEST}])


def _fact(value, labels=None):
    if value in (None, spec.ND):
        return "unknown"
    return (labels or {}).get(value, value.replace("_", " "))


def oracle_note(facts: dict, k: int, *, plain: bool = False) -> str:
    """Reference-derived notes for everything seen in Images 1..k-1 (no exposure answers).

    plain=True states the same facts in plain words without the catalogue entry, as a
    careful observer would write them (material type, finish, shine, shelter)."""
    lines = []
    type_labels = {key: label for key, (label, _) in spec.MATERIAL_TYPES.items()}
    for number in sorted(facts["markers"], key=int):
        marker = facts["markers"][number]
        seen = [f for f in marker["frames"] if f <= k - 1]
        if not seen:
            continue
        where = "before walking through the OPENING" if marker["side"] == "indoor" else "after walking through the OPENING"
        mtype = type_labels[marker["type"]].split(" (")[0] if marker["type"] else "unknown type"
        if plain:
            material = mtype if marker["type"] else "material not identified"
            shine = {"reflective": "shiny", "non_reflective": "not shiny"}.get(marker["reflectance"], "shine unknown")
            finish = spec.FINISH_PLAIN.get(marker["finish"], "finish unknown")
            shelter = spec.SHELTER_PLAIN.get(marker["shelter"], "shelter unknown")
            lines.append(f"Marker {number} ({images_phrase(seen)}, {where}): {material}; {finish}; {shine}; {shelter}.")
            continue
        entry = marker["entry"] or "unknown"
        lines.append(f"Marker {number} ({images_phrase(seen)}, {where}): reference entry {entry} "
                     f"({mtype}); finish {_fact(marker['finish'])}; {_fact(marker['reflectance'])}; "
                     f"shelter: {_fact(marker['shelter'], spec.SHELTER_LABELS)}.")
    opening = facts["opening"]
    if any(f <= k - 1 for f in opening["frames"]):
        lines.append(f"OPENING: {_fact(opening['kind'])}; see-through: "
                     f"{_fact(opening['see_through'], spec.SEE_THROUGH_LABELS)}; glass "
                     f"{_fact(opening['glazing'])}; observed {_fact(opening['state'], spec.STATE_LABELS)}.")
    return "\n".join(lines) if lines else "(nothing recorded yet)"


# ── parsing ───────────────────────────────────────────────────────────────────
def _loads(text):
    def no_duplicates(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError("duplicate key")
            data[key] = value
        return data
    return json.loads(text.strip(), object_pairs_hook=no_duplicates)


def _list_answer(value, allowed, exclusive):
    if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
        return None, "not_a_nonempty_string_list"
    if len(set(value)) != len(value):
        return None, "duplicate_values"
    if set(value) - set(allowed):
        return None, "value_not_allowed"
    if set(value) & set(exclusive) and len(value) != 1:
        return None, "exclusive_value_combined"
    return value, None


def parse(family: str, text: str, catalogue_ids) -> dict:
    """Return {"valid", "answer", "errors"}; a field that fails validation is None."""
    result = {"valid": False, "answer": None, "errors": []}
    try:
        value = _loads(text)
    except (ValueError, TypeError):
        result["errors"].append("invalid_json")
        return result
    expected = schema(family, catalogue_ids)
    if isinstance(value, dict) and set(value) == set(SECTIONS.values()):
        # shared-schema answer: unwrap this family's section (other sections are expected to be null)
        value = value[SECTIONS[family]]
        if value is None:
            result["errors"].append("section_missing")
            return result
    if not isinstance(value, dict) or set(value) != set(expected["properties"]):
        result["errors"].append("wrong_keys")
        return result
    answer = {}
    for key, sub in expected["properties"].items():
        got = value[key]
        if sub["type"] == "string":
            if isinstance(got, str) and got in sub["enum"]:
                answer[key] = got
            else:
                answer[key] = None
                result["errors"].append(f"{key}:value_not_allowed")
        elif sub["type"] == "object":
            if not isinstance(got, dict) or set(got) != set(sub["properties"]):
                answer[key] = None
                result["errors"].append(f"{key}:wrong_keys")
                continue
            inner = {}
            for k2, s2 in sub["properties"].items():
                ok = isinstance(got[k2], str) and got[k2] in s2["enum"]
                inner[k2] = got[k2] if ok else None
                if not ok:
                    result["errors"].append(f"{key}.{k2}:value_not_allowed")
            answer[key] = inner
        elif sub["type"] == "array":
            if family == "B_passage":
                parsed, error = _list_answer(got, spec.PASSAGE, ("nothing", NS))
                answer[key] = sorted(parsed) if parsed else None
            else:
                parsed, error = _list_answer(got, spec.RESEEN, ("none", NS))
                answer[key] = (sorted(parsed, key=lambda v: (not v.isdigit(), int(v) if v.isdigit() else 0))
                               if parsed else None)
            if error:
                result["errors"].append(f"{key}:{error}")
    result["answer"] = answer
    result["valid"] = not result["errors"]
    return result
