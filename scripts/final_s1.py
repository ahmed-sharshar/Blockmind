#!/usr/bin/env python3
"""BLOCKMIND final run (2026-12-09), Stage 1: S1-A, S1-P, S1-A2, S1-P2 on every model (open and closed).

Modelled on scripts/l1_v5_open.py, with the decided wording of final_common (docs/BENCHMARK.md) and the
shared model interface scripts/final_backends.py. Nothing in blockmind/ is edited.

  S1-A   one photo with the red ring; material (final_common.S1_MATERIALS: 15 merged options + cannot_tell) and
         reflectance (appearance: glossy highlights or mirror-like reflections); no object name
  S1-P   the bulk substrate's heat_capacity_estimate (MJ/(m3 K), a required number, asked first), thermal_mass (band, with
         the 0.72 / 1.90 cut-offs) and porosity; the review's revised system and user text
  S1-A2 / S1-P2   the same plus a second photograph: the walk frame where the point is a numbered marker (points with
         answers.level2 and a frame other than the anchor, as l1_v5_open.second_view)
Options in a per-point order, random.Random(f"final-s1|{sample_id}|{field}"), cannot_tell last (A and A2 share it).
Answer budget 256 tokens; thinking configurations reason first (S1_REASONING_CAP); sampling per
final_common.TEMPERATURE_POLICY (final_backends).

Data: data/benchmark/stage1/items.jsonl (agent keys); until it exists, the v6 ring points
(data/stage1_points), recorded as such in run.json. Points in qc/removals.json "stage1"
are left out. Splits and subsets from data/benchmark/splits.json (buildings: dev | test; robustness / anchor).

Variants (--variants, comma-separated; one output directory each):
  main                 every condition, single-answer policy
  stability:<r>        rerun r (1, 2, 3) with sampling on; default subset robustness
  paraphrase:<n>       sentence substitutions n (1-based) of robustness/paraphrases.json "S1-A" / "S1-P"; every
                       original must be found; default subset robustness, conditions A, P
  format:<free|json|choice>   the answer-format ablation (run it with a thinking-off and a thinking-on configuration);
                       texts and parse rule from robustness/format_ablation.json; unparseable = wrong
  marker:alt           images robustness/alt_marker/stage1/<sample_id>.png (sha256 from its manifest.json, which must
                       also declare the wording "substitutions", possibly empty); default subset robustness, A, P
  anchor:<start|end>   the anchor subset, single-answer policy (start and end of the run window)
  object:named         (exploratory, added after the freeze) S1-A with their object name: the ring sentence's
                       "The object is not named; ..." becomes OBJECT_NAMED (the item's object_name, the class they picked
                       or typed); default subset robustness, condition A
  material:<r>         (exploratory, added after the freeze) S1-P from their material label alone: text only,
                       no photograph; one request per distinct label (answers.jsonl human_material, lower case, spaces
                       collapsed) of the selected points, rerun r of 3 (main sampling policy); prediction rows expanded to
                       every point with that label (variant "material:given", sample r-1); default all points, condition P
  rotation:<r>         CircularEval (2026-12-10, audit C4): the S1-P / S1-P2 thermal_mass and porosity option lists
                       rotated r places from the main run's per-point order, cannot_tell kept last (as final_s2's
                       rotation:<r>); everything else as main; default subset robustness, conditions P, P2. Both lists
                       have 3 movable options, so rotations 1 and 2 with main (rotation 0) complete them; rotation:3
                       builds no request. Prediction rows: variant "rotation:<r>", experiment S1-P / S1-P2, same item_id
Output: results/stage1/<model>[_freetext|_think]/<variant with ':' -> '_'>/
  requests.jsonl (ledger: a started and a final row per attempt; resumable; request_id = sha256 of the request identity,
  protocol and variant included), predictions.jsonl (final_common.prediction_row; rebuilt from the ledger by every run
  and by `export`), run.json (final_common.RUN_RECORD_FIELDS + settings; a resume with other prompts, data or serving is
  refused).

Strict parser: exactly the required keys (no duplicates); enum values exact; heat_capacity_estimate a finite number
>= 0 (required: null is invalid since the 2026-12-09 dev-trial fix, see final_common under S1_P_TEXT; abstention is
thermal_mass / porosity cannot_tell). In predictions None = invalid field (final_common.PREDICTION_FIELDS).

  $PY scripts/final_s1.py check [--images] [--review PATH]
  $PY -u scripts/final_s1.py run --model glm46v_flash --gpus 1 --port 8711 --split dev --limit 10
  $PY -u scripts/final_s1.py run --model claude-sonnet-5-5 --split test --max-cost 50 [--batch]
  $PY scripts/final_s1.py export --model glm46v_flash [--variants main]
  $PY scripts/final_s1.py status
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import signal
import sys
import threading
import time

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_backends as B  # noqa: E402

OUT_ROOT = C.RESULTS / "stage1"
FINAL_ITEMS, FINAL_ANSWERS = C.S1_DATA / "items.jsonl", C.S1_DATA / "answers.jsonl"
FALLBACK = C.S1_RING
ANSWER_TOKENS = C.S1_ANSWER_TOKENS          # 256, as in v5
CT = C.CT
# condition -> (experiment, family, two photos)
CONDITIONS = {"A": ("S1-A", "A", False), "P": ("S1-P", "P", False), "A2": ("S1-A2", "A", True), "P2": ("S1-P2", "P", True)}
REFLECTANCE = ("reflective", "non_reflective")
THERMAL = ("low", "medium", "high")
POROSITY = ("non-porous", "semi-porous", "porous")
JSON_LINE_A = ("Required JSON structure (replace the placeholders with your selected values):\n"
               + json.dumps({"material": "<one listed material option>", "reflectance": "<one listed reflectance option>"}))
ROBUSTNESS = {"paraphrase": C.ROB_DATA / "paraphrases.json", "format": C.ROB_DATA / "format_ablation.json",
              "marker": C.ROB_DATA / "alt_marker/stage1"}
DEFAULTS = {   # variant kind -> (default conditions, subset)
    "main": (("A", "P", "A2", "P2"), None), "stability": (("A", "P", "A2", "P2"), "robustness"),
    "paraphrase": (("A", "P", "A2", "P2"), "robustness"), "format": (("A", "P"), "robustness"),
    "marker": (("A", "P"), "robustness"), "anchor": (("A", "P", "A2", "P2"), "anchor"),
    "rotation": (("P", "P2"), "robustness"), "object": (("A",), "robustness"), "material": (("P",), None)}
# Exploratory arms added after the freeze (analysis plan deviations log)
OBJECT_NOT_NAMED = "The object is not named; judge everything from the photograph{s}."
OBJECT_NAMED = 'The object is named "{name}"; judge everything else from the photograph{s}.'
assert C.S1_RING_SENTENCE.count(OBJECT_NOT_NAMED) == 1
MATERIAL_SWAPS = (   # material:<r>: (photo wording, material-name wording), each found exactly once in the S1-P request
    ("{ring} The material name is not supplied; infer the bulk substrate and predict its properties.",
     'No photograph is provided. The surface\'s material is named "{label}"; infer the bulk substrate and predict its '
     "properties."),
    ("Choose cannot_tell for a property the photograph does not let you decide.",
     "Choose cannot_tell for a property the material name does not let you decide."),
    ("choose cannot_tell when the photograph does not let you decide.",
     "choose cannot_tell when the material name does not let you decide."))
assert C.S1_P_TEXT.count(MATERIAL_SWAPS[0][0]) == 1 and C.S1_P_TEXT.count(MATERIAL_SWAPS[1][0]) == 1
assert C.S1_SYSTEM_P.count(MATERIAL_SWAPS[2][0]) == 1
ROTATED_FIELDS = ("thermal_mass", "porosity")   # S1-P's rotated lists (3 options + cannot_tell; S1-A is exempt)
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
NUMBER = re.compile(r"[+]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
# Format normalisation (2026-12-10, audit C3; every configuration and answer format): spaces or tabs around a hyphen
# between two letters are removed before a value is matched to its options ("non - porous" -> "non-porous", as Kimi-VL
# writes it). Nothing else is normalised: case, other whitespace, quotes and synonyms still make a value invalid.
HYPHEN_SPACE = re.compile(r"(?<=[A-Za-z])(?:[ \t]+-[ \t]*|-[ \t]+)(?=[A-Za-z])")


def join_hyphens(s):
    return HYPHEN_SPACE.sub("-", s) if isinstance(s, str) else s


def rows(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def now():
    return datetime.now(timezone.utc).isoformat()


# ── data ──────────────────────────────────────────────────────────────────────
class Data:
    """Items (model-visible), the second-view locations and the dataset record."""

    def __init__(self):
        if FINAL_ITEMS.exists():
            self.items_path, self.source = FINAL_ITEMS, "final (data/benchmark/stage1)"
        else:
            self.items_path, self.source = FALLBACK / "items.jsonl", "fallback: v6 ring points (final items not built yet)"
        items = rows(self.items_path)
        self.removed = {}
        if C.QC_REMOVALS.exists():
            self.removed = json.loads(C.QC_REMOVALS.read_text()).get("stage1", {}) or {}
        self.items = [it for it in items if it["sample_id"] not in self.removed]
        for it in self.items:
            p = C.local(it["image_path"])
            it["_image"] = str(p if p.is_absolute() else self.items_path.parent / p)
        # second-view locations (level2: episode, marker, anchor frame). Frozen v6 answers, then the final answers if they
        # carry them (they must agree: a key change never moves a point).
        self.level2 = {}
        for path in (FALLBACK / "answers.jsonl", FINAL_ANSWERS):
            if not path.exists():
                continue
            for r in rows(path):
                l2 = r.get("level2")
                if not l2:
                    continue
                loc = {k: l2[k] for k in ("episode_id", "marker_id", "anchor_frame")}
                old = self.level2.get(r["sample_id"])
                if old and old != loc:
                    raise SystemExit(f"{r['sample_id']}: level2 location differs between {FALLBACK} and {FINAL_ANSWERS}")
                self.level2[r["sample_id"]] = loc
        self.episodes = {e["episode_id"]: e for e in json.loads((C.S2_RING / "episodes.json").read_text())}
        self.sha256 = C.sha256_file(self.items_path)

    def second_view(self, sample_id):
        """(path, sha256, marker number, frame index) of a walk frame showing the same point, or None
        (l1_v5_open.second_view: the first frame other than the anchor in which the marker is drawn)."""
        l2 = self.level2.get(sample_id)
        if not l2:
            return None
        ep = self.episodes.get(l2["episode_id"])
        if not ep or l2["marker_id"] not in ep["markers"]:
            return None
        m = ep["markers"][l2["marker_id"]]
        anchor = int(l2["anchor_frame"][1:])
        others = [k for k in sorted(m["frames"]) if k != anchor]
        if not others:
            return None
        fr = next(f for f in ep["frames"] if f["index"] == others[0])
        return {"path": str(C.S2_RING / fr["path"]), "sha256": fr["sha256"], "number": m["number"], "index": others[0]}

    def record(self):
        return {"items": str(self.items_path), "items_sha256": self.sha256, "source": self.source,
                "qc_removed": len(self.removed), "points": len(self.items),
                "second_views_from": str(C.S2_RING / "episodes.json")}


def select(data, split, subset=None, ids=None, limit=None):
    items = list(data.items)
    if split != "all" or subset:
        if not C.SPLITS.exists():
            raise SystemExit(f"{C.SPLITS} does not exist yet: use --split all with --ids / --limit")
        sp = C.load_splits()
    if split != "all":
        b = sp["buildings"]
        unknown = sorted({it["scene_id"] for it in items} - set(b))
        if unknown:
            raise SystemExit(f"buildings without a split in splits.json: {unknown[:5]}")
        items = [it for it in items if b[it["scene_id"]] == split]
    if subset:
        keep = set(sp[subset]["stage1"])
        lost = keep - {it["sample_id"] for it in data.items}
        if lost:
            print(f"note: {len(lost)} {subset} points are not in the dataset (QC removals?)", flush=True)
        items = [it for it in items if it["sample_id"] in keep]
    if ids:
        keep = set(ids)
        missing = keep - {it["sample_id"] for it in items}
        if missing:
            raise SystemExit(f"--ids not in the selected points: {sorted(missing)[:5]}")
        items = [it for it in items if it["sample_id"] in keep]
    return items[:limit] if limit else items


# ── options, prompts, schemas ─────────────────────────────────────────────────
def shuffled(values, sample_id, field):
    rng = random.Random(f"final-s1|{sample_id}|{field}")
    movable = list(values)
    rng.shuffle(movable)
    return movable + [CT]


def options(sample_id, family):
    if family == "A":
        return {"material": shuffled(C.S1_MATERIALS, sample_id, "material"),
                "reflectance": shuffled(REFLECTANCE, sample_id, "reflectance")}
    return {"thermal_mass": shuffled(THERMAL, sample_id, "thermal_mass"),
            "porosity": shuffled(POROSITY, sample_id, "porosity")}


def rotate_options(opts, r):
    """CircularEval: the S1-P lists of ROTATED_FIELDS rotated r places from the main run's per-point order, cannot_tell
    kept last (final_s2.option_orders' rule). A list takes part while r < its movable options; None when no list does
    (its rotations are complete: rotation 0 = the main run)."""
    out, any_rot = dict(opts), False
    for f in ROTATED_FIELDS:
        movable = [o for o in opts[f] if o != CT]
        if r < len(movable):
            out[f] = movable[r:] + movable[:r] + [CT]
            any_rot = True
    return out if any_rot else None


def schema_for(family, opts):
    if family == "A":
        props = {f: {"type": "string", "enum": v} for f, v in opts.items()}
    else:
        # required number, first (dev-trial fix 2026-12-09: with null allowed first, greedy decoding wrote null and then
        # cannot_tell for every field; final_common, comment under S1_P_TEXT)
        props = {"heat_capacity_estimate": {"type": "number"},
                 **{f: {"type": "string", "enum": v} for f, v in opts.items()}}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def templates(family):
    """(system template, [(user template piece, uses .format)], second-photo template): the final_common wording."""
    if family == "A":
        user = [(C.S1_RING_SENTENCE, True), (C.S1_CATEGORY_DEFINITIONS, False), (C.S1_MATERIAL_LINE, True),
                (C.S1_REFLECTANCE_LINE, True), (C.S1_CANNOT_LINE, False), (JSON_LINE_A, False)]
        return C.S1_SYSTEM_A, user, C.S1_SECOND_PHOTO
    return C.S1_SYSTEM_P, [(C.S1_P_TEXT, True)], C.S1_SECOND_PHOTO


def _placeholders(s):
    return sorted(PLACEHOLDER.findall(s.replace("{{", "").replace("}}", "")))


def render(family, opts, two, marker_number=None, subs=()):
    """(system, user, second) with the substitutions applied. A substitution whose original names a placeholder
    ({options}, {s}, ...) is applied to the template (the replacement must keep the same placeholders); any other to
    the rendered text. Each original must occur exactly once."""
    system_t, pieces, second_t = templates(family)
    pieces = [list(p) for p in pieces]
    late = []
    for sub in subs:
        o, r = sub["original"], sub["replacement"]
        if _placeholders(o):
            if _placeholders(o) != _placeholders(r):
                raise ValueError(f"substitution changes placeholders: {o!r} -> {r!r}")
            total = sum(p[0].count(o) for p in pieces) + system_t.count(o) + second_t.count(o)
            if total != 1:
                raise ValueError(f"substitution original found {total} times in the templates: {o!r}")
            if o in system_t:
                system_t = system_t.replace(o, r)
            elif o in second_t:
                second_t = second_t.replace(o, r)
            else:
                piece = next(p for p in pieces if o in p[0])
                piece[0] = piece[0].replace(o, r)
        else:
            late.append(sub)
    fill = {"s": "s" if two else "", "ring": C.S1_RING_SENTENCE.format(s="s" if two else "")}
    if family == "A":
        vals = [{"s": fill["s"]}, None, {"options": ", ".join(opts["material"])},
                {"options": ", ".join(opts["reflectance"])}, None, None]
    else:
        vals = [{"ring": fill["ring"], "tm_options": ", ".join(opts["thermal_mass"]),
                 "po_options": ", ".join(opts["porosity"])}]
    user = "\n".join(t.format(**v) if fmt else t for (t, fmt), v in zip(pieces, vals))
    system = system_t
    second = second_t.format(n=marker_number) if two else None
    for sub in late:
        o, r = sub["original"], sub["replacement"]
        total = system.count(o) + user.count(o) + (second.count(o) if second else 0)
        if total != 1:
            raise ValueError(f"substitution original found {total} times in the rendered prompt: {o!r}")
        if o in system:
            system = system.replace(o, r)
        elif o in user:
            user = user.replace(o, r)
        else:
            second = second.replace(o, r)
    return system, user, second


# ── strict parser ─────────────────────────────────────────────────────────────
def _pairs(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def _no_constant(name):
    raise ValueError(f"non-finite number {name}")


def _value(value, prop):
    """The parsed field value: an option or a number, or None (invalid; null is not a number)."""
    if "enum" in prop:
        value = join_hyphens(value)
        return value if isinstance(value, str) and value in prop["enum"] else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return value


def parse_answer(text, schema, mode="json", free=False):
    """(answer, valid). mode json (the main runs): one JSON object with exactly the required keys (free: the object is
    taken from the text by final_common.json_from_text: the frozen extract_json_object, code fences stripped, and when
    that is not valid JSON the span from the first '{' to the last '}', so an object followed by a stray fence is kept).
    free / choice: the format ablation's rule (final_robustness.parse_answer). lines / keyed_lines: one value per line
    in field order / 'field: value' lines, exact values (kept for other format files). In every mode the one format
    normalisation is join_hyphens on option values (2026-12-10: "non - porous" -> "non-porous"); nothing else is
    normalised or matched loosely."""
    props = schema["properties"]
    fields = list(props)
    bad = {f: None for f in fields}
    text = text or ""
    if mode == "json":
        try:
            value = json.loads(C.json_from_text(text) if free else text, object_pairs_hook=_pairs,
                               parse_constant=_no_constant)
        except (ValueError, TypeError, RecursionError):
            return bad, False
        if not isinstance(value, dict) or set(value) != set(fields):
            return bad, False
        answer = {f: _value(value[f], props[f]) for f in fields}
    elif mode in ("free", "choice"):
        # the format ablation's own rule (final_robustness.parse_answer, described in format_ablation.json parse_rules),
        # plus this runner's number rule (finite, >= 0) so a value is valid or not the same way in every cell
        import final_robustness
        spec = [(f, props[f]["enum"] if "enum" in props[f] else "number") for f in fields]
        # join_hyphens on the text: it touches only letter-hyphen-letter spans, never a number, key or line break
        got = final_robustness.parse_answer(mode, join_hyphens(text), spec)
        answer = {}
        for f in fields:
            v = got["answer"][f]
            if f in got["invalid"]:
                answer[f] = None
            elif "enum" in props[f]:
                answer[f] = v
            else:
                answer[f] = _value(v, props[f])
    elif mode in ("lines", "keyed_lines"):
        lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
        if len(lines) != len(fields):
            return bad, False
        if mode == "keyed_lines":
            pairs = [l.split(":", 1) for l in lines]
            if any(len(p) != 2 for p in pairs):
                return bad, False
            got = {}
            for k, v in pairs:
                k = k.strip()
                if k in got or k not in props:
                    return bad, False
                got[k] = v.strip()
            raw = [got[f] for f in fields]
        else:
            raw = lines
        answer = {}
        for f, tok in zip(fields, raw):
            if "enum" in props[f]:
                answer[f] = _value(tok, props[f])
            elif NUMBER.fullmatch(tok):
                answer[f] = _value(float(tok), props[f])
            else:
                answer[f] = None
    else:
        raise ValueError(f"unknown parse mode {mode}")
    return answer, all(v is not None for v in answer.values())


# ── variants ──────────────────────────────────────────────────────────────────
def parse_variant(v):
    kind, _, arg = v.partition(":")
    if kind == "main" and not arg:
        return kind, None
    if kind in ("stability", "paraphrase") and arg.isdigit() and int(arg) >= 1:
        return kind, int(arg)
    if kind == "format" and arg in ("free", "json", "choice"):
        return kind, arg
    if kind == "marker" and arg == "alt":
        return kind, arg
    if kind == "anchor" and arg in ("start", "end"):
        return kind, arg
    if kind == "rotation" and arg in ("1", "2", "3"):
        return kind, int(arg)
    if kind == "object" and arg == "named":
        return kind, arg
    if kind == "material" and arg in ("1", "2", "3"):
        return kind, int(arg)
    raise SystemExit(f"unknown variant {v!r} (main | stability:<r> | paraphrase:<n> | format:<free|json|choice> | "
                     "marker:alt | anchor:<start|end> | rotation:<1-3> | object:named | material:<1-3>)")


def _subs_list(value):
    if value is None:
        return []
    if isinstance(value, dict) and "original" in value:
        value = [value]
    if isinstance(value, dict):
        value = value.get("substitutions", [])
    out = []
    for s in value:
        if set(s) - {"original", "replacement", "note"} or not {"original", "replacement"} <= set(s):
            raise SystemExit(f"substitution entries need exactly original / replacement: {s}")
        out.append({"original": s["original"], "replacement": s["replacement"]})
    return out


class Variant:
    """Everything a variant changes: texts, images, sampling, answer format, parse rule and answer budget.

    The robustness inputs are read as scripts/final_robustness.py writes them:
      paraphrases.json     {experiment: {"paraphrases": [{"id": "p<n>", "substitutions": [{original, replacement}]}]}}
                           for S1-A, S1-P, S1-A2, S1-P2; applied to the rendered user text blocks (system unchanged) with
                           final_robustness.apply_paraphrase (every original must be found)
      format_ablation.json stage1[S1-A | S1-P]: "replaces" {system_sentence, user_line} -> formats[fmt] {...}, each
                           replaced exactly once; design.answer_budgets.stage1[fmt]; free / choice parsed with
                           final_robustness.parse_answer, json with this runner's strict parser (as the main run)
      alt_marker/stage1/manifest.json  images {sample_id: {path, sha256}}; the marker words: its "substitutions", else
                           final_robustness.MARKER_WORD (whole-word "red" -> "blue") on every text"""

    def __init__(self, name, thinking):
        self.name = name
        self.kind, self.arg = parse_variant(name)
        self.thinking = thinking
        self.sampling = "default" if self.kind == "stability" else "greedy"
        self.subs = {"S1-A": [], "S1-P": []}                       # render-time substitutions (marker manifest only)
        self.paraphrase = {}                                       # experiment -> substitutions on the user blocks
        self.format = {}                                           # S1-A / S1-P -> {"system": (old, new), "user": ...}
        self.answer_format = {"S1-A": "json", "S1-P": "json"}     # json (grammar) | free | choice
        self.parse = {"S1-A": "json", "S1-P": "json"}
        self.answer_tokens = {"S1-A": ANSWER_TOKENS, "S1-P": ANSWER_TOKENS}
        self.images, self.source = None, {}
        self.rotation = self.arg if self.kind == "rotation" else 0
        self.sample = self.arg - 1 if self.kind == "material" else 0     # material:<r> rows are sample r-1 of one arm
        self.regex = []                                            # (pattern, replacement) on the rendered texts
        if self.kind == "paraphrase":
            spec = json.loads(ROBUSTNESS["paraphrase"].read_text())
            for exp in ("S1-A", "S1-P", "S1-A2", "S1-P2"):
                entry = next((e for e in spec[exp]["paraphrases"] if e["id"] == f"p{self.arg}"), None)
                if entry is None or not entry["substitutions"]:
                    raise SystemExit(f"{ROBUSTNESS['paraphrase']}: no paraphrase p{self.arg} for {exp}")
                self.paraphrase[exp] = _subs_list(entry["substitutions"])
            self.source = {"file": str(ROBUSTNESS["paraphrase"]), "sha256": C.sha256_file(ROBUSTNESS["paraphrase"])}
        elif self.kind == "format":
            spec = json.loads(ROBUSTNESS["format"].read_text())
            for key in ("S1-A", "S1-P"):
                entry = spec["stage1"][key]
                old, new = entry["replaces"], entry["formats"][self.arg]
                self.format[key] = {"system": (old["system_sentence"], new["system_sentence"]),
                                    "user": (old["user_line"], new["user_line"])}
                self.answer_format[key] = self.arg
                self.parse[key] = "json" if self.arg == "json" else self.arg
                self.answer_tokens[key] = int(spec["design"]["answer_budgets"]["stage1"][self.arg])
            self.source = {"file": str(ROBUSTNESS["format"]), "sha256": C.sha256_file(ROBUSTNESS["format"])}
        elif self.kind == "marker":
            manifest_path = ROBUSTNESS["marker"] / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            if "substitutions" in manifest:
                subs = _subs_list(manifest["substitutions"])
                self.subs = {"S1-A": subs, "S1-P": subs}
            else:
                import final_robustness
                rule = manifest.get("marker_word") or final_robustness.MARKER_WORD
                self.regex = [(rule["pattern"], rule["replacement"])]
            images = manifest["images"]
            if isinstance(images, list):
                images = {e["sample_id"]: e for e in images}
            self.images = {}
            for sid, v in images.items():
                v = {"sha256": v} if isinstance(v, str) else v
                p = Path(v.get("path", f"{sid}.png"))
                if not p.is_absolute():   # relative to the manifest's folder, or to alt_marker/ ("stage1/<id>.png")
                    p = next((q for q in (manifest_path.parent / p, manifest_path.parent.parent / p) if q.exists()),
                             manifest_path.parent / p)
                self.images[sid] = {"path": str(p), "sha256": v["sha256"]}
            self.source = {"file": str(manifest_path), "sha256": C.sha256_file(manifest_path)}

    @property
    def label(self):
        """The prediction rows' variant (final_common.PREDICTION_FIELDS)."""
        if self.kind == "format":
            return f"format:{'on' if self.thinking else 'off'}:{self.arg}"
        if self.kind == "material":
            return "material:given"
        return self.name

    @property
    def dirname(self):
        return self.name.replace(":", "_")

    def record(self):
        return {"name": self.name, "label": self.label, "sampling": self.sampling, "substitutions": self.subs,
                "paraphrase": self.paraphrase, "format_texts": self.format, "regex_substitutions": self.regex,
                "answer_format": self.answer_format, "parse": self.parse, "answer_tokens": self.answer_tokens,
                "alt_images": len(self.images) if self.images is not None else None, "source": self.source,
                **({"rotation": self.rotation, "rotated_fields": list(ROTATED_FIELDS),
                    "rotation_rule": "movable options rotated r places from the main order, cannot_tell last; a list "
                                     "takes part while r < its movable options"} if self.rotation else {}),
                **({"object_named": [OBJECT_NOT_NAMED, OBJECT_NAMED]} if self.kind == "object" else {}),
                **({"material_given": {"swaps": [list(x) for x in MATERIAL_SWAPS], "sample": self.sample,
                                       "label_rule": "answers.jsonl human_material, lower case, whitespace collapsed"}}
                   if self.kind == "material" else {})}


def _once(text, old, new, what):
    if text.count(old) != 1:
        raise ValueError(f"{what}: expected once, found {text.count(old)} times: {old[:80]!r}")
    return text.replace(old, new)


# ── requests ──────────────────────────────────────────────────────────────────
def build_request(data, item, cond, variant, backend_id, model):
    experiment, family, two = CONDITIONS[cond]
    sid = item["sample_id"]
    if variant.kind == "material":
        return material_request(item, cond, variant, backend_id, model)
    sv = data.second_view(sid) if two else None
    if two and not sv:
        return None
    key = "S1-A" if family == "A" else "S1-P"
    opts = options(sid, family)
    if variant.rotation:
        if family != "P":
            return None                          # S1-A is not rotated (16 material options; reflectance 2)
        opts = rotate_options(opts, variant.rotation)
        if opts is None:
            return None                          # rotations complete (rotation:3 on 3-option lists)
    system, user, second = render(family, opts, two, sv["number"] if sv else None, variant.subs[key])
    if variant.kind == "object":
        if family != "A" or not item.get("object_name"):
            return None
        s_ = "s" if two else ""
        user = _once(user, OBJECT_NOT_NAMED.format(s=s_), OBJECT_NAMED.format(name=item["object_name"], s=s_),
                     f"{sid} object sentence")
    if variant.paraphrase:
        import final_robustness
        texts = final_robustness.apply_paraphrase([user] + ([second] if two else []), variant.paraphrase[experiment])
        user, second = texts[0], (texts[1] if two else None)
    if variant.format:
        system = _once(system, *variant.format[key]["system"], f"{sid} format system sentence")
        old, new = variant.format[key]["user"]
        if not user.endswith(old):
            raise ValueError(f"{sid}: the format's user line is not the end of the user text")
        user = _once(user, old, new, f"{sid} format user line")
    for pattern, repl in variant.regex:
        system, n1 = re.subn(pattern, repl, system)
        user, n2 = re.subn(pattern, repl, user)
        n3 = 0
        if second is not None:
            second, n3 = re.subn(pattern, repl, second)
        if not n1 + n2 + n3:
            raise ValueError(f"{sid}: pattern {pattern!r} not found in the prompt")
    if variant.images is not None:
        if sid not in variant.images:
            return None
        image = variant.images[sid]
    else:
        image = {"path": item["_image"], "sha256": item["image_sha256"]}
    blocks = [{"type": "text", "text": user}, {"type": "image", "path": image["path"], "sha256": image["sha256"],
                                               "media": "image/png"}]
    if two:
        blocks += [{"type": "text", "text": second},
                   {"type": "image", "path": sv["path"], "sha256": sv["sha256"], "media": "image/jpeg"}]
    schema = schema_for(family, opts)
    fmt = variant.answer_format[key]
    send_schema = schema if fmt == "json" else None
    identity = {"protocol": C.PROTOCOL, "stage": "s1", "experiment": experiment, "variant": variant.name,
                "backend": backend_id, "system": system,
                "blocks": [b["text"] if b["type"] == "text" else {"image": b["sha256"]} for b in blocks],
                "schema": schema, "grammar": send_schema is not None, "parse": variant.parse[key],
                "answer_tokens": variant.answer_tokens[key], "thinking": variant.thinking, "sampling": variant.sampling}
    return {"request_id": C.sha256_json(identity), "sample_id": sid, "scene_id": item["scene_id"], "condition": cond,
            "experiment": experiment, "family": family, "system": system, "blocks": blocks, "schema": schema,
            "send_schema": send_schema, "parse": variant.parse[key], "answer_tokens": variant.answer_tokens[key],
            "thinking": variant.thinking, "sampling": variant.sampling, "model": model}


def material_items(items):
    """material:<r>: one pseudo-item per distinct material label of the given points ({sample_id "mat:<label>", label,
    points})."""
    labels = {r["sample_id"]: " ".join(str(r.get("human_material") or "").lower().split()) for r in rows(FINAL_ANSWERS)}
    by = defaultdict(list)
    for it in items:
        if labels.get(it["sample_id"]):
            by[labels[it["sample_id"]]].append(it["sample_id"])
    return [{"sample_id": f"mat:{lab}", "scene_id": "material_given", "label": lab, "points": sorted(pts)}
            for lab, pts in sorted(by.items())]


def material_request(item, cond, variant, backend_id, model):
    """S1-P from the material label alone (text only); the request's points carry its prediction rows."""
    experiment, family, two = CONDITIONS[cond]
    if cond != "P":
        return None
    sid = item["sample_id"]
    opts = options(sid, "P")
    system, user, _ = render("P", opts, False)
    ring = C.S1_RING_SENTENCE.format(s="")
    (o0, n0), (o1, n1), (o2, n2) = MATERIAL_SWAPS
    user = _once(user, o0.format(ring=ring), n0.format(label=item["label"]), f"{sid} material sentence")
    user = _once(user, o1, n1, f"{sid} cannot_tell line")
    system = _once(system, o2, n2, f"{sid} system cannot_tell")
    blocks = [{"type": "text", "text": user}]
    schema = schema_for("P", opts)
    identity = {"protocol": C.PROTOCOL, "stage": "s1", "experiment": experiment, "variant": variant.name,
                "backend": backend_id, "system": system, "blocks": [user], "schema": schema, "grammar": True,
                "parse": variant.parse["S1-P"], "answer_tokens": variant.answer_tokens["S1-P"],
                "thinking": variant.thinking, "sampling": variant.sampling}
    return {"request_id": C.sha256_json(identity), "sample_id": sid, "scene_id": item["scene_id"], "condition": cond,
            "experiment": experiment, "family": "P", "system": system, "blocks": blocks, "schema": schema,
            "send_schema": schema, "parse": variant.parse["S1-P"], "answer_tokens": variant.answer_tokens["S1-P"],
            "thinking": variant.thinking, "sampling": variant.sampling, "model": model, "points": item["points"]}


def build_requests(data, items, conditions, variant, backend_id, model):
    if variant.kind == "material":
        items = material_items(items)
    out = []
    for it in items:
        for cond in conditions:
            r = build_request(data, it, cond, variant, backend_id, model)
            if r:
                out.append(r)
    return out


def protocol_record(variant):
    """Every text and rule that shapes a request of this variant (the run directory is bound to its hash)."""
    body = {"protocol": C.PROTOCOL, "templates": {f: templates(f) for f in ("A", "P")}, "json_line_a": JSON_LINE_A,
            "materials": list(C.S1_MATERIALS), "reflectance": list(REFLECTANCE), "thermal": list(THERMAL),
            "porosity": list(POROSITY), "shuffle_seed": "final-s1|<sample_id>|<field>, cannot_tell last",
            "schemas": {"A": schema_for("A", options("x", "A")), "P": schema_for("P", options("x", "P"))},
            "second_view": "first frame other than the anchor showing the marker (l1_v5_open.second_view)",
            "variant": variant.record()}
    body["sha256"] = C.sha256_json(body)
    return body


# ── run ───────────────────────────────────────────────────────────────────────
class Ledger:
    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()
        self.history = defaultdict(list)
        if self.path.exists():
            for n, line in enumerate(self.path.read_text().splitlines(), 1):
                if line.strip():
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        raise SystemExit(f"{self.path}: line {n} is truncated; inspect before resuming") from None
                    self.history[r["request_id"]].append(r)

    def append(self, row):
        with self.lock:
            with self.path.open("a") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self.history[row["request_id"]].append(row)
        return row

    def completed(self, rid):
        return next((r for r in reversed(self.history.get(rid, [])) if r["status"] == "completed"), None)

    def attempts(self, rid):
        return sum(r["status"] != "started" for r in self.history.get(rid, []))

    def spent(self):
        """USD recorded, plus the reservation of every started attempt without a final row (may have been billed)."""
        total = 0.0
        for rid, hist in self.history.items():
            total += sum(r.get("cost_usd") or 0.0 for r in hist)
            starts = [r for r in hist if r["status"] == "started"]
            finals = [r for r in hist if r["status"] != "started"]
            total += sum(r.get("reservation_usd") or 0.0 for r in starts[len(finals):])
        return total


def est_input_tokens(req):
    text = len(req["system"]) + sum(len(b["text"]) for b in req["blocks"] if b["type"] == "text")
    return text / 3.0 + 600 + 1800 * sum(b["type"] == "image" for b in req["blocks"])


def model_dir(model, be, thinking_flag):
    name = model
    if getattr(be, "free_text", False) and isinstance(be, B.LocalBackend):
        name += "_freetext"
    if isinstance(be, B.ClosedBackend) and be.can_disable and thinking_flag:
        name += "_think"
    return name


def run_record(be, variant, data, prompt, args_record):
    s = be.settings()
    code = {n: C.sha256_file(NEW / "scripts" / n) for n in ("final_s1.py", "final_backends.py", "final_common.py")}
    return {"protocol": C.PROTOCOL, "experiment_set": "Stage 1 (S1-A, S1-P, S1-A2, S1-P2)", "model": be.model,
            "model_version": None, "provider": s["provider"], "date_started": now(),
            "temperature": s["temperature"][variant.sampling], "sampling": s["sampling"][variant.sampling],
            "thinking": s["thinking"] if not isinstance(be, B.LocalBackend) else
            ("on (thinking configuration)" if variant.thinking else "off"),
            "reasoning_cap": s["reasoning_cap"] if variant.thinking else 0, "effort": s.get("effort"),
            "answer_budgets": {k: variant.answer_tokens[k] for k in variant.answer_tokens},
            "image_resolution": s["image_resolution"], "dataset_sha256": data.sha256, "prompt_sha256": prompt["sha256"],
            "code_sha256": code, "variant": variant.record(), "dataset": data.record(), "settings": s,
            "invocations": [args_record]}


def bind_run(out, rec, be):
    """Write run.json, or check an existing one: same prompts, data, model identity and serving."""
    path = out / "run.json"
    if path.exists():
        old = json.loads(path.read_text())
        problems = [k for k in ("prompt_sha256", "dataset_sha256", "model") if old.get(k) != rec.get(k)]
        if C.sha256_json(old["settings"].get("identity", {})) != C.sha256_json(rec["settings"].get("identity", {})):
            problems.append("backend identity")
        if isinstance(be, B.LocalBackend):
            keys = B.S1_ENGINE_KEYS
            if any(old["settings"]["engine"].get(k) != rec["settings"]["engine"].get(k) for k in keys):
                problems.append("serving (engine)")
        if problems:
            raise SystemExit(f"{out}: resume refused, {problems} changed; use a new --out-root")
        old["invocations"].append(rec["invocations"][0])
        rec = {**old, "invocations": old["invocations"]}
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1) + "\n")
    return rec


def perform(req, be, ledger, ctx):
    """Send one request (retries for transient failures); every attempt has a started and a final ledger row."""
    rid = req["request_id"]
    for attempt in range(ledger.attempts(rid) + 1, ctx["max_attempts"] + 1):
        if ctx["stop"].is_set():
            return None
        reservation = 0.0
        if isinstance(be, B.ClosedBackend):
            reservation = be.reservation(est_input_tokens(req), req["answer_tokens"], req["thinking"])
            with ctx["lock"]:
                if ctx["spent"] + ctx["active"] + reservation > ctx["max_cost"]:
                    ctx["stop_reason"] = (f"cost cap: spent {ctx['spent']:.4f} + active {ctx['active']:.4f} + next "
                                          f"{reservation:.4f} > {ctx['max_cost']}")
                    ctx["stop"].set()
                    return None
                ctx["active"] += reservation
        ledger.append({"request_id": rid, "attempt": attempt, "status": "started", "started_at": now(),
                       "sample_id": req["sample_id"], "condition": req["condition"], "reservation_usd": reservation})
        t0 = time.monotonic()
        try:
            out = be.complete(system=req["system"], blocks=req["blocks"], schema=req["send_schema"],
                              answer_tokens=req["answer_tokens"], thinking=req["thinking"], sampling=req["sampling"],
                              cache_prefix_blocks=None, request_id=rid)
            row = completed_row(req, attempt, out, time.monotonic() - t0, be)
        except B.BackendError as exc:
            row = failed_row(req, attempt, exc, time.monotonic() - t0, reservation)
        with ctx["lock"]:
            ctx["active"] -= reservation
            ctx["spent"] += row.get("cost_usd") or 0.0
        ledger.append(row)
        if row["status"] == "completed":
            return row
        if row["error_category"] in ("billing", "authentication", "forbidden", "server_hung", "not_found"):
            ctx["stop_reason"] = f"fatal {row['error_category']}: {row['error'][:200]}"
            ctx["stop"].set()
            return None
        if not row["retryable"]:
            return None
        time.sleep(min(120, 10 * 2 ** (attempt - 1)))
    return None


def completed_row(req, attempt, out, latency, be):
    answer, valid = parse_answer(out["text"], req["schema"], req["parse"], free=_free(req, be))
    raw_meta = {k: v for k, v in (out.get("raw") or {}).items() if k not in ("content",)}
    return {"request_id": req["request_id"], "attempt": attempt, "status": "completed", "finished_at": now(),
            "sample_id": req["sample_id"], "condition": req["condition"], "response_text": out["text"],
            "reasoning_text": out.get("reasoning"), "answer": answer, "valid": valid, "stop_reason": out["stop_reason"],
            "model_version": out["model_version"], "usage": out["usage"], "cost_usd": out.get("cost_usd") or 0.0,
            "latency_seconds": round(latency, 2), "raw_meta": raw_meta}


def failed_row(req, attempt, exc, latency, reservation):
    uncertain = reservation if (exc.status_code is None or (exc.status_code or 0) >= 500) else 0.0
    return {"request_id": req["request_id"], "attempt": attempt, "status": "failed", "finished_at": now(),
            "sample_id": req["sample_id"], "condition": req["condition"], "error_type": type(exc).__name__,
            "http_status": exc.status_code, "error_category": exc.category, "retryable": exc.retryable,
            "error": str(exc)[:500], "cost_usd": 0.0, "uncertain_cost_usd": uncertain,
            "latency_seconds": round(latency, 2)}


def _free(req, be):
    """The JSON object is taken from the text whenever no grammar / structured output constrained it."""
    return req["send_schema"] is None or bool(getattr(be, "free_text", False))


def run_batch_mode(todo, be, ledger, ctx):
    """Closed models: send through the provider's batch API (half price); the cost cap is checked up front."""
    fits, total = [], 0.0
    for r in todo:
        res = be.reservation(est_input_tokens(r), r["answer_tokens"], r["thinking"], batch=True)
        if ctx["spent"] + total + res > ctx["max_cost"]:
            ctx["stop_reason"] = f"cost cap: {len(todo) - len(fits)} requests left out of this batch"
            break
        fits.append((r, res))
        total += res
    by_id = {}
    for r, res in fits:
        ledger.append({"request_id": r["request_id"], "attempt": ledger.attempts(r["request_id"]) + 1,
                       "status": "started", "started_at": now(), "sample_id": r["sample_id"],
                       "condition": r["condition"], "reservation_usd": res, "batch": True})
        by_id[r["request_id"]] = r
    kw = [{"request_id": r["request_id"], "system": r["system"], "blocks": r["blocks"], "schema": r["send_schema"],
           "answer_tokens": r["answer_tokens"], "thinking": r["thinking"], "sampling": r["sampling"],
           "cache_prefix_blocks": None} for r, _ in fits]
    t0 = time.monotonic()
    try:
        for rid, out in be.run_batch(kw):
            req = by_id[rid]
            attempt = ledger.attempts(rid) + 1
            if "error" in out:
                e = out["error"]
                exc = B.BackendError(e.get("message", "batch error"), status_code=e.get("status_code"),
                                     category=e.get("category"), retryable=e.get("retryable"))
                row = failed_row(req, attempt, exc, time.monotonic() - t0, 0.0)
            else:
                row = completed_row(req, attempt, out, time.monotonic() - t0, be)
                row["batch"] = True
            ctx["spent"] += row.get("cost_usd") or 0.0
            ledger.append(row)
    except B.BackendError as exc:
        ctx["stop_reason"] = f"batch submit failed: {exc.category}: {str(exc)[:200]}"
        for rid, req in by_id.items():
            if ledger.attempts(rid) < len([r for r in ledger.history[rid] if r["status"] == "started"]):
                ledger.append(failed_row(req, ledger.attempts(rid) + 1, exc, time.monotonic() - t0, 0.0))


def export(out, plan, be, variant, max_attempts):
    """predictions.jsonl from the ledger, for every planned request that has a final row (completed, or failed for a
    reason that resending does not cure: invalid request, or every attempt used)."""
    preds, versions, missing, stray = prediction_rows(out, plan, be, variant, max_attempts)
    (out / "predictions.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in preds))
    rec_path = out / "run.json"
    if rec_path.exists():
        rec = json.loads(rec_path.read_text())
        rec["model_version"] = (versions.most_common(1)[0][0] if len(versions) == 1 else dict(versions)) if versions else None
        rec_path.write_text(json.dumps(rec, indent=1) + "\n")
    return {"predictions": len(preds), "valid": sum(p["valid"] for p in preds), "sent_not_final": missing,
            "ledger_rows_outside_plan": len(stray), "model_versions": dict(versions)}


def prediction_rows(out, plan, be, variant, max_attempts):
    """(prediction rows, model versions, requests sent but not final, ledger ids outside the plan): every response of
    the ledger re-parsed with the current parser."""
    ledger = Ledger(out / "requests.jsonl")
    planned = {r["request_id"]: r for r in plan}
    stray = [rid for rid in ledger.history if rid not in planned]
    preds, versions, missing = [], Counter(), 0
    for rid, req in planned.items():
        done = ledger.completed(rid)
        finals = [r for r in ledger.history.get(rid, []) if r["status"] == "failed"]
        if done:
            answer, valid = parse_answer(done["response_text"], req["schema"], req["parse"], free=_free(req, be))
            stop, version, usage = done["stop_reason"], done["model_version"], done["usage"]
            versions[version] += 1
        elif finals and (finals[-1].get("error_category") == "invalid_request" or len(finals) >= max_attempts):
            answer, valid = {f: None for f in req["schema"]["properties"]}, False
            stop, version, usage = f"request_failed:{finals[-1].get('error_category')}", None, None
        else:
            missing += rid in ledger.history
            continue
        for iid in req.get("points") or [req["sample_id"]]:      # material:<r>: one row per point with that label
            preds.append(C.prediction_row(stage="s1", experiment=req["experiment"], family=req["family"],
                                          item_id=iid, condition=req["condition"], variant=variant.label,
                                          sample=variant.sample, answer=answer, valid=valid, stop_reason=stop,
                                          model=be.model, model_version=version, request_id=rid, usage=usage))
    preds.sort(key=lambda p: (p["item_id"], p["condition"]))
    return preds, versions, missing, stray


REPARSE_BACKUP = "predictions.before_reparse.jsonl"


def reparse_dir(out, data, max_attempts=3, dry_run=False):
    """Rebuild one run directory's predictions.jsonl from its ledger with the current parser, sending nothing. Refused
    (nothing written) when the prompts, the backend identity or any request id would differ from the ledger's: every
    ledger request must be the request the current code builds for its point and condition. The old file is kept as
    REPARSE_BACKUP (refused if that exists); run.json gets a "reparses" entry. Returns a summary."""
    rec = json.loads((out / "run.json").read_text())
    ident = rec["settings"]["identity"]
    free = str(ident.get("answer_format") or "").startswith("free_text")
    be = B.make_backend(rec["model"], stage="s1", free_text=free, effort=rec.get("effort"))
    if C.sha256_json(be.identity()) != C.sha256_json(ident):
        raise SystemExit(f"{out}: backend identity changed since the run ({be.identity()} != {ident}); not reparsed")
    think = be.always_thinks if isinstance(be, B.LocalBackend) else \
        (True if not be.can_disable else out.parent.name.endswith("_think"))
    v = Variant(rec["variant"]["name"], think)
    if rec["prompt_sha256"] != protocol_record(v)["sha256"]:
        raise SystemExit(f"{out}: prompts changed since the run; not reparsed")
    plan = build_requests(data, data.items, tuple(CONDITIONS), v, be.identity(), rec["model"])
    by_point = {(r["sample_id"], r["condition"]): r["request_id"] for r in plan}
    ledger = Ledger(out / "requests.jsonl")
    bad = []
    for rid, hist in ledger.history.items():
        for h in hist:
            if by_point.get((h["sample_id"], h["condition"])) != rid:
                bad.append(f"{h['sample_id']}/{h['condition']}")
                break
    if bad:
        raise SystemExit(f"{out}: {len(bad)} ledger requests differ from the requests the current code builds "
                         f"({bad[:5]}); not reparsed")
    old = rows(out / "predictions.jsonl") if (out / "predictions.jsonl").exists() else []
    preds, versions, missing, stray = prediction_rows(out, plan, be, v, max_attempts)
    if sorted(p["request_id"] for p in old) != sorted(p["request_id"] for p in preds):
        raise SystemExit(f"{out}: the reparsed predictions cover other requests than predictions.jsonl "
                         f"({len(old)} vs {len(preds)}; --max-attempts?); not reparsed")
    before = {p["request_id"]: p for p in old}
    changed = [(before[p["request_id"]], p) for p in preds
               if (before[p["request_id"]]["answer"], before[p["request_id"]]["valid"]) != (p["answer"], p["valid"])]
    fields = Counter(f"{n['experiment']}.{f}" for o, n in changed for f in n["answer"] if o["answer"].get(f) != n["answer"][f])
    summary = {"dir": str(out), "model": rec["model"], "variant": v.name, "predictions": len(preds),
               "valid_before": sum(p["valid"] for p in old), "valid_after": sum(p["valid"] for p in preds),
               "rows_changed": len(changed), "rows_changed_by_experiment": dict(Counter(n["experiment"] for _, n in changed)),
               "fields_changed": dict(sorted(fields.items())),
               "examples": [{"item_id": n["item_id"], "condition": n["condition"], "before": o["answer"], "after": n["answer"]}
                            for o, n in changed[:3]]}
    if dry_run:
        return summary
    backup = out / REPARSE_BACKUP
    if backup.exists():
        raise SystemExit(f"{backup} exists (already reparsed); move it aside first")
    shutil.copy2(out / "predictions.jsonl", backup)
    (out / "predictions.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in preds))
    rec = json.loads((out / "run.json").read_text())
    rec.setdefault("reparses", []).append({
        "date": now(), "before": REPARSE_BACKUP, "code_sha256": C.sha256_file(Path(__file__)),
        "parser": "final_common.json_from_text for free text; join_hyphens on option values (2026-12-10)",
        "max_attempts": max_attempts, **{k: summary[k] for k in ("predictions", "valid_before", "valid_after",
                                                                 "rows_changed", "fields_changed")}})
    (out / "run.json").write_text(json.dumps(rec, indent=1) + "\n")
    return summary


def reparse_cmd(a):
    root = Path(a.root)
    dirs = [root] if (root / "run.json").exists() else sorted(p.parent for p in root.glob("*/*/run.json"))
    if not dirs:
        raise SystemExit(f"no run directories under {root}")
    data = Data()
    summaries = [reparse_dir(out, data, a.max_attempts, dry_run=True) for out in dirs]   # every refusal before any write
    if not a.dry_run:
        summaries = [reparse_dir(out, data, a.max_attempts) for out in dirs]
    for s in summaries:
        print(json.dumps({k: v for k, v in s.items() if k != "examples"}))
    print(f"{'would change' if a.dry_run else 'changed'} {sum(s['rows_changed'] for s in summaries)} prediction rows in "
          f"{sum(s['rows_changed'] > 0 for s in summaries)} of {len(dirs)} run directories")
    return summaries


def thinking_flag(be, arg):
    if isinstance(be, B.LocalBackend):
        if arg is not None:
            raise SystemExit("--thinking is for closed models; open Stage 1 configurations are one mode each (_think)")
        return be.always_thinks
    if not be.can_disable:
        if arg == "off":
            raise SystemExit(f"{be.model} cannot switch thinking off")
        return True
    if arg is None:
        raise SystemExit(f"{be.model} can think or not: pass --thinking on|off")
    return arg == "on"


def run(a):
    be = B.make_backend(a.model, stage="s1", gpus=a.gpus, port=a.port,
                        free_text={"auto": None, "grammar": False, "free_text": True}[a.answer],
                        effort=a.effort, workers=a.workers)
    think = thinking_flag(be, a.thinking)
    data = Data()
    out_model = Path(a.out_root) / model_dir(a.model, be, think)
    be.log_dir = out_model
    if isinstance(be, B.ClosedBackend) and a.max_cost is None:
        raise SystemExit("closed models need --max-cost (USD)")
    variants = [Variant(v, think) for v in a.variants.split(",") if v]
    plans = []
    settings = be.settings()
    settings["identity"] = be.identity()
    for v in variants:
        conds, subset = DEFAULTS[v.kind]
        conds = tuple(c for c in a.conditions.split(",") if c) if a.conditions else conds
        bad = set(conds) - set(CONDITIONS)
        if bad:
            raise SystemExit(f"unknown conditions {sorted(bad)}")
        if v.kind == "rotation" and set(conds) - {"P", "P2"}:
            raise SystemExit(f"{v.name}: the rotation applies to S1-P / S1-P2 only (conditions P, P2)")
        subset = a.subset or (None if (a.ids or a.ids_file) and v.kind != "anchor" else subset)
        if v.kind == "anchor":
            subset = "anchor"
        ids = [x for x in (a.ids or "").split(",") if x] or (json.loads(Path(a.ids_file).read_text()) if a.ids_file else None)
        items = select(data, a.split, subset, ids, a.limit)
        reqs = build_requests(data, items, conds, v, be.identity(), a.model)
        if v.kind == "rotation" and not reqs:
            print(f"{v.name}: no request (every rotated list has {v.rotation} or fewer movable options: its rotations "
                  "are complete with main and the lower rotations); skipped", flush=True)
            continue
        out = out_model / v.dirname
        prompt = protocol_record(v)
        s = dict(settings)
        rec = run_record(be, v, data, prompt, {"date": now(), "split": a.split, "subset": subset, "ids": ids,
                                               "limit": a.limit, "conditions": list(conds), "requests": len(reqs),
                                               "batch": bool(a.batch), "max_cost": a.max_cost,
                                               "code_sha256": C.sha256_file(Path(__file__))})
        rec["settings"] = s
        bind_run(out, rec, be)
        (out / "protocol.json").write_text(json.dumps(prompt, indent=1) + "\n")
        plans.append((v, out, reqs, conds))
    todo_total = 0
    for v, out, reqs, _ in plans:
        ledger = Ledger(out / "requests.jsonl")
        todo_total += sum(1 for r in reqs if not ledger.completed(r["request_id"])
                          and ledger.attempts(r["request_id"]) < a.max_attempts)
    stop_reasons = []
    try:
        if todo_total:
            be.start()
        for v, out, reqs, conds in plans:
            ledger = Ledger(out / "requests.jsonl")
            todo = [r for r in reqs if not ledger.completed(r["request_id"])
                    and ledger.attempts(r["request_id"]) < a.max_attempts]
            done = sum(1 for r in reqs if ledger.completed(r["request_id"]))
            print(f"{time.strftime('%F %T')} {a.model} {v.name}: {len(reqs)} requests "
                  f"({dict(Counter(r['condition'] for r in reqs))}), {done} done, {len(todo)} to send", flush=True)
            ctx = {"stop": threading.Event(), "lock": threading.Lock(), "spent": ledger.spent(), "active": 0.0,
                   "max_cost": a.max_cost if a.max_cost is not None else float("inf"), "max_attempts": a.max_attempts,
                   "stop_reason": None}
            if todo and a.batch:
                if not isinstance(be, B.ClosedBackend):
                    raise SystemExit("--batch is for closed models")
                run_batch_mode(todo, be, ledger, ctx)
            elif todo:
                pool = ThreadPoolExecutor(max_workers=be.workers)
                try:
                    n = 0
                    for fut in as_completed([pool.submit(perform, r, be, ledger, ctx) for r in todo]):
                        fut.result()
                        n += 1
                        if n % 100 == 0:
                            print(f"{time.strftime('%F %T')} {a.model} {v.name}: {n}/{len(todo)}", flush=True)
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)
            # predictions cover every request of this directory's ledger (earlier invocations too), not only this one
            st = export(out, build_requests(data, data.items, tuple(CONDITIONS), v, be.identity(), a.model), be, v,
                        a.max_attempts)
            print(f"{time.strftime('%F %T')} {a.model} {v.name}: {json.dumps(st)}; spent ${ctx['spent']:.4f}"
                  + (f"; STOPPED: {ctx['stop_reason']}" if ctx["stop_reason"] else ""), flush=True)
            if ctx["stop_reason"]:
                stop_reasons.append(f"{v.name}: {ctx['stop_reason']}")
                if ctx["stop_reason"].startswith(("fatal", "batch submit")):
                    break
    finally:
        be.stop()
    return stop_reasons


def export_cmd(a):
    be = B.make_backend(a.model, stage="s1", free_text={"auto": None, "grammar": False, "free_text": True}[a.answer],
                        effort=a.effort)
    think = thinking_flag(be, a.thinking)
    data = Data()
    out_model = Path(a.out_root) / model_dir(a.model, be, think)
    names = [v for v in a.variants.split(",") if v] if a.variants else \
        [json.loads((d / "run.json").read_text())["variant"]["name"] for d in sorted(out_model.iterdir())
         if (d / "run.json").exists()]
    for name in names:
        v = Variant(name, think)
        out = out_model / v.dirname
        rec = json.loads((out / "run.json").read_text())
        if rec["prompt_sha256"] != protocol_record(v)["sha256"]:
            raise SystemExit(f"{out}: prompts changed since the run; not exported")
        plan = build_requests(data, data.items, tuple(CONDITIONS), v, be.identity(), a.model)
        print(name, json.dumps(export(out, plan, be, v, a.max_attempts)))


def status(a):
    root = Path(a.out_root)
    for rj in sorted(root.glob("*/*/run.json")):
        out = rj.parent
        led = Ledger(out / "requests.jsonl")
        finals = Counter()
        for rid, hist in led.history.items():
            finals["completed" if any(r["status"] == "completed" for r in hist) else
                   "failed" if any(r["status"] == "failed" for r in hist) else "started"] += 1
        preds = rows(out / "predictions.jsonl") if (out / "predictions.jsonl").exists() else []
        stops = Counter(p["stop_reason"] for p in preds)
        print(f"{out.relative_to(root)}: requests {dict(finals)}; predictions {len(preds)} "
              f"(valid {sum(p['valid'] for p in preds)}); stop {dict(stops)}; spent ${led.spent():.4f}")


# ── check ─────────────────────────────────────────────────────────────────────
def review_check(path):
    """The final_common sentences against the review text (whitespace-normalised, page footers dropped)."""
    lines = Path(path).read_text().split("\n")
    text = " ".join(l.strip() for l in lines if not re.fullmatch(r"\s*\d+ / \d+\s*", l))
    text = re.sub(r"(\w)- (\w)", r"\1-\2", re.sub(r"\s+", " ", text.replace("\f", " ")))
    norm = lambda s: re.sub(r"\s+", " ", s)
    pt = C.S1_P_TEXT.format(ring=C.S1_RING_SENTENCE.format(s=""), tm_options="medium, low, high, cannot_tell",
                            po_options="non-porous, semi-porous, porous, cannot_tell")
    want = {"ring": C.S1_RING_SENTENCE.format(s=""), "categories": C.S1_CATEGORY_DEFINITIONS,
            "material line": C.S1_MATERIAL_LINE.format(options=", ".join(
                ["plaster or drywall", "plastic", "mineral fiber", "metal", "brick", "paper or wallpaper",
                 "stone or stone composite", "glass", "rubber", "laminate", "wood", "concrete", "textile", "cork",
                 "ceramic", "cannot_tell"])),
            "reflectance line": C.S1_REFLECTANCE_LINE.split(" Options:")[0] + " Options: reflective, non_reflective, "
                                                                            "cannot_tell.",
            "P system": C.S1_SYSTEM_P, "P user": pt}
    # the one logged deviation (2026-12-09 dev trial, final_common under S1_P_TEXT): the number is required
    deviation = [("Use null if you choose cannot_tell for thermal_mass.", "Give your best estimate even if you are unsure."),
                 ("<number or null>", "<number>")]
    reviewed = text
    for old, new in deviation:
        if old not in reviewed:
            print(f"review text: the deviation's original {old!r} is not in the review")
            return False
        reviewed = reviewed.replace(old, new)
    bad = [k for k, s in want.items() if norm(s) not in reviewed]
    deviates = [k for k, s in want.items() if norm(s) not in text]
    print(f"review text {path}: {len(want) - len(bad)}/{len(want)} decided passages verbatim"
          + (f" after the logged deviation (required number; differs from the review in {deviates})" if deviates else "")
          + (f"; MISSING {bad}" if bad else ""))
    return not bad and deviates in ([], ["P user"])


def canonical(req):
    """The request text with this point's option lists and marker number masked: must be the same for every point."""
    t = req["system"] + "\n" + "\n".join(b["text"] for b in req["blocks"] if b["type"] == "text")
    for f, prop in req["schema"]["properties"].items():
        if "enum" in prop:
            t = t.replace(", ".join(prop["enum"]), f"<{f}>")
    return re.sub(r"numbered red marker \d+ ", "numbered red marker <n> ", t)


def check(images=False, review=None):
    import jsonschema
    data = Data()
    print(f"dataset: {data.source}: {len(data.items)} points ({len(data.removed)} QC removals); "
          f"splits.json {'present' if C.SPLITS.exists() else 'not built yet'}")
    v = Variant("main", False)
    reqs = build_requests(data, data.items, tuple(CONDITIONS), v, {"model": "check"}, "check")
    by = defaultdict(list)
    for r in reqs:
        by[r["condition"]].append(r)
    print("requests per condition: " + ", ".join(f"{c} {len(by[c])}" for c in CONDITIONS)
          + f" (total {len(reqs)}; two-photo points {len({r['sample_id'] for r in by['A2']})})")
    problems = []
    items_by_id = {it["sample_id"]: it for it in data.items}

    def need(ok, msg):
        if not ok:
            problems.append(msg)

    for cond, rs in by.items():
        _, family, two = CONDITIONS[cond]
        ex = rs[0]
        print(f"\n== {cond} ({ex['experiment']}), example {ex['sample_id']}\n[system] {ex['system']}\n[user]")
        for b in ex["blocks"]:
            print(b["text"] if b["type"] == "text" else f"[image {b['media']} {Path(b['path']).name} sha {b['sha256'][:12]}]")
        print(f"[schema] {json.dumps(ex['schema'])}")
        canon = Counter(canonical(r) for r in rs)
        need(len(canon) == 1, f"{cond}: request text differs between points beyond options / marker ({len(canon)} variants)")
        for r in rs:
            sid, user = r["sample_id"], r["blocks"][0]["text"]
            props = r["schema"]["properties"]
            alltext = r["system"] + "".join(b["text"] for b in r["blocks"] if b["type"] == "text")
            need(sid not in alltext and r["scene_id"] not in alltext, f"{sid}: id in the prompt")
            need(f'"{items_by_id[sid].get("object_name")}"' not in alltext, f"{sid}: object name quoted in the prompt")
            for f, p in props.items():
                if "enum" in p:
                    need(p["enum"][-1] == CT and p["enum"].count(CT) == 1, f"{sid} {f}: cannot_tell not last / once")
                    need("Options: " + ", ".join(p["enum"]) + "." in user, f"{sid} {f}: options in the text differ "
                                                                          "from the schema")
                    need(p["enum"] == options(sid, family)[f], f"{sid} {f}: shuffle not stable")
            if family == "A":
                need(r["system"] == C.S1_SYSTEM_A, f"{sid}: system text A")
                m = props["material"]["enum"]
                need(len(m) == 16 and set(m) == set(C.S1_MATERIALS) | {CT}, f"{sid}: material options")
                need(sorted(props["reflectance"]["enum"]) == sorted([*REFLECTANCE, CT]), f"{sid}: reflectance options")
                for s in (C.S1_RING_SENTENCE.format(s="s" if two else ""), C.S1_CATEGORY_DEFINITIONS,
                          C.S1_MATERIAL_LINE.format(options=", ".join(m)),
                          C.S1_REFLECTANCE_LINE.format(options=", ".join(props["reflectance"]["enum"])),
                          C.S1_CANNOT_LINE, JSON_LINE_A):
                    need(s in user, f"{sid}: decided sentence missing: {s[:60]}")
                need(list(props) == ["material", "reflectance"], f"{sid}: A field order")
            else:
                need(r["system"] == C.S1_SYSTEM_P, f"{sid}: system text P")
                need(user == C.S1_P_TEXT.format(ring=C.S1_RING_SENTENCE.format(s="s" if two else ""),
                                                tm_options=", ".join(props["thermal_mass"]["enum"]),
                                                po_options=", ".join(props["porosity"]["enum"])), f"{sid}: P text")
                for s in ("low = below 0.72", "medium = 0.72 to 1.90", "high = above 1.90", "water is about 4.2",
                          "MJ/(m³·K)", "density × specific heat", "Give your best estimate even if you are unsure.",
                          '{"heat_capacity_estimate": <number>, '):
                    need(s in user, f"{sid}: P text lacks {s!r}")
                need("null" not in user and "null" not in r["system"], f"{sid}: P text still mentions null")
                need(list(props) == ["heat_capacity_estimate", "thermal_mass", "porosity"]
                     and r["schema"]["required"] == list(props), f"{sid}: P field order / required")
                need(props["heat_capacity_estimate"] == {"type": "number"}, f"{sid}: number schema (required number)")
            if two:
                sv = data.second_view(sid)
                need(r["blocks"][2]["text"] == C.S1_SECOND_PHOTO.format(n=sv["number"]), f"{sid}: second photo text")
                need(len([b for b in r["blocks"] if b["type"] == "image"]) == 2, f"{sid}: two images")
        print(f"   {cond}: {len(rs)} requests checked; one canonical text: {len(canon) == 1}")
    # schemas: valid JSON Schema, and the strict parser
    for fam in ("A", "P"):
        sch = schema_for(fam, options("hp_x", fam))
        jsonschema.Draft202012Validator.check_schema(sch)
        need(sch["additionalProperties"] is False and sch["required"] == list(sch["properties"]), f"{fam} schema")
    sch = schema_for("P", options("hp_x", "P"))
    good = {"heat_capacity_estimate": 1.4, "thermal_mass": "medium", "porosity": "porous"}
    jsonschema.validate(good, sch)
    need(not jsonschema.Draft202012Validator(sch).is_valid({**good, "heat_capacity_estimate": None}),
         "the P schema must reject null")
    cases = [(json.dumps(good), True), ('{"heat_capacity_estimate": null, "thermal_mass": "cannot_tell", "porosity": "porous"}', False),
             ('{"heat_capacity_estimate": 0.9, "thermal_mass": "cannot_tell", "porosity": "cannot_tell"}', True),
             ('{"heat_capacity_estimate": -1, "thermal_mass": "medium", "porosity": "porous"}', False),
             ('{"heat_capacity_estimate": NaN, "thermal_mass": "medium", "porosity": "porous"}', False),
             ('{"heat_capacity_estimate": true, "thermal_mass": "medium", "porosity": "porous"}', False),
             ('{"heat_capacity_estimate": "1.4", "thermal_mass": "medium", "porosity": "porous"}', False),
             ('{"thermal_mass": "medium", "porosity": "porous"}', False),
             ('{"heat_capacity_estimate": 1, "thermal_mass": "Medium", "porosity": "porous"}', False)]
    for text, ok in cases:
        need(parse_answer(text, sch)[1] == ok, f"parser: {text} should be {'valid' if ok else 'invalid'}")
    # 2026-12-10 (audit C3, D3): spaced hyphens joined in every mode; free text keeps an object followed by a stray fence
    obj = '{"heat_capacity_estimate": 1.2, "thermal_mass": "medium", "porosity": "%s"}'
    hy = [((obj % "non - porous", "json", False), "non-porous"), ((obj % "semi- porous", "json", True), "semi-porous"),
          ((obj % "non-porous" + "\n```", "json", True), "non-porous"),
          (("1.2\nmedium\nnon - porous", "choice", False), "non-porous"),
          (("heat_capacity_estimate: 1.2\nthermal_mass: medium\nporosity: semi - porous", "free", False), "semi-porous"),
          ((obj % "non porous", "json", False), None), ((obj % "Non-porous", "json", False), None),
          ((obj % "non-porous" + "\n```", "json", False), "invalid")]
    for (text, mode, free), want in hy:
        a, ok = parse_answer(text, sch, mode, free=free)
        got = a["porosity"] if ok or want is None else "invalid"
        need(got == want, f"parser ({mode}, free {free}): {text!r} gave {got!r}, want {want!r}")
    print(f"\nschemas valid (Draft 2020-12); parser cases {len(cases) + len(hy)} checked")
    # robustness variants, when their files exist
    main = {(r["sample_id"], r["condition"]): r for r in reqs}
    names = [f"paraphrase:{n}" for n in range(1, 6)] + ["format:free", "format:json", "format:choice", "marker:alt"]
    for name in names:
        kind = name.split(":")[0]
        if not (ROBUSTNESS[kind] / "manifest.json" if kind == "marker" else ROBUSTNESS[kind]).exists():
            print(f"variant {name}: {ROBUSTNESS[kind]} not built yet")
            continue
        try:
            var = Variant(name, False)
            vr = build_requests(data, data.items, DEFAULTS[kind][0], var, {"model": "check"}, "check")
        except (SystemExit, ValueError, KeyError) as exc:
            problems.append(f"variant {name}: {exc}")
            continue
        changed = sum(r["system"] + "".join(b.get("text", "") for b in r["blocks"]) !=
                      main[(r["sample_id"], r["condition"])]["system"]
                      + "".join(b.get("text", "") for b in main[(r["sample_id"], r["condition"])]["blocks"]) for r in vr)
        same_system = all(r["system"] == main[(r["sample_id"], r["condition"])]["system"] for r in vr)
        print(f"variant {name}: {len(vr)} requests ({dict(Counter(r['condition'] for r in vr))}) on every point; "
              f"text changed in {changed}; system text {'unchanged' if same_system else 'changed'}; answer budgets "
              f"{var.answer_tokens}; grammar {sorted({r['send_schema'] is not None for r in vr})}; parse {var.parse}")
        if kind == "paraphrase":
            need(changed == len(vr) and same_system, f"{name}: every user text must change, the system text must not")
        if name == "format:json":
            need(changed == 0, "format:json must equal the main texts")
        if name in ("format:free", "format:choice"):
            ex = next(r for r in vr if r["condition"] == "P")
            print("   P system: " + ex["system"] + "\n   P user ends: ..." + ex["blocks"][0]["text"][-260:].replace("\n", " | "))
    # CircularEval rotation (2026-12-10): rotation r = the main lists rotated r places, cannot_tell last; with main
    # (rotation 0) every option takes every position once; everything else is the main request
    rotated_lists = defaultdict(list)
    for r in (1, 2, 3):
        var = Variant(f"rotation:{r}", False)
        vr = build_requests(data, data.items, DEFAULTS["rotation"][0], var, {"model": "check"}, "check")
        if r >= len(THERMAL):
            need(not vr, f"rotation:{r} must build no request (3-option lists: rotations complete at {len(THERMAL) - 1})")
            print(f"variant rotation:{r}: {len(vr)} requests (3-option lists: rotations 0-{len(THERMAL) - 1} are complete)")
            continue
        need(len(vr) == len(by["P"]) + len(by["P2"]), f"rotation:{r}: {len(vr)} requests, not main P + P2")
        for q in vr:
            m = main[(q["sample_id"], q["condition"])]
            sid = q["sample_id"]
            need(q["system"] == m["system"] and canonical(q) == canonical(m), f"rotation:{r} {sid}: text differs beyond "
                                                                             "the option lists")
            need([b.get("sha256") for b in q["blocks"]] == [b.get("sha256") for b in m["blocks"]], f"rotation:{r} {sid}: images")
            need(list(q["schema"]["properties"]) == list(m["schema"]["properties"]) and q["schema"]["properties"][
                "heat_capacity_estimate"] == m["schema"]["properties"]["heat_capacity_estimate"], f"rotation:{r} {sid}: schema")
            need((q["answer_tokens"], q["sampling"], q["parse"], q["thinking"], q["send_schema"] is not None)
                 == (m["answer_tokens"], m["sampling"], m["parse"], m["thinking"], m["send_schema"] is not None)
                 and q["request_id"] != m["request_id"], f"rotation:{r} {sid}: settings / id")
            for f in ROTATED_FIELDS:
                mv, got = m["schema"]["properties"][f]["enum"][:-1], q["schema"]["properties"][f]["enum"]
                need(got == mv[r:] + mv[:r] + [CT], f"rotation:{r} {sid} {f}: not the main order rotated {r}")
                need("Options: " + ", ".join(got) + "." in q["blocks"][0]["text"], f"rotation:{r} {sid} {f}: text options")
                if not rotated_lists[(sid, q["condition"], f)]:
                    rotated_lists[(sid, q["condition"], f)].append(mv)
                rotated_lists[(sid, q["condition"], f)].append(got[:-1])
        print(f"variant rotation:{r}: {len(vr)} requests ({dict(Counter(q['condition'] for q in vr))}) on every point; "
              f"lists {list(ROTATED_FIELDS)} rotated {r}; robustness subset: "
              f"{sum(q['sample_id'] in set(C.load_splits()['robustness']['stage1']) for q in vr) if C.SPLITS.exists() else '?'}")
    latin = all(len(ls) == len(THERMAL) and all(len({l[i] for l in ls}) == len(THERMAL) for i in range(len(THERMAL)))
                for ls in rotated_lists.values())
    need(latin, "rotations 0-2 do not put every option in every position once")
    if images:
        bad = [it["sample_id"] for it in data.items if C.sha256_file(it["_image"]) != it["image_sha256"]]
        need(not bad, f"{len(bad)} images differ from their recorded sha256: {bad[:5]}")
        print(f"images: {len(data.items)} checked against their sha256")
    if review:
        need(review_check(review), "review text comparison")
    print(f"\nprotocol sha (main) {protocol_record(v)['sha256'][:16]}")
    print("PROBLEMS: " + ("; ".join(problems[:20]) + (f" (+{len(problems) - 20})" if len(problems) > 20 else "")
                          if problems else "none"))
    return not problems


def _sigterm(*_):
    raise SystemExit("SIGTERM")      # unwinds to run()'s finally: the server is stopped


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--images", action="store_true", help="also verify every image's sha256")
    c.add_argument("--review", help="the review's text (pdftotext) to compare the decided passages with")
    for name in ("run", "export"):
        r = sub.add_parser(name)
        r.add_argument("--model", required=True)
        r.add_argument("--variants", default="main" if name == "run" else "")
        r.add_argument("--out-root", default=str(OUT_ROOT))
        r.add_argument("--answer", choices=("auto", "grammar", "free_text"), default="auto",
                       help="auto: free text for the Kimi-VL tags (l1_v5_open.FREE_TEXT), the grammar for the others")
        r.add_argument("--thinking", choices=("on", "off"), help="closed models that can switch thinking off")
        r.add_argument("--effort", help="closed reasoning models (default final_backends.CLOSED_EFFORT)")
        r.add_argument("--max-attempts", type=int, default=3)
    r = sub.choices["run"]
    r.add_argument("--split", required=True, choices=("dev", "test", "all"))
    r.add_argument("--subset", choices=("robustness", "anchor"))
    r.add_argument("--ids", help="comma-separated sample ids")
    r.add_argument("--ids-file", help="JSON list of sample ids")
    r.add_argument("--limit", type=int, help="the first N selected points (dataset order)")
    r.add_argument("--conditions", help="comma-separated subset of A,P,A2,P2 (default per variant)")
    r.add_argument("--gpus")
    r.add_argument("--port", type=int)
    r.add_argument("--workers", type=int)
    r.add_argument("--max-cost", type=float, help="closed models: USD cap for this invocation's ledger (required)")
    r.add_argument("--batch", action="store_true", help="closed models: provider batch API (half price)")
    s = sub.add_parser("status")
    s.add_argument("--out-root", default=str(OUT_ROOT))
    rp = sub.add_parser("reparse", help="rebuild predictions.jsonl of every run directory under --root from its ledger "
                                        "with the current parser (nothing is sent)")
    rp.add_argument("--root", required=True, help="a run directory (with run.json) or a root of <model>/<variant>/ dirs")
    rp.add_argument("--max-attempts", type=int, default=3)
    rp.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(0 if check(a.images, a.review) else 1)
    if a.cmd == "status":
        return status(a)
    if a.cmd == "export":
        return export_cmd(a)
    if a.cmd == "reparse":
        return reparse_cmd(a)
    signal.signal(signal.SIGTERM, _sigterm)
    stops = run(a)
    sys.exit(2 if stops else 0)


if __name__ == "__main__":
    main()
