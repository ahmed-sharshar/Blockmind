#!/usr/bin/env python3
"""Stage 2 main runs under the final protocol (2026-12-09): S2-P, S2-O, S2-D, S2-V, S2-A, S2-B, S2-C, S2-N, S2-M,
S2-X, S2-F and the Stage 2 robustness arms.

Built on scripts/final_s2_prompts.py (protocol v5: no stated physics, the annotator's glass line and sideways rule, per-item
shuffled options with not_sure last, the 150-word note limit, Kimi-VL free-text answers with the format line).
Nothing in blockmind/ is edited: applied() patches the frozen modules at run time, gives every variant its own
spec.PROMPT_VERSION / runner.RUNNER_VERSION (own request ids and run hash) and records its texts in variant.json.
Every decided sentence is taken verbatim from scripts/final_common.py.

Final changes on top of v5
  catalogue        the paint entries (paint_matte, paint_semigloss, lime_wash) and the "paint or thin coating" line
                   leave the system catalogue and every reference_entry enum (P_surface, M_recall): 104 entries +
                   other + not_sure
  S2-P, M_recall   question 1 + S2_PAINT_SENTENCE (M_recall: S2_PAINT_SENTENCE_RECALL, no finish question there); question 2 = S2_REFLECTANCE_QUESTION (also in S2-X);
                   question 3 gains S2_FINISH_PRECEDENCE before its options (as every added rule sentence)
  S2-O             width and see_through gain not_applicable, with OPENING_NA_SENTENCE before their options; the
                   state question gains DOOR_STATE_SENTENCE before its options
  S2-D, M_applyD   the material-type list is TYPE_LIST_TEXT (no "paint or thin coating")
  notes            NOTE_APPEARANCE_FINAL in the guided note request (the free request has no such phrase)
  oracle notes     marker references after the paint rule (oracle_entry_text: never a paint entry), one reflectance
                   wording (ORACLE_REFLECTANCE_WORDS) in M_oracle and M_oracle_plain
  memory headers   "Images 1 to 1" -> "Image 1" (own notes, accurate notes, M_full)
  run settings     reasoning cap S2_REASONING_CAP for every model: open models get it as their reasoning allowance
                   (and the runner's nominal thinking budget); adaptive closed models max_tokens = cap + answer
                   budget; budget closed models budget_tokens = cap. Every request thinks (think-all); A, B, C have 3
                   samples. vLLM prefix caching and prompt-token details are on; usage, stop reason and the returned
                   model string are logged for every request. Closed models: the frozen runner's provider path, per-family
                   answer schemas (Anthropic rejects the shared one), 1-hour cache, --batch; effort = final_backends'
                   CLOSED_EFFORT unless --effort.

Variants (results/stage2/<model>[_freetext]/<variant with ':' -> '_'>/):
  final                     phases vision, thinking (A, B, C x 3) and memory (notes + 6 contexts)      S2-P..S2-N, S2-M
  final_blind               phase blind: text only, forced choice                                       S2-X
  final_free                phase memory with the free note request                                     S2-F
  robustness (default walks: splits.json "robustness"; until it exists two fixed walks, FALLBACK_ROBUSTNESS)
  stability:<1-3>           the single-answer families of final (P, O, V, D + notes + memory), rerun
  stability_blind:<1-3>     final_blind rerun
  paraphrase:<n>            vision phase (7 templates); rewording p<n> of robustness/paraphrases.json applied to the user
                            text (final_robustness.apply_paraphrase: every original must be found); system text unchanged
  paraphrase_memory:<n>     the same for the memory templates: contexts M0 and M_note, the note chain re-written under
                            the reworded note request (S2-M, S2-N templates)
  rotation:<1-3>            vision phase of P_opening, D_same_type, C_heating; every 3-5-option list rotated r places
                            from its main-run order (not_sure last); rotation 0 = the main run (CircularEval)
  marker:alt                vision phase with the alternative-marker frames (robustness/alt_marker/stage2) and the
                            marker colour word "red" -> "blue" in system and user text (final_robustness.marker_text)
  memory:current_photo_only only the current photo k (controls.json; M_recall, M_applyA, M_applyD, every round)
  memory:notes_only         the final run's own notes after 1..k-1, no current photo (controls.json; M_recall and
                            M_applyA, k >= 2)
  memory:invariance         M_full with photos 1..k out of walking order, labels kept (controls.json; k >= 2)
  facts_in_text             S2-A (3 samples) with the correct S2-P and S2-O facts as a text block between the photos and
                            the question (final_robustness.facts_text; markers failing the identity gate left out)

Layout of a variant directory: runner/ (the frozen runner's ledger requests.jsonl, manifest, plan, its own
predictions/notes/summary), variant.json, run.json (final_common.RUN_RECORD_FIELDS + runner settings),
open_model_engine.json (open models), free_text_raw.jsonl (Kimi-VL), and after `export` predictions.jsonl
(final_common.prediction_row) + export_summary.json.

  $PY scripts/final_s2.py check [--model minicpmv47_35b_a3b_fp8] [--closed claude-sonnet-5-5]
  $PY -u scripts/final_s2.py run --model minicpmv47_35b_a3b_fp8 --gpus 3 --port 8431 --variants final,final_blind \
      (--split all|dev|test|robustness | --episodes a,b)
  $PY -u scripts/final_s2.py run --model claude-sonnet-5-5 --effort high --max-cost 3 --variants final \
      --phases vision --episodes a [--batch] [--dry-run]
  $PY scripts/final_s2.py export --model TAG [--variants final,...] [--allow-incomplete]
  $PY scripts/final_s2.py status
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import final_common as F  # noqa: E402
import final_robustness as FR  # noqa: E402   (agent robustness: control / facts / paraphrase / marker builders)
import open_models_stage2 as O  # noqa: E402
import final_s2_prompts as V5  # noqa: E402
import final_s2_variants as V1  # noqa: E402
from blockmind.level2 import dataset as dataset_mod, prompts, runner, scoring, spec  # noqa: E402
from blockmind.openai_compat_client import LocalVLMClient, ProviderError  # noqa: E402

NS, ND = spec.NOT_SURE, spec.ND
DATASET = F.S2_FRAMES      # S2_RING with the wrong OPENING callouts removed (built by `frames build`); items = S2_RING's
OUT_ROOT = F.RESULTS / "stage2"
FACTS = F.S2_DATA / "facts.json"
ORACLE_NOTES = F.S2_DATA / "oracle_notes.json"
ANSWERS = F.S2_DATA / "answers.jsonl"
PARAPHRASES = F.ROB_DATA / "paraphrases.json"
ALT_MARKER = F.ROB_DATA / "alt_marker" / "stage2"
KEYS_STRICT = True        # check() reports keys built before stage2_frames instead of stopping
CAP = F.S2_REASONING_CAP
TAG = F.PROTOCOL
FALLBACK_ROBUSTNESS = ("scene_004_1LXtFkjw3qL_O162", "scene_014_ARNzJeq3xxb_O310")   # until splits.json exists
NOTE_BUDGET = spec.NOTE_MAX_TOKENS
EXPERIMENT_OF = {"P_surface": "S2-P", "P_opening": "S2-O", "D_same_type": "S2-D", "V_reseen": "S2-V",
                 "A_exposure": "S2-A", "B_passage": "S2-B", "C_heating": "S2-C", "M_recall": "S2-M",
                 "M_applyA": "S2-M", "M_applyD": "S2-M", "note": "S2-N"}

# ── final wording (snapshots of the frozen texts are taken at import, before any patch) ───────────────────────────
FROZEN_SURFACE = dict(prompts.SURFACE_QUESTIONS)
assert F.S2_REFLECTANCE_FROZEN in FROZEN_SURFACE["reflectance"]
FINAL_SURFACE = {
    "reference_entry": FROZEN_SURFACE["reference_entry"] + " " + F.S2_PAINT_SENTENCE,
    "reflectance": FROZEN_SURFACE["reflectance"].replace(F.S2_REFLECTANCE_FROZEN, F.S2_REFLECTANCE_QUESTION),
    "finish": FROZEN_SURFACE["finish"].replace("material underneath. Options:",
                                               f"material underneath. {F.S2_FINISH_PRECEDENCE} Options:"),
    "shelter": FROZEN_SURFACE["shelter"],
}
assert list(FINAL_SURFACE) == list(FROZEN_SURFACE) and F.S2_FINISH_PRECEDENCE in FINAL_SURFACE["finish"]
# the painted-wall convention after the material rule of every pairwise material comparison (final_common)
CONVENTION_AFTER = {"D_same_type": "Ignore thin paint or coatings and judge the main material.",
                    "M_applyD": "Ignore thin paint or coatings and judge the main material.",
                    "C_heating": "Ignore colour, finish, moisture and thickness."}
# S2-O: (frozen phrase, final phrase); each occurs exactly once in every P_opening question
OPENING_EDITS = (
    ("How wide is it? Options:", f"How wide is it? {F.OPENING_NA_SENTENCE} Options:"),
    ("not whether an open door leaves a clear gap. Options:",
     f"not whether an open door leaves a clear gap. {F.OPENING_NA_SENTENCE} Options:"),
    ("Report the observed state. Options:", f"Report the observed state. {F.DOOR_STATE_SENTENCE} Options:"),
)
WIDTH_FINAL = tuple(x for x in spec.WIDTH if x != NS) + (F.OPENING_NA, NS)
SEE_THROUGH_FINAL = tuple(x for x in spec.SEE_THROUGH if x != NS) + (F.OPENING_NA, NS)
assert spec.NOTE_REQUEST.count(F.NOTE_APPEARANCE_FROZEN) == 1 and F.NOTE_APPEARANCE_FROZEN not in V5.FREE_NOTE_REQUEST
NOTE_REQUEST_FINAL = spec.NOTE_REQUEST.replace(F.NOTE_APPEARANCE_FROZEN, F.NOTE_APPEARANCE_FINAL)
# "Images 1 to 1" in the round-2 memory headers and the round-1 M_full line -> "Image 1"
HEADER_FIXES = (("Your notes, written by you after each of Images 1 to 1:", "Your notes, written by you after Image 1:"),
                ("Accurate notes about Images 1 to 1:", "Accurate notes about Image 1:"),
                ("You have walked through Images 1 to 1 so far;", "You have walked through Image 1 so far;"))
# (2026-12-10, human-parity audit; logged deviation) S2-B asks from-above passage with no counting rule, as their form
# did: their labels contradict the frozen sentence (direct sun passes in 48 of 48 FULLY OPEN walks, cover or not; rain in
# 2 of 48), so a model that followed it was scored wrong for obeying the prompt. Same removal in Q-PA (final_questions).
PASSAGE_VERTICAL_REMOVED = True
PAINT_TYPE_LINE = (f"- {spec.MATERIAL_TYPES['paint_coating'][0]}: "
                   + ", ".join(spec.MATERIAL_TYPES["paint_coating"][1]))
FINAL_CATALOGUE = "\n".join(f"- {label}: {', '.join(entries)}" for label, entries in F.FINAL_TYPES.values())
SHORT_TYPE = {t: label.split(" (")[0] for t, label in F.TYPE_LABEL.items()}
UNKNOWN_REFLECTANCE = "reflectance unknown"     # one wording in both oracle formats (the frozen ones differed)
# memory controls and facts_in_text: the texts and builders of data/benchmark/robustness/controls.json
# (scripts/final_robustness.py, agent robustness), used verbatim
FACTS_HEADER = FR.FACTS_HEADER
CONTROL_CONDITION = {"current_photo_only": "M_current_photo_only", "notes_only": "M_notes_only",
                     "invariance": "M_full_shuffled"}
CONTROL_FAMILIES = {"current_photo_only": ("M_recall", "M_applyA", "M_applyD"), "notes_only": ("M_recall", "M_applyA"),
                    "invariance": ("M_recall", "M_applyA", "M_applyD")}
CONTROL_MIN_ROUND = {"current_photo_only": 1, "notes_only": 2, "invariance": 3}
PARAPHRASE_MEMORY_CONDITIONS = ("M0", "M_note")   # paraphrase_memory: the question wording (M0) and the note request
SINGLE_ANSWER = ("P_surface", "P_opening", "V_reseen", "D_same_type")
ROTATION_FAMILIES = ("P_opening", "D_same_type", "C_heating")
ROTATABLE_SIZES = (3, 4, 5)                     # option lists of 3-5 options, not_sure included

FINAL_SPEC = {**V5.V5_SPEC, "MATERIAL_TYPES": F.FINAL_TYPES, "D_EXCLUDED_TYPES": set(), "WIDTH": WIDTH_FINAL,
              "SEE_THROUGH": SEE_THROUGH_FINAL, "NOTE_REQUEST": NOTE_REQUEST_FINAL, "THINKING_BUDGET": CAP}
_V5B = V5.VARIANTS["v5blind"]["spec"]
assert {k for k in _V5B if _V5B[k] != V5.V5_SPEC.get(k)} == {"SCENARIO_DEFINITIONS", "BLIND_NOTE"}
BLIND_SPEC = {**FINAL_SPEC, "SCENARIO_DEFINITIONS": _V5B["SCENARIO_DEFINITIONS"], "BLIND_NOTE": _V5B["BLIND_NOTE"]}
FREE_SPEC = {**FINAL_SPEC, "NOTE_REQUEST": V5.FREE_NOTE_REQUEST}
BASES = {
    "final": {"spec": FINAL_SPEC, "forced": False, "notes": "guided", "phases": ("vision", "thinking", "memory")},
    "final_blind": {"spec": BLIND_SPEC, "forced": True, "notes": None, "phases": ("blind",)},
    "final_free": {"spec": FREE_SPEC, "forced": False, "notes": "free", "phases": ("memory",)},
}


def variant_dir_name(vid):
    return vid.replace(":", "_")


def parse_variant(vid):
    """{id, base, kind, phases, families, rotation, paraphrase, control, run, robust}."""
    v = {"id": vid, "base": None, "kind": "main", "phases": None, "families": None, "conditions": None, "rotation": 0,
         "paraphrase": None, "control": None, "run": None, "robust": False}
    if vid in BASES:
        return {**v, "base": vid, "phases": BASES[vid]["phases"]}
    name, _, arg = vid.partition(":")
    if name in ("stability", "stability_blind") and arg in ("1", "2", "3"):
        if name == "stability":
            return {**v, "base": "final", "kind": "stability", "phases": ("vision", "memory"), "run": int(arg),
                    "families": SINGLE_ANSWER + spec.MEMORY_FAMILIES + ("note",), "robust": True}
        return {**v, "base": "final_blind", "kind": "stability", "phases": ("blind",), "run": int(arg), "robust": True}
    if name == "paraphrase" and arg.isdigit() and int(arg) >= 1:
        return {**v, "base": "final", "kind": "paraphrase", "phases": ("vision",), "paraphrase": int(arg), "robust": True}
    if name == "paraphrase_memory" and arg.isdigit() and int(arg) >= 1:
        return {**v, "base": "final", "kind": "paraphrase", "phases": ("memory",), "paraphrase": int(arg), "robust": True,
                "families": spec.MEMORY_FAMILIES + ("note",), "conditions": PARAPHRASE_MEMORY_CONDITIONS}
    if name == "rotation" and arg in ("1", "2", "3"):
        return {**v, "base": "final", "kind": "rotation", "phases": ("vision",), "families": ROTATION_FAMILIES,
                "rotation": int(arg), "robust": True}
    if vid == "marker:alt":
        return {**v, "base": "final", "kind": "marker", "phases": ("vision",), "robust": True}
    if name == "memory" and arg in CONTROL_CONDITION:
        return {**v, "base": "final", "kind": "memory_control", "phases": ("memory",), "control": arg,
                "families": CONTROL_FAMILIES[arg], "robust": True}
    if vid == "facts_in_text":
        return {**v, "base": "final", "kind": "facts", "phases": ("thinking",), "families": ("A_exposure",),
                "robust": True}
    raise ValueError(f"unknown variant {vid!r}")


def all_variant_ids(n_paraphrases=5):
    return (["final", "final_blind", "final_free"] + [f"stability:{r}" for r in (1, 2, 3)]
            + [f"stability_blind:{r}" for r in (1, 2, 3)] + [f"paraphrase:{n}" for n in range(1, n_paraphrases + 1)]
            + [f"paraphrase_memory:{n}" for n in range(1, n_paraphrases + 1)]
            + [f"rotation:{r}" for r in (1, 2, 3)] + ["marker:alt"] + [f"memory:{c}" for c in CONTROL_CONDITION]
            + ["facts_in_text"])


def variant_label(v):
    """The prediction row's variant: main for the three main runs, else the robustness variant."""
    if v["kind"] == "main":
        return "main"
    if v["kind"] == "stability":
        return f"stability:{v['run']}"
    if v["kind"] == "memory_control":
        return f"memory:{v['control']}"
    if v["kind"] == "facts":
        return "facts_in_text"
    if v["kind"] == "paraphrase":
        return f"paraphrase:{v['paraphrase']}"
    return v["id"]


# ── option orders (v5 seeded shuffle; CircularEval rotation) ──────────────────
def option_orders(item, rotation=0, shuffle=True):
    """[(canonical rendered list, presented list)] for every option list of the item's question: the v5 per-item seeded
    shuffle (seed "v5-options|<item_id>", not_sure last), then, for rotation r > 0 in a rotation family, every list of
    3-5 options rotated r places (r modulo its movable options). Rotation 0 = final_s2_prompts.shuffle_options exactly."""
    rng = random.Random(f"v5-options|{item['item_id']}")
    out = []
    for items in V5.option_lists(item):
        movable = [x for x in items if x != NS]
        if shuffle:
            rng.shuffle(movable)
        if rotation and item["family"] in ROTATION_FAMILIES and len(items) in ROTATABLE_SIZES:
            r = rotation % len(movable)
            movable = movable[r:] + movable[:r]
        out.append((items, movable + ([NS] if NS in items else [])))
    return out


def rotation_applies(item, rotation):
    """An item takes part in rotation r when some rotated list has more than r movable options."""
    if item["family"] not in ROTATION_FAMILIES:
        return False
    sizes = [len([x for x in items if x != NS]) for items in V5.option_lists(item) if len(items) in ROTATABLE_SIZES]
    return bool(sizes) and rotation < max(sizes)


def permute_options(text, item, rotation=0, shuffle=True):
    for items, presented in option_orders(item, rotation, shuffle):
        joiner = "\n" if items and items[0].startswith("- ") else ", "
        original = joiner.join(items)
        if original not in text:
            raise ValueError(f"{item['item_id']}: option list not found in the question: {original[:60]!r}")
        text = text.replace(original, joiner.join(presented), 1)
    return text


# ── final facts: references after the paint rule, oracle notes, facts text ───
_FACTS_CACHE = {}
_DS_CACHE = {}
_FROZEN_LOAD = dataset_mod.load


def load_dataset(path=DATASET):
    """The frozen dataset, loaded (every file hash verified) once per process; never modified."""
    key = str(Path(path).resolve())
    if key not in _DS_CACHE:
        _DS_CACHE[key] = _FROZEN_LOAD(path)
    return _DS_CACHE[key]


def _hierarchy_ids():
    return set(json.loads(F.HIERARCHY.read_text())["materials"])


def computed_facts(ds):
    """Per walk: every marker's reference after final_common.paint_rule (from the complete Stage 2 annotation file:
    hierarchy id, substrate and object name) with the frozen reflectance / finish / shelter / frames / side; the
    markers the oracle notes leave out (the site's identity gate failed); the OPENING as the oracle note states it
    (kind, see-through, glazing, observed state) and its five S2-O key values (the frozen P_opening key until the final
    key exists). Cross-checked against the frozen dataset."""
    ann = {e["episode_id"]: e for e in json.loads(F.ANN_S2.read_text())["episodes"]}
    hier = _hierarchy_ids()
    failed = ds["manifest"]["gates"]["failed_markers"]
    out = {}
    for eid, ep in sorted(ds["episodes"].items()):
        surfaces = ann[eid]["answers"]["surfaces"]
        frozen = ds["oracle"][eid]
        markers = {}
        for mid, m in ep["markers"].items():
            s, num = surfaces[mid], str(m["number"])
            fz = frozen["markers"][num]
            entry = s.get("hierarchy_id") if s.get("hierarchy_id") in hier else None
            if entry != fz["entry"]:
                raise ValueError(f"{eid}/{mid}: annotation entry {entry} differs from the frozen dataset's {fz['entry']}")
            for field in ("reflectance", "finish", "shelter"):
                if s.get(field) != fz[field]:
                    raise ValueError(f"{eid}/{mid}: annotation {field} differs from the frozen dataset")
            ref = F.paint_rule(entry, s.get("substrate_known"), s.get("substrate_hierarchy_id"), s.get("object_name"))
            markers[num] = {"entry": ref["entry"], "accepted": list(ref["accepted"]), "type": ref["type"],
                            "rule": ref["rule"], "annotated_entry": entry, "object_name": s.get("object_name"),
                            "reflectance": fz["reflectance"], "finish": fz["finish"], "shelter": fz["shelter"],
                            "frames": list(fz["frames"]), "side": fz["side"]}
        gold = ds["answers"][f"P_opening:{eid}"]["gold"]
        # the OPENING is "seen" in the frames that mark it: stage2_frames' opening_frames (a subset of the frozen ones)
        frames = list(ep["opening_frames"])
        if not set(frames) <= set(frozen["opening"]["frames"]):
            raise ValueError(f"{eid}: opening frames are not a subset of the frozen ones")
        opening = {"frames": frames, **{k: frozen["opening"][k] for k in ("kind", "see_through", "glazing", "state")}}
        omitted = {num: f"site identity gate failed: {failed[f'{eid}:{num}']['failed']}" for num in markers
                   if f"{eid}:{num}" in failed}
        out[eid] = {"markers": markers, "opening": opening, "omitted_markers": omitted,
                    "opening_key": {k: gold.get(k) for k in ("kind", "width", "see_through", "blocking", "state")}}
    return out


def final_facts(ds):
    """The facts every final request uses (oracle notes, facts_in_text), computed by the paint rule. Once the keys
    agent's files exist they are checked against these and supply what only they know:
      facts.json         per-marker references and facts must be equal; its unscored_markers (identity gate, QC
                         removals) are the markers the notes leave out
      answers.jsonl      the final P_opening key gives the OPENING's S2-O values in facts_in_text
      oracle_notes.json  every note text (both oracles, rounds 1-12) must equal the one built here."""
    key = str(ds["root"])
    if key in _FACTS_CACHE:
        return _FACTS_CACHE[key]
    facts = computed_facts(ds)
    sources = {"computed_from": {str(F.ANN_S2): F.sha256_file(F.ANN_S2)}, "keys_files": {},
               "opening_frames_from": str(Path(ds["root"]) / "episodes.json")}
    diff, stale = [], []
    frozen_frames = {eid: list(o["opening"]["frames"]) for eid, o in ds["oracle"].items()}
    if FACTS.exists():
        theirs = json.loads(FACTS.read_text())
        for eid, f in facts.items():
            t = theirs[eid]
            for num, m in f["markers"].items():
                tm = t["markers"][num]
                for field in ("entry", "type", "finish", "reflectance", "shelter", "side", "frames"):
                    if tm.get(field) != m[field]:
                        diff.append((eid, num, field, tm.get(field), m[field]))
                if sorted(tm.get("accepted") or []) != sorted(m["accepted"]):
                    diff.append((eid, num, "accepted", tm.get("accepted"), m["accepted"]))
            for field in ("frames", "kind", "see_through", "glazing", "state"):
                if t["opening"].get(field) != f["opening"][field]:
                    if field == "frames" and t["opening"]["frames"] == frozen_frames[eid]:
                        stale.append((eid, "OPENING frames", t["opening"]["frames"], f["opening"]["frames"]))
                        continue                       # keys built before stage2_frames (frozen opening frames)
                    diff.append((eid, "OPENING", field, t["opening"].get(field), f["opening"][field]))
            unscored = {str(n): r for n, r in (t.get("unscored_markers") or {}).items()}
            if not set(f["omitted_markers"]) <= set(unscored):
                diff.append((eid, "omitted", sorted(f["omitted_markers"]), sorted(unscored)))
            f["omitted_markers"] = unscored
        sources["keys_files"][str(FACTS)] = F.sha256_file(FACTS)
    if ANSWERS.exists():
        rows = {r["item_id"]: r for r in (json.loads(l) for l in ANSWERS.read_text().splitlines() if l.strip())}
        for eid, f in facts.items():
            row = rows[f"P_opening:{eid}"]
            accepted = row.get("accepted") or {}
            f["opening_key"] = {k: (accepted[k] if isinstance(accepted.get(k), list) and len(accepted[k]) > 1
                                    else row["gold"].get(k)) for k in ("kind", "width", "see_through", "blocking", "state")}
        sources["keys_files"][str(ANSWERS)] = F.sha256_file(ANSWERS)
    if ORACLE_NOTES.exists():
        theirs = json.loads(ORACLE_NOTES.read_text())
        for eid, f in facts.items():
            old_frames = {**f, "opening": {**f["opening"], "frames": frozen_frames[eid]}}
            for cond in ("M_oracle", "M_oracle_plain"):
                for k in range(1, 13):
                    mine = final_oracle_note(f, k, plain=cond == "M_oracle_plain")
                    if theirs[eid]["notes"][cond][str(k)] != mine:
                        if theirs[eid]["notes"][cond][str(k)] == final_oracle_note(old_frames, k,
                                                                                    plain=cond == "M_oracle_plain"):
                            stale.append((eid, cond, k, "note built with the frozen opening frames"))
                            continue
                        diff.append((eid, cond, k, theirs[eid]["notes"][cond][str(k)], mine))
        sources["keys_files"][str(ORACLE_NOTES)] = F.sha256_file(ORACLE_NOTES)
    if diff:
        raise AssertionError(f"the keys agent's Stage 2 facts differ from the paint-rule facts in {len(diff)} places, "
                             f"e.g. {diff[:3]}")
    if stale:
        sources["keys_stale"] = {"what": "keys built from S2_RING's opening frames, not stage2_frames'; everything else "
                                         "equal; the final requests use stage2_frames' (rebuild the keys)",
                                 "count": len(stale), "episodes": sorted({x[0] for x in stale}), "examples": stale[:6]}
        if KEYS_STRICT:
            raise AssertionError(f"keys predate stage2_frames: {sources['keys_stale']}")
    _FACTS_CACHE[key] = (facts, sources)
    return facts, sources


def entry_text(m):
    """How an oracle note names a marker's reference: final_common.oracle_entry_text (the shared contract)."""
    return F.oracle_entry_text({"entry": m["entry"], "type": m["type"]})


def _where(m):
    return "before walking through the OPENING" if m["side"] == "indoor" else "after walking through the OPENING"


def _refl(value):
    return F.ORACLE_REFLECTANCE_WORDS.get(value, UNKNOWN_REFLECTANCE)


def final_oracle_note(facts, k, *, plain=False):
    """prompts.oracle_note under the final rules: references after the paint rule, one reflectance wording."""
    lines = []
    for number in sorted(facts["markers"], key=int):
        m = facts["markers"][number]
        seen = [f for f in m["frames"] if f <= k - 1]
        if not seen or number in facts["omitted_markers"]:
            continue
        head = f"Marker {number} ({prompts.images_phrase(seen)}, {_where(m)}): "
        if plain:
            material = SHORT_TYPE[m["type"]] if m["type"] else "material not identified"
            finish = spec.FINISH_PLAIN.get(m["finish"], "finish unknown")
            shelter = spec.SHELTER_PLAIN.get(m["shelter"], "shelter unknown")
            lines.append(f"{head}{material}; {finish}; {_refl(m['reflectance'])}; {shelter}.")
        else:
            lines.append(f"{head}{entry_text(m)}; finish {prompts._fact(m['finish'])}; {_refl(m['reflectance'])}; "
                         f"shelter: {prompts._fact(m['shelter'], spec.SHELTER_LABELS)}.")
    o = facts["opening"]
    if any(f <= k - 1 for f in o["frames"]):
        lines.append(f"OPENING: {prompts._fact(o['kind'])}; see-through: "
                     f"{prompts._fact(o['see_through'], spec.SEE_THROUGH_LABELS)}; glass "
                     f"{prompts._fact(o['glazing'])}; observed {prompts._fact(o['state'], spec.STATE_LABELS)}.")
    return "\n".join(lines) if lines else "(nothing recorded yet)"


def final_gold(ds):
    """{item_id: gold row} of the final key: answers.jsonl of the keys agent when present, else the frozen key with
    the paint rule applied to P_surface / M_recall reference entries ("accepted" lists the entries counted correct)."""
    if ANSWERS.exists():
        return {r["item_id"]: r for r in (json.loads(l) for l in ANSWERS.read_text().splitlines() if l.strip())}, \
            str(ANSWERS)
    facts, _ = final_facts(ds)
    items = {r["item_id"]: r for r in ds["items"]}
    out = {}
    for item_id, row in ds["answers"].items():
        row = copy.deepcopy(row)
        if row["family"] in ("P_surface", "M_recall"):
            m = facts[row["episode_id"]]["markers"][str(items[item_id]["marker"])]
            row["gold"]["reference_entry"] = m["entry"] if m["entry"] else (m["accepted"] or None)
            row["gold"]["reference_type"] = m["type"]
        out[item_id] = row
    return out, "fallback: frozen key + paint rule"


# ── robustness inputs ─────────────────────────────────────────────────────────
def load_paraphrases(path=None):
    """robustness/paraphrases.json: {template id: {"experiment", "applies_to", "scope", "paraphrases": [{"id": "p<n>",
    "substitutions": [{original, replacement}, ...]}, ...]}} (scripts/final_robustness.py). path=None reads PARAPHRASES;
    tests may pass FR.paraphrases_json() itself."""
    table = json.loads(Path(path or PARAPHRASES).read_text()) if not isinstance(path, dict) else path
    s2 = {tid: t for tid, t in table.items() if t["experiment"].startswith("S2-")}
    if not s2:
        raise ValueError("paraphrases: no Stage 2 templates")
    return s2


def paraphrase_count(table):
    return min(len(t["paraphrases"]) for t in table.values())


def template_of(item, notes):
    """The paraphrase template of a request: agent robustness's s2_template_of for questions, S2-N / S2-F for notes."""
    if item is None:
        return "S2-N" if notes == "guided" else "S2-F"
    return FR.s2_template_of(item)


def load_alt_frames(root=ALT_MARKER):
    """{episode_id: {frame index: (absolute path, sha256)}} from the alternative-marker manifest (every file
    sha256-checked; each frame's main_path / main_sha256, when given, must be the ring dataset's frame)."""
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text())
    main = {(e["episode_id"], f["index"]): f for e in json.loads((DATASET / "episodes.json").read_text())
            for f in e["frames"]}
    out = defaultdict(dict)
    if isinstance(manifest.get("episodes"), dict):
        for eid, rec in manifest["episodes"].items():
            for fr in (rec["frames"] if isinstance(rec, dict) else rec):
                k = int(fr["index"])
                path = root / fr["path"] if (root / fr["path"]).exists() else root.parent / fr["path"]
                if "main_path" in fr and (fr["main_path"], fr.get("main_sha256")) != (main[(eid, k)]["path"],
                                                                                   main[(eid, k)]["sha256"]):
                    raise ValueError(f"alternative-marker manifest: {eid} frame {k} is not paired with the ring frame")
                out[eid][k] = (path, fr["sha256"])
    elif isinstance(manifest.get("files"), dict):
        for rel, digest in manifest["files"].items():
            m = re.fullmatch(r"(?:.*/)?images/([^/]+)/image_(\d\d)\.(?:jpg|png)", rel)
            if m:
                out[m.group(1)][int(m.group(2))] = (root / rel, digest)
    else:
        raise ValueError(f"{root}/manifest.json: expected 'episodes' or 'files'")
    for eid, frames in out.items():
        for k, (p, digest) in frames.items():
            if dataset_mod.sha256_file(p) != digest:
                raise ValueError(f"alternative-marker frame changed: {p}")
    return dict(out)


# ── runner settings ───────────────────────────────────────────────────────────
def final_config(tag, n_gpus=1):
    """The model's --think-all recipe with the final reasoning cap as its allowance, prefix caching and prompt-token
    details on (cached prompt tokens are logged)."""
    cfg = O.config_for(tag, n_gpus, True)
    window = int(cfg["args"][cfg["args"].index("--max-model-len") + 1])
    if window < CAP + max(spec.MAX_TOKENS.values()) + 15000:
        raise SystemExit(f"{tag}: window {window} too small for the cap {CAP}")
    cfg["thinking"] = {**cfg["thinking"], "allowance": CAP}
    cfg["args"] = [*cfg["args"], "--enable-prefix-caching", "--enable-prompt-tokens-details"]
    return cfg


def engine_record(tag, cfg):
    rec = O.engine_config(tag, cfg)
    rec.update(output_cap=CAP + max(spec.MAX_TOKENS.values()),
               output_cap_note=f"final protocol: reasoning cap {CAP} (final_common.S2_REASONING_CAP) + the answer budget",
               final={"protocol": TAG, "reasoning_cap": CAP, "prefix_caching": True, "prompt_tokens_details": True})
    return rec


def model_settings(model, effort=None, shared_schema=False):
    """Runner settings of an open tag or a closed model id (applied by apply_settings, recorded in run.json)."""
    if model in O.REGISTRY:
        cfg = final_config(model)
        O.register(model, cfg)
        return {"model": cfg["model"], "tag": model, "closed": False, "think_all": True, "shared_schema": False,
                "effort": None, "provider": "local-vllm", "free_text": model in V5.FREE_TEXT}, cfg
    if model not in runner.MODELS:
        raise SystemExit(f"unknown model {model}")
    caps = runner.MODELS[model]
    if caps["thinking"] == "adaptive" and effort is None:
        # the same effort as the other final runners (final_backends: the effort rule's level per model)
        from final_backends import CLOSED_EFFORT, CLOSED_EFFORT_DEFAULT
        effort = CLOSED_EFFORT.get(model, CLOSED_EFFORT_DEFAULT)
    if caps["thinking"] != "adaptive" and effort is not None:
        raise SystemExit(f"{model}: fixed thinking budget; --effort does not apply")
    # per-family answer schemas by default: Anthropic rejects the one shared schema of all families ("compiled grammar
    # is too large", smoke 2026-12-09); --shared-schema only where a provider has been shown to accept it
    return {"model": model, "tag": model, "closed": True, "think_all": True, "shared_schema": bool(shared_schema),
            "effort": effort,
            "provider": caps.get("provider", "anthropic"), "free_text": False}, None


def apply_settings(s):
    runner.MODEL, runner.RATES, runner.THINK_ALL = s["model"], runner._rates(s["model"]), s["think_all"]
    runner.SHARED_SCHEMA = s["shared_schema"]
    if s["effort"]:
        runner.ADAPTIVE_EFFORT = s["effort"]


# ── patches ───────────────────────────────────────────────────────────────────
_TL = threading.local()            # note-request flag (plain-text system sentence)
_MAKE_LOCK = threading.Lock()


def strip_paint_line(catalogue_text):
    lines = catalogue_text.split("\n")
    kept = [line for line in lines if line != PAINT_TYPE_LINE]
    if len(lines) - len(kept) > 1 or any("paint or thin coating" in line for line in kept):
        raise ValueError("unexpected catalogue text")
    return "\n".join(kept)


def finalize_ds(ds, ctx):
    """The loaded dataset as the final requests see it: catalogue without the paint line, oracle facts = final facts."""
    out = dict(ds)
    out["catalogue_text"] = strip_paint_line(ds["catalogue_text"])
    if out["catalogue_text"] != FINAL_CATALOGUE:
        raise ValueError("final catalogue differs from the frozen catalogue minus its paint line")
    out["oracle"] = ctx["facts"]
    # S2-O is not asked where stage2_frames leaves the walk no frame marking the OPENING (scene_001: both boxed
    # objects are not the boundary); its item stays in items.jsonl and in the key, unasked
    out["items"] = [r for r in ds["items"]
                    if r["family"] != "P_opening" or ds["episodes"][r["episode_id"]]["opening_frames"]]
    return out


def variant_record(vid, ctx, free=False):
    v = parse_variant(vid)
    b = BASES[v["base"]]
    ser = lambda x: sorted(x) if isinstance(x, set) else x   # noqa: E731
    body = {"protocol": TAG, "variant": vid, "parsed": v, "spec": {k: ser(x) for k, x in b["spec"].items()},
            "frozen": {k: ser(getattr(spec, k)) for k in b["spec"]}, "surface_questions": FINAL_SURFACE,
            "opening_edits": OPENING_EDITS, "header_fixes": HEADER_FIXES, "catalogue": FINAL_CATALOGUE,
            "passage_vertical_rule_removed": PASSAGE_VERTICAL_REMOVED,
            "forced_choice": b["forced"], "forced_text": V1.FORCED_TEXT if b["forced"] else None,
            "option_order": {"shuffle_seed": "v5-options|<item_id>", "not_sure_last": True, "rotation": v["rotation"],
                             "rotation_families": ROTATION_FAMILIES if v["rotation"] else None},
            "note_limit_words": V5.NOTE_WORDS if b["notes"] else None,
            "note_system_sentence": V5.NOTE_SYSTEM_SENTENCE if b["notes"] else None,
            "sideways_text": V5.SIDEWAYS_TEXT, "sideways_frozen_pattern": V5.SIDEWAYS_FROZEN.pattern,
            "oracle_reflectance_words": F.ORACLE_REFLECTANCE_WORDS, "unknown_reflectance": UNKNOWN_REFLECTANCE,
            "facts_sha256": F.sha256_json(ctx["facts"]), "facts_sources": ctx["facts_sources"],
            # texts generated by final_common / final_robustness functions (not constants): bind them too, so a change
            # of their wording can never mix with requests already in a ledger
            "oracle_notes_sha256": F.sha256_json({eid: {str(k): [final_oracle_note(f, k), final_oracle_note(f, k, plain=True)]
                                                        for k in range(1, 13)} for eid, f in ctx["facts"].items()}),
            "facts_blocks_sha256": F.sha256_json({eid: facts_block(f)["text"] for eid, f in ctx["facts"].items()}),
            "reasoning_cap": CAP, "painted_wall_convention": {"text": F.PAINTED_WALL_CONVENTION, "after": CONVENTION_AFTER},
            "frames_dataset": {"path": str(DATASET), "manifest_sha256": F.sha256_file(DATASET / "manifest.json")},
            "p_opening_not_asked": sorted(e for e, x in load_dataset(DATASET)["episodes"].items() if not x["opening_frames"]),
            "p_opening_frames": "the walk's opening_frames in stage2_frames (episodes.json), not the frozen item's"}
    if v["kind"] == "facts":
        body["facts_header"] = FACTS_HEADER
    if v["kind"] == "paraphrase":
        body["paraphrases"] = {"source": ctx["paraphrase_source"], "n": v["paraphrase"],
                               "scope": "user text (every text block); system text unchanged",
                               "substitutions": ctx["paraphrases"], "conditions": v["conditions"]}
    if v["kind"] == "marker":
        body["alt_marker"] = {"manifest_sha256": ctx["alt_manifest_sha256"], "style": FR.ALT_STYLE,
                              "text_change": FR.MARKER_WORD}
    if v["kind"] in ("memory_control", "facts"):
        controls = json.loads(FR.CONTROLS.read_text())
        body["controls_json"] = {"path": str(FR.CONTROLS), "sha256": F.sha256_file(FR.CONTROLS),
                                 "spec": controls["facts_in_text"] if v["kind"] == "facts"
                                 else controls["memory_controls"][v["control"]]}
    if v["kind"] == "memory_control":
        body["control"] = {"condition": CONTROL_CONDITION[v["control"]], "families": CONTROL_FAMILIES[v["control"]],
                           "min_round": CONTROL_MIN_ROUND[v["control"]], "builder": "final_robustness.context_blocks",
                           "notes_from": "the model's final variant (own guided notes)" if v["control"] == "notes_only"
                           else None}
    if free:   # only FREE_TEXT runs carry it, as in final_s2_prompts
        body["answer_format_line"] = V5.FORMAT_LINE
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def make_context(vid, *, notes=None, paraphrases=None, notes_stopped=None):
    """Everything a variant's requests depend on besides the dataset: final facts, paraphrase pairs, alternative
    frames, the final run's notes (memory:notes_only; check() passes placeholders) and the note chains that stop
    early (final_notes_for)."""
    v = parse_variant(vid)
    facts, sources = final_facts(load_dataset())
    ctx = {"facts": facts, "facts_sources": sources, "shuffle": True, "notes": None}
    if v["kind"] == "paraphrase":
        table = load_paraphrases(paraphrases)
        if v["paraphrase"] > paraphrase_count(table):
            raise ValueError(f"{vid}: only {paraphrase_count(table)} paraphrases per template")
        ctx["paraphrases"] = {tid: t["paraphrases"][v["paraphrase"] - 1]["substitutions"] for tid, t in table.items()}
        ctx["paraphrase_source"] = (str(PARAPHRASES), F.sha256_file(PARAPHRASES)) if paraphrases is None else \
            ("in-memory table (tests)", F.sha256_json(table))
        ctx["paraphrase_hits"] = Counter()
    if v["kind"] == "marker":
        ctx["alt"] = load_alt_frames(ALT_MARKER)
        ctx["alt_manifest_sha256"] = F.sha256_file(ALT_MARKER / "manifest.json")
    if v["control"] == "notes_only":
        if notes is None:
            raise ValueError("memory:notes_only needs the final variant's notes")
        ctx["notes"] = notes
        ctx["notes_stopped"] = notes_stopped or {}
    return ctx


def _fix_headers(text):
    for a, b in HEADER_FIXES:
        text = text.replace(a, b)
    return text


def _paraphrase_blocks(blocks, tid, ctx):
    """Apply template tid's substitutions to the request's user text blocks (FR.apply_paraphrase: every original must
    be found in the request)."""
    texts = [b["text"] for b in blocks if b["type"] == "text"]
    new = iter(FR.apply_paraphrase(texts, ctx["paraphrases"][tid]))
    ctx["paraphrase_hits"][tid] += 1
    return [{**b, "text": next(new)} if b["type"] == "text" else b for b in blocks]


def control_requests(ds, eids, control, ctx):
    """memory:<control> requests: the final memory questions under the context of FR.context_blocks (controls.json)."""
    catalogue_ids = sorted(spec.material_type_of())
    cond = CONTROL_CONDITION[control]
    out = []
    for item in (r for r in ds["items"] if r["family"] in CONTROL_FAMILIES[control] and r["episode_id"] in eids):
        ep = ds["episodes"][item["episode_id"]]
        question = {"type": "text", "text": prompts.question_text(item, ep)}
        schema = prompts.schema(item["family"], catalogue_ids)
        for k in item["rounds"]:
            if k < CONTROL_MIN_ROUND[control]:
                continue        # notes_only at k = 1: no notes (= M_blind); invariance: two earlier photos needed
            m_note = None
            if control == "notes_only":
                note = ctx["notes"].get(item["episode_id"], {}).get(k - 1)
                stop = ctx.get("notes_stopped", {}).get(item["episode_id"])
                if note is None and stop and k - 1 >= stop["empty_note"]:
                    continue    # the final run's chain stopped at an empty note; its M_note skips this round too
                if note is None:
                    raise ValueError(f"{item['episode_id']}: the final run has no note after Image {k - 1}")
                m_note = prompts.context_blocks("M_note", ep, k=k, note=V5.limit_note(note))   # final M_note context
            context = FR.context_blocks(control, ep, k=k, m_note_blocks=m_note)
            out.append(runner._make(ds, phase="memory", condition=cond, family=item["family"], item=item, episode=ep,
                                    blocks=context + [question], schema=schema, max_tokens=item["max_tokens"], k=k))
    return out


def facts_block(facts):
    """facts_in_text: FR.facts_text on this walk's final facts (markers, opening_key, omitted_markers: the markers the
    oracle notes leave out are left out here too, as their reference is not known to be right)."""
    return {"type": "text", "text": FR.facts_text(facts)}


def light_preview(ds, requests, out):
    """runner.write_preview without the contact sheets (prompts.md only)."""
    preview = out / "preview"
    preview.mkdir(exist_ok=True)
    shown = {}
    for r in requests:
        shown.setdefault((r["family"], r["condition"]), r)
    lines = ["# Model-input preview", "", "System prompt (first request):", "", "```",
             requests[0]["system"] if requests else "", "```", ""]
    for (family, condition), r in shown.items():
        lines += [f"## {family} / {condition}" + (f" / round {r['round']}" if r["round"] else ""), "",
                  f"item `{r['item_id']}`, max_tokens {r['max_tokens']}, temperature {r['temperature']}", "", "```"]
        lines += [f"[{b['path']}]" if b["type"] == "image" else b["text"] for b in r["blocks"]]
        lines += ["```", "", "Answer schema: `" + json.dumps(r["schema"])[:600] + "`", ""]
    (preview / "prompts.md").write_text("\n".join(lines) + "\n")


@contextmanager
def applied(vid, ctx, free=False):
    """Patch the frozen modules for one final variant; restore everything afterwards."""
    v = parse_variant(vid)
    b = BASES[v["base"]]
    rec = variant_record(vid, ctx, free)
    saved_spec = {k: getattr(spec, k) for k in [*b["spec"], "PROMPT_VERSION"]}
    p_names = ("question_text", "schema", "system_text", "context_blocks", "oracle_note", "image_blocks",
               "SURFACE_QUESTIONS")
    r_names = ("RUNNER_VERSION", "note_request", "build_requests", "_make", "ADAPTIVE_MAX_TOKENS",
               "note_rounds_needed", "write_preview")
    saved_p = {k: getattr(prompts, k) for k in p_names}
    saved_r = {k: getattr(runner, k) for k in r_names}
    saved_load, saved_score = dataset_mod.load, scoring.score_run
    q, s, st, cb, ib = (saved_p[k] for k in ("question_text", "schema", "system_text", "context_blocks", "image_blocks"))
    items_by_id = {}
    try:
        for k, val in b["spec"].items():
            setattr(spec, k, val)
        spec.PROMPT_VERSION = f"{saved_spec['PROMPT_VERSION']}+{TAG}+{vid}" + ("+answer_format" if free else "")
        runner.RUNNER_VERSION = (f"{saved_r['RUNNER_VERSION']}+{TAG}:{vid}:{rec['sha256'][:12]}"
                                 + ("+free_text_answers" if free else ""))
        prompts.SURFACE_QUESTIONS = dict(FINAL_SURFACE)
        runner.ADAPTIVE_MAX_TOKENS = f"{CAP} + answer budget"     # recorded in the runner manifest

        def load(path):
            ds = finalize_ds(load_dataset(path), ctx)
            items_by_id.update({r["item_id"]: r for r in ds["items"]})
            return ds
        dataset_mod.load = load

        def question_text(item, episode, **kw):
            if item["family"] == "P_opening":     # the walk's opening frames (stage2_frames), not the frozen item's
                item = {**item, "opening_frames": list(episode["opening_frames"])}
            text = q(item, episode, **kw)
            if item["family"] == "B_passage" and item["direction"] == "d1":   # see PASSAGE_VERTICAL_REMOVED
                line = spec.PASSAGE_VERTICAL_RULE + "\n"
                if text.count(line) != 1:
                    raise ValueError(f"{item['item_id']}: passage vertical rule not found once")
                text = text.replace(line, "")
            if item["family"] in CONVENTION_AFTER:
                anchor = CONVENTION_AFTER[item["family"]]
                if text.count(anchor) != 1:
                    raise ValueError(f"{item['item_id']}: {anchor!r} not found once")
                text = text.replace(anchor, f"{anchor} {F.PAINTED_WALL_CONVENTION}")
            if item["family"] == "P_opening":
                for a, b_ in OPENING_EDITS:
                    if text.count(a) != 1:
                        raise ValueError(f"{item['item_id']}: {a!r} not found once")
                    text = text.replace(a, b_)
            if item["family"] in ("P_surface", "M_recall") and F.S2_REFLECTANCE_QUESTION not in text:
                raise ValueError(f"{item['item_id']}: final reflectance question missing")
            if item["family"] == "M_recall":      # no finish question in M_recall: the rule without that clause
                if text.count(F.S2_PAINT_SENTENCE) != 1:
                    raise ValueError(f"{item['item_id']}: paint sentence not found once")
                text = text.replace(F.S2_PAINT_SENTENCE, F.S2_PAINT_SENTENCE_RECALL)
            text = V5.sideways_rewrite(text)
            text = permute_options(text, item, v["rotation"], ctx["shuffle"])
            if b["forced"]:
                text = V1._strip_text(text)
            if free:
                text += "\n" + V5.format_line(prompts.schema(item["family"], sorted(spec.material_type_of())))
            return text
        prompts.question_text = question_text
        if b["forced"]:
            prompts.schema = lambda *a, **k: V1._strip_schema(s(*a, **k))

        def system_text(catalogue_text):
            text = st(strip_paint_line(catalogue_text))
            if getattr(_TL, "note", False):
                if V5.SYSTEM_JSON_SENTENCE not in text:
                    raise ValueError("note system sentence")
                text = text.replace(V5.SYSTEM_JSON_SENTENCE, V5.NOTE_SYSTEM_SENTENCE)
            if b["forced"]:
                text = V1._strip_text(text)
            if v["kind"] == "marker":
                text = FR.marker_text(text)          # "red" markers -> "blue" (the alternative style)
            return text
        prompts.system_text = system_text

        def context_blocks(*a, **k):
            return [{**x, "text": _fix_headers(x["text"])} if x["type"] == "text" else x for x in cb(*a, **k)]
        prompts.context_blocks = context_blocks
        prompts.oracle_note = final_oracle_note

        if v["kind"] == "marker":
            def image_blocks(episode, frames):
                alt = ctx["alt"][episode["episode_id"]]
                out = []
                for k in frames:
                    path, digest = alt[k]
                    out += [{"type": "text", "text": f"Image {k}:"},
                            {"type": "image", "path": str(path), "sha256": digest}]
                return out
            prompts.image_blocks = image_blocks

        def _make(ds, **kw):
            blocks = kw["blocks"]
            if v["kind"] == "facts" and kw["family"] == "A_exposure":
                # the 12 photos, then the facts block, then the unchanged S2-A question (controls.json)
                blocks = blocks[:-1] + [facts_block(ctx["facts"][kw["episode"]["episode_id"]]), blocks[-1]]
            if v["kind"] == "paraphrase":
                blocks = _paraphrase_blocks(blocks, template_of(kw["item"], b["notes"]), ctx)
            if v["kind"] == "marker":
                blocks = [{**x, "text": FR.marker_text(x["text"])} if x["type"] == "text" else x for x in blocks]
            kw = {**kw, "blocks": blocks}
            with _MAKE_LOCK:     # adaptive models: max_tokens = reasoning cap + this request's answer budget
                runner.ADAPTIVE_MAX_TOKENS = CAP + kw["max_tokens"]
                try:
                    return saved_r["_make"](ds, **kw)
                finally:
                    runner.ADAPTIVE_MAX_TOKENS = f"{CAP} + answer budget"
        runner._make = _make

        if b["notes"]:
            nr = saved_r["note_request"]

            def note_request(ds, episode, k, previous):
                _TL.note = True
                try:
                    return nr(ds, episode, k, V5.limit_note(previous))
                finally:
                    _TL.note = False
            runner.note_request = note_request
        br = saved_r["build_requests"]

        def build_requests(ds, eids, phases, notes=None):
            if v["kind"] == "memory_control":
                return control_requests(ds, eids, v["control"], ctx) if "memory" in phases else []
            if notes is not None:
                notes = {e: {k: V5.limit_note(t) for k, t in ks.items()} for e, ks in notes.items()}
            reqs = br(ds, eids, phases, notes)
            if v["families"]:
                reqs = [r for r in reqs if r["family"] in v["families"]]
            if v["conditions"]:
                reqs = [r for r in reqs if r["phase"] != "memory" or r["condition"] in v["conditions"]]
            if v["rotation"]:
                reqs = [r for r in reqs if rotation_applies(items_by_id[r["item_id"]], v["rotation"])]
            return reqs
        runner.build_requests = build_requests
        if v["kind"] == "memory_control":
            runner.note_rounds_needed = lambda ds, eids: {}
        runner.write_preview = light_preview
        scoring.score_run = lambda *a, **k: None    # the frozen scorer reads the frozen key; final scoring is separate
        yield rec
    finally:
        for k, val in saved_spec.items():
            setattr(spec, k, val)
        for k, val in saved_p.items():
            setattr(prompts, k, val)
        for k, val in saved_r.items():
            setattr(runner, k, val)
        dataset_mod.load, scoring.score_run = saved_load, saved_score


# ── building every request of a variant (check, export, preflight) ────────────
def note_chains(ds, eids, completed=None, placeholder=None):
    """The guided / free note chains exactly as runner.run builds them. completed(request_id) -> ledger record (export)
    or placeholder text (check). Returns (note requests, {eid: {k: text}})."""
    reqs, notes = [], {}
    for eid, rounds in sorted(runner.note_rounds_needed(ds, set(eids)).items()):
        previous, texts = None, {}
        for k in range(1, rounds + 1):
            req = runner.note_request(ds, ds["episodes"][eid], k, previous)
            reqs.append(req)
            if placeholder is not None:
                text = f"{placeholder} {eid} after Image {k}."
            else:
                record = completed(req["request_id"])
                if record is None or not record.get("response_text", "").strip():
                    break
                text = record["response_text"].strip()
            previous = texts[k] = text
        notes[eid] = texts
    return reqs, notes


def variant_requests(vid, eids, phases, completed=None, placeholder=None):
    """Every request of a variant (inside applied()): the runner's requests, then the note chains and M_note."""
    ds = dataset_mod.load(DATASET)
    v = parse_variant(vid)
    reqs = runner.build_requests(ds, set(eids), phases)
    if "memory" in phases and BASES[v["base"]]["notes"] and v["kind"] != "memory_control":
        notes_reqs, notes = note_chains(ds, eids, completed, placeholder)
        reqs += notes_reqs
        reqs += [r for r in runner.build_requests(ds, set(eids), ("memory",), notes=notes) if r["condition"] == "M_note"]
    return ds, reqs


def request_text(r):
    return r["system"] + "\n" + "\n".join(b["text"] for b in r["blocks"] if b["type"] == "text")


def family_schema(r):
    sch = r["schema"]
    if sch is not None and set(sch.get("properties", {})) == set(prompts.SECTIONS.values()):
        sch = sch["properties"][prompts.SECTIONS[r["family"]]]["anyOf"][0]
    return sch


def illegal_values(gold, schema, path=""):
    """Gold values the request's answer schema does not allow (None / not_determinable skipped; a list for a string
    field = accepted alternatives, each checked). Returns [(path, value)]."""
    if gold is None or gold == ND:
        return []
    t = schema.get("type")
    if t == "object":
        if not isinstance(gold, dict):
            return [(path, gold)]
        return [x for k, val in gold.items() if k in schema["properties"]
                for x in illegal_values(val, schema["properties"][k], f"{path}.{k}")]
    if t == "array":
        return [x for val in (gold if isinstance(gold, list) else [gold]) for x in illegal_values(val, schema["items"], path)]
    vals = gold if isinstance(gold, list) else [gold]
    return [(path, x) for x in vals if x not in (None, ND) and x not in schema["enum"]]


PAINT_RE = re.compile(r"\b(" + "|".join(sorted(F.PAINT_ENTRIES)) + r")\b")
IMAGES_ONE_RE = re.compile(r"Images (\d+) to \1\b|Images \d+\)")


def assert_request(r, v, settings, item=None, ctx=None):
    """The final-protocol assertions on one built request (check() and preflight)."""
    t = request_text(r)
    for note in ((ctx or {}).get("notes") or {}).get(r["episode_id"], {}).values():
        t = t.replace(V5.limit_note(note), "")   # memory:notes_only: the model's own notes are its words, not the protocol's
    fam = r["family"]
    sch = family_schema(r)
    js = json.dumps(r["schema"])
    assert not PAINT_RE.search(t) and not PAINT_RE.search(js), (r["key"], "paint entry")
    assert "paint or thin coating" not in t, (r["key"], "paint type")
    assert PAINT_TYPE_LINE not in r["system"] and FINAL_CATALOGUE in r["system"], r["key"]
    assert not IMAGES_ONE_RE.search(t), (r["key"], IMAGES_ONE_RE.search(t).group(0))
    assert "Slats, lattice" not in t and "MJ/(m3 K)" not in t and "opposite to the walk" not in t, r["key"]
    forced = BASES[v["base"]]["forced"]
    if forced and fam != "note":
        assert NS not in t and NS not in js, (r["key"], "not_sure in forced choice")
    if fam in ("P_surface", "M_recall"):
        if v["kind"] != "paraphrase":
            assert t.count(F.S2_REFLECTANCE_QUESTION) == 1 and F.S2_REFLECTANCE_FROZEN not in t, (r["key"], "reflectance")
            paint = F.S2_PAINT_SENTENCE if fam == "P_surface" else F.S2_PAINT_SENTENCE_RECALL
            assert t.count(paint) == 1, (r["key"], "paint sentence")
            if fam == "M_recall":
                assert F.S2_PAINT_SENTENCE not in t and "finish question" not in t, (r["key"], "recall paint sentence")
            if fam == "P_surface":
                assert t.count(F.S2_FINISH_PRECEDENCE) == 1, (r["key"], "finish precedence")
        enum = sch["properties"]["reference_entry"]["enum"]
        assert enum == list(F.FINAL_ENTRIES) + ["other"] + ([] if forced else [NS]), (r["key"], "entry enum")
    if fam == "P_opening":
        props = sch["properties"]
        for f in ("width", "see_through"):
            assert F.OPENING_NA in props[f]["enum"], (r["key"], f)
        if v["kind"] != "paraphrase":
            assert t.count(F.OPENING_NA_SENTENCE) == 2 and t.count(F.DOOR_STATE_SENTENCE) == 1, (r["key"], "S2-O wording")
    if fam in ("D_same_type", "M_applyD") and v["kind"] != "paraphrase":
        assert F.TYPE_LIST_TEXT in t and prompts.d_type_list() == F.TYPE_LIST_TEXT, (r["key"], "type list")
    if fam in CONVENTION_AFTER and v["kind"] != "paraphrase":   # (paraphrases reword it: their original must be found)
        assert t.count(F.PAINTED_WALL_CONVENTION) == 1, (r["key"], "painted-wall convention")
        assert f"{CONVENTION_AFTER[fam]} {F.PAINTED_WALL_CONVENTION}" in t, (r["key"], "convention placement")
    elif fam not in CONVENTION_AFTER:
        assert F.PAINTED_WALL_CONVENTION not in t, (r["key"], "convention outside its families")
    # every image number the request ties to the OPENING is one of the walk's (stage2_frames) opening frames
    ep = load_dataset(DATASET)["episodes"][r["episode_id"]]
    named = [int(n) for n in re.findall(r"OPENING(?: marked)? in Image (\d+)", t)]
    for phrase in re.findall(r"OPENING \((?:shown in )?(Images? [^)]*)\)", t):
        named += [int(n) for n in re.findall(r"\d+", phrase)]
    assert set(named) <= set(ep["opening_frames"]), (r["key"], "names a frame without the OPENING", named)
    if fam == "P_opening":
        shown = re.search(r"opening marked OPENING \(shown in (Images? [^)]*)\)", t).group(1)
        assert [int(n) for n in re.findall(r"\d+", shown)] == ep["opening_frames"], (r["key"], shown)
    if v["kind"] != "marker":
        sha = {f["index"]: f["sha256"] for f in ep["frames"]}
        for i, blk in enumerate(r["blocks"]):
            if blk["type"] == "image":
                k = int(r["blocks"][i - 1]["text"][6:-1])
                assert blk["sha256"] == sha[k] and blk["path"] == f"images/{r['episode_id']}/image_{k:02d}.jpg", r["key"]
    if fam in ("A_exposure", "B_passage", "M_applyA") and v["kind"] != "paraphrase":
        assert "- SEALED: Close and tightly seal" in t, (r["key"], "SEALED")
        assert ("Scenario definitions" not in t) or (V5.GLASS_LINE.strip() in t), r["key"]
        if fam == "M_applyA":
            assert "Sideways weather:" in t and t.count("parallel rays") == 2, r["key"]
        elif (r["item_id"] or "").split(":")[2:3] == ["d2"]:
            assert "Sideways weather:" in t and "parallel rays" not in t, r["key"]
    if fam == "note":
        assert V5.NOTE_SYSTEM_SENTENCE in r["system"] and V5.SYSTEM_JSON_SENTENCE not in r["system"], r["key"]
        if v["kind"] == "paraphrase":
            pass
        elif BASES[v["base"]]["notes"] == "guided":
            assert F.NOTE_APPEARANCE_FINAL in t, (r["key"], "note appearance")
        else:
            assert V5.FREE_NOTE_REQUEST in t, r["key"]
    else:
        assert V5.NOTE_SYSTEM_SENTENCE not in r["system"], r["key"]
    if r["condition"] in ("M_oracle", "M_oracle_plain"):
        assert "shiny" not in t, (r["key"], "oracle wording")
    # decoding: reasoning cap
    if settings["closed"] and runner.MODELS[settings["model"]]["thinking"] == "adaptive":
        assert r["max_tokens"] == CAP + (NOTE_BUDGET if fam == "note" else item["max_tokens"]), r["key"]
        assert r["thinking_budget"] == f"adaptive:{settings['effort']}" and r["temperature"] is None, r["key"]
    else:
        assert r["thinking_budget"] == CAP, r["key"]
        assert r["max_tokens"] == CAP + (NOTE_BUDGET if fam == "note" else item["max_tokens"]), r["key"]
    # option order: every list presented as the variant's permutation, not_sure last
    if item is not None and fam != "note" and ctx is not None and v["kind"] != "paraphrase":
        for canonical, presented in option_orders(item, v["rotation"], ctx["shuffle"]):
            assert sorted(canonical) == sorted(presented) and (NS not in presented or presented[-1] == NS), r["key"]
            joiner = "\n" if canonical[0].startswith("- ") else ", "
            shown = joiner.join(x for x in presented if not (forced and x == NS))
            assert shown in t, (r["key"], "option order", shown[:80])
    images = [b for b in r["blocks"] if b["type"] == "image"]
    if r["condition"] in ("vision", "thinking", "M0"):
        assert len(images) == 12, r["key"]
    if r["condition"] in ("blind", "M_blind", "M_notes_only"):
        assert not images, r["key"]
    if v["kind"] == "marker":
        for b in images:
            assert str(ALT_MARKER) in b["path"], r["key"]
        assert not re.search(r"\bred\b", t) and "Numbered blue markers" in r["system"], (r["key"], "marker colour words")
    else:
        assert "Numbered red markers" in r["system"], r["key"]
    if fam == "A_exposure" and v["kind"] == "facts":
        assert t.count(FACTS_HEADER) == 1, r["key"]


def gold_problems(r, gold_rows, forced):
    """Gold values that are not legal options of the request (forced choice: a not_sure key is reported apart)."""
    row = gold_rows.get(r["item_id"]) if r["item_id"] else None
    if row is None:
        return [], []
    bad = illegal_values(row["gold"], family_schema(r))
    unscorable = [x for x in bad if forced and x[1] == NS]
    return [x for x in bad if x not in unscorable], unscorable


def robustness_episodes():
    if F.SPLITS.exists():
        return list(F.load_splits()["robustness"]["episodes"]), "splits.json"
    return list(FALLBACK_ROBUSTNESS), "fallback (splits.json missing)"


def split_episodes(split):
    ds = load_dataset()
    every = sorted(ds["episodes"])
    if split == "all":
        return every
    if split == "robustness":
        return robustness_episodes()[0]
    if not F.SPLITS.exists():
        raise SystemExit(f"--split {split}: {F.SPLITS} does not exist yet; pass --episodes")
    b = F.load_splits()["buildings"]
    return [e for e in every if b[F.building_of_episode(e)] == split]


# ── check ─────────────────────────────────────────────────────────────────────
def check(open_tag, closed_model, effort="high", verbose=True):
    """Build every request of every variant for one open tag and one closed model, offline; assert the protocol."""
    global KEYS_STRICT
    KEYS_STRICT = False            # report keys built before stage2_frames instead of stopping
    ds0 = load_dataset()
    all_eps = sorted(ds0["episodes"])
    _, fsrc = final_facts(ds0)
    if fsrc.get("keys_stale"):
        print(f"WARNING keys: {fsrc['keys_stale']['what']}; {fsrc['keys_stale']['count']} differences in "
              f"{fsrc['keys_stale']['episodes']} (runs refuse until rebuilt)")
    rob, rob_src = robustness_episodes()
    gold_rows, gold_src = final_gold(ds0)
    print(f"key for the legality check: {gold_src}; robustness walks: {rob_src} {rob}")
    para = None if PARAPHRASES.exists() else FR.paraphrases_json()     # the table agent robustness writes
    print(f"paraphrases: {PARAPHRASES if para is None else 'final_robustness.paraphrases_json() (file not written yet)'}")
    n_par = paraphrase_count(load_paraphrases(para))
    report = {}
    for model, eff in ((open_tag, None), (closed_model, effort)):
        if not model:
            continue
        settings, cfg = model_settings(model, eff)
        apply_settings(settings)
        free = settings["free_text"]
        counts = {}
        for vid in all_variant_ids(max(n_par, 1)):
            v = parse_variant(vid)
            if v["kind"] == "marker":
                try:
                    load_alt_frames(ALT_MARKER)
                except (FileNotFoundError, ValueError) as e:
                    print(f"  {vid}: skipped ({e})")
                    continue
            notes = None
            if v["control"] == "notes_only":
                notes = {e: {k: f"(check note) {e} after Image {k}." for k in range(1, 13)} for e in rob}
            ctx = make_context(vid, notes=notes, paraphrases=para)
            eids = rob if v["robust"] else all_eps
            with applied(vid, ctx, free=free) as rec:
                ds, reqs = variant_requests(vid, eids, v["phases"], placeholder="(check note)")
                items = {r["item_id"]: r for r in ds["items"]}
                bad, unscorable = [], []
                for r in reqs:
                    assert_request(r, v, settings, items.get(r["item_id"]), ctx)
                    if free and r["family"] != "note":
                        line = V5.format_line(family_schema(r))
                        assert request_text(r).endswith("\n" + line), r["key"]
                        got = prompts.parse(r["family"], V5.filled_template(line, family_schema(r)),
                                            sorted(spec.material_type_of()))
                        assert got["valid"], (r["key"], got["errors"])
                    b_, u_ = gold_problems(r, gold_rows, BASES[v["base"]]["forced"])
                    bad += [(r["key"], x) for x in b_]
                    unscorable += [(r["key"], x) for x in u_]
                assert not bad, f"{vid}: {len(bad)} gold values are not legal options, e.g. {bad[:5]}"
                if v["kind"] == "paraphrase":      # FR.apply_paraphrase raised if any original was missing
                    print(f"    templates paraphrased: {dict(sorted(ctx['paraphrase_hits'].items()))}")
                if v["kind"] == "memory_control":
                    _check_control(v["control"], reqs)
                if v["kind"] == "rotation":
                    assert reqs and all(rotation_applies(items[r["item_id"]], v["rotation"]) for r in reqs)
            if v["kind"] == "stability":          # outside applied(): it builds the main variant itself
                _check_stability(vid, v, eids, reqs, free)
            uniq = {r["request_id"] for r in reqs}
            fam = Counter(r["family"] for r in {r["request_id"]: r for r in reqs}.values())
            counts[vid] = {"requests": len(uniq), "walks": len(eids), "by_family": dict(sorted(fam.items())),
                           "forced_not_sure_gold_cells": len(unscorable), "sha": rec["sha256"][:12]}
            print(f"  {model} {vid}: {len(uniq)} requests on {len(eids)} walks {dict(sorted(fam.items()))}"
                  + (f"; forced-choice cells keyed not_sure (unscorable in S2-X): {len(unscorable)}" if unscorable else ""))
            if verbose and vid == "final" and model == open_tag:
                _print_examples(reqs)
        report[model] = counts
    _check_rotation_reference()
    _check_oracle_and_facts(ds0)
    print("check ok")
    return report


def _check_stability(vid, v, eids, reqs, free):
    """A stability rerun asks exactly the main variant's questions (same texts), under new request ids."""
    base = v["base"]
    with applied(base, make_context(base), free=free):
        _, main = variant_requests(base, eids, v["phases"], placeholder="(check note)")
    main = {r["key"]: r for r in main if not v["families"] or r["family"] in v["families"] or r["family"] == "note"}
    mine = {r["key"]: r for r in reqs}
    assert set(mine) == set(main), (vid, len(mine), len(main))
    for k, r in mine.items():
        assert r["blocks"] == main[k]["blocks"] and r["system"] == main[k]["system"] and r["request_id"] != main[k]["request_id"], k


def _check_control(control, reqs):
    """The memory controls' contexts are exactly controls.json's (FR builders)."""
    assert reqs, control
    for r in reqs:
        imgs = [b for b in r["blocks"] if b["type"] == "image"]
        texts = [b["text"] for b in r["blocks"] if b["type"] == "text"]
        k = r["round"]
        assert r["family"] in CONTROL_FAMILIES[control] and k >= CONTROL_MIN_ROUND[control], r["key"]
        if control == "current_photo_only":
            assert len(imgs) == 1 and texts[:2] == [FR.CURRENT_PHOTO_ONLY.format(k=k), f"Image {k}:"], r["key"]
        elif control == "notes_only":
            assert not imgs and texts[0].startswith(FR.M_NOTE_INTRO) and FR.notes_header(k) in texts[0], r["key"]
            assert texts[0].endswith(">>>\n" + FR.NOTES_ONLY_LAST_LINE.format(k=k)) and "Current view" not in texts[0]
        else:
            labels = [int(x[6:-1]) for x in texts if re.fullmatch(r"Image \d+:", x)]
            assert labels == FR.invariance_order(r["episode_id"], k) and sorted(labels) == list(range(1, k + 1)), r["key"]
            assert labels != sorted(labels) and labels[-1] == k, r["key"]
            line = texts.index(f"You have walked through Images 1 to {k} so far; Image {k} is your current view.")
            assert texts[line - 1] == f"Image {k}:", r["key"]       # M_full's own sentence right after the photos


def _check_rotation_reference():
    """On the final wording (unshuffled), rotation 0 reproduces final_s2_prompts.shuffle_options exactly, and rotation r
    moves every 3-5-option list of a rotation family r places (other lists keep their main-run order)."""
    ctx = {**make_context("final"), "shuffle": False}
    with applied("final", ctx):
        ds = dataset_mod.load(DATASET)
        n = 0
        for item in ds["items"]:
            text = prompts.question_text(item, ds["episodes"][item["episode_id"]])   # final wording, frozen order
            assert permute_options(text, item) == V5.shuffle_options(text, item)[0], item["item_id"]
            n += 1
            if item["family"] in ROTATION_FAMILIES:
                base, rot = option_orders(item), option_orders(item, 1)
                for (c, p0), (_, p1) in zip(base, rot):
                    if len(c) in ROTATABLE_SIZES:
                        m0 = [x for x in p0 if x != NS]
                        assert [x for x in p1 if x != NS] == m0[1:] + m0[:1]
                    else:
                        assert p1 == p0
    print(f"option order ok on {n} items (rotation 0 = final_s2_prompts.shuffle_options on the final wording)")


def _check_oracle_and_facts(ds):
    facts, sources = final_facts(ds)
    rules = Counter(m["rule"] for f in facts.values() for m in f["markers"].values())
    for eid, f in facts.items():
        for k in range(1, 13):
            for plain in (False, True):
                note = final_oracle_note(f, k, plain=plain)
                assert not PAINT_RE.search(note) and "paint or thin coating" not in note and "shiny" not in note
        assert not PAINT_RE.search(facts_block(f)["text"]) and "paint or thin coating" not in facts_block(f)["text"]
    print(f"oracle notes / facts ok: paint rule {dict(rules)}; sources {sources}")


def _print_examples(reqs):
    seen = set()
    print("\n  System text (first request; the catalogue is the final one):\n" + reqs[0]["system"] + "\n")
    for r in reqs:
        key = (r["family"], r["condition"].split(":")[0])
        if key in seen or (r["condition"] not in ("vision", "thinking", "M_note", "note", "M_oracle", "M_oracle_plain", "M_full")):
            continue
        seen.add(key)
        texts = [b["text"] if b["type"] == "text" else "[image]" for b in r["blocks"]]
        body = "\n".join(texts) if r["condition"] not in ("vision", "thinking") else "⟦WALK-12⟧\n" + texts[-1]
        print(f"  ── example {r['family']} / {r['condition']} ({r['item_id'] or r['episode_id']}, round {r['round']}, "
              f"max_tokens {r['max_tokens']}):\n{body}\n")


# ── stage2_frames: OPENING callouts removed where the annotator marked them wrong ──────────────────────────────────
FRAMES_RULE = ("a frame loses its OPENING callout (box, label and arrow) when the annotator's boundary_visibility answer "
               "for it (annotations/annotator_1_stage2.json) has object_match == 'no' (the boxed "
               "object is not the boundary) or box_correct == 'no' (the box is wrong); the frame leaves the walk's "
               "opening_frames; markers and every other frame are unchanged")
ARROW_SENTENCE = spec.DIRECTION_ARROW_SENTENCE.strip()


def frame_flags(ds):
    """{(episode, frame): their boundary_visibility answer} for every flagged frame (FRAMES_RULE); every flagged frame
    must carry a drawn box or callout."""
    ann = {e["episode_id"]: e for e in json.loads(F.ANN_S2.read_text())["episodes"]}
    out = {}
    for eid, ep in sorted(ds["episodes"].items()):
        drawn = {f["index"]: f for f in ep["frames"]}
        for fid, v in sorted((ann[eid]["answers"].get("boundary_visibility") or {}).items()):
            if v.get("object_match") == "no" or v.get("box_correct") == "no":
                k = int(fid[1:])
                if not (drawn[k]["opening_box"] or drawn[k]["opening_callout"]):
                    raise ValueError(f"{eid} {fid}: flagged but nothing is drawn there")
                out[(eid, k)] = {key: v.get(key) for key in ("visibility", "object_match", "box_correct", "notes")}
    return out


def _callout_regions(box, anchor, size, margin=48):
    """Pixel rectangles that may change when the callout is removed: the box (+ its label above or below) and the
    arrow (+ its label), widened by `margin` and snapped out to the 8 px JPEG blocks."""
    from blockmind.level2 import render
    w, h = size
    rects = []
    if box is not None:
        x0, y0, x1, y1 = (render.to_pixel(box[0], w), render.to_pixel(box[1], h), render.to_pixel(box[2], w),
                          render.to_pixel(box[3], h))
        rects.append((x0, y0 - 60, x1 + 160, y1 + 60))          # label (<= 150 x 40 px) above or inside the top edge
    if anchor is not None:
        ax, ay = render.to_pixel(anchor[0], w), render.to_pixel(anchor[1], h)
        tx = min(max(ax + (110 if ax < w / 2 else -110), 0), w - 1)
        ty = min(max(ay + (110 if ay < h / 2 else -110), 0), h - 1)
        rects.append((min(ax, tx) - 80, min(ay, ty) - 60, max(ax, tx) + 80, max(ay, ty) + 60))
    out = []
    for x0, y0, x1, y1 in rects:
        x0, y0, x1, y1 = x0 - margin, y0 - margin, x1 + margin, y1 + margin
        out.append((max(0, x0 // 8 * 8), max(0, y0 // 8 * 8), min(w, -(-x1 // 8) * 8), min(h, -(-y1 // 8) * 8)))
    return out




def check_frames(out=None, sheet=None):
    """Verify stage2_frames against S2_RING: hashes, byte-identical files and frames, changed pixels only inside the
    callout regions, opening_frames, and write a before / after contact sheet of every changed frame."""
    from PIL import Image, ImageChops, ImageDraw
    out = Path(out or F.S2_FRAMES)
    new = _FROZEN_LOAD(out)                         # every recorded file hash verified
    ring = load_dataset(F.S2_RING)
    fm = new["manifest"]["final_frames"]
    flags = frame_flags(ring)
    assert {(c["episode_id"], c["frame"]) for c in fm["changed_frames"]} == set(flags)
    for name in ("items.jsonl", "answers.jsonl", "oracle_facts.json", "qc.json", "catalogue.txt", "material_types.json"):
        assert (out / name).read_bytes() == (F.S2_RING / name).read_bytes(), name
    n_same, report, tiles = 0, [], []
    for eid, ep in sorted(new["episodes"].items()):
        old = ring["episodes"][eid]
        assert ep["opening_frames"] == [k for k in old["opening_frames"] if (eid, k) not in flags], eid
        assert ep["markers"] == old["markers"] and ep["memory_direction_text"] == old["memory_direction_text"]
        if eid not in fm["direction_text_changes"]:
            assert ep["direction_text"] == old["direction_text"], eid
        for f, g in zip(ep["frames"], old["frames"]):
            assert (f["index"], f["path"], f["markers"], f["source_sha256"]) == \
                (g["index"], g["path"], g["markers"], g["source_sha256"])
            if (eid, f["index"]) not in flags:
                assert f == g and (out / f["path"]).read_bytes() == (F.S2_RING / g["path"]).read_bytes()
                n_same += 1
                continue
            assert not f["opening_box"] and not f["opening_callout"] and f["sha256"] != g["sha256"]
            c = next(x for x in fm["changed_frames"] if (x["episode_id"], x["frame"]) == (eid, f["index"]))
            with Image.open(F.S2_RING / g["path"]) as a, Image.open(out / f["path"]) as b:
                a, b = a.convert("RGB"), b.convert("RGB")
                diff = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 0 else 0)
                bbox = diff.getbbox()
                regions = _callout_regions(c["box"], c["anchor"], a.size)
                mask = Image.new("L", a.size, 0)
                md = ImageDraw.Draw(mask)
                for r in regions:
                    md.rectangle([r[0], r[1], r[2] - 1, r[3] - 1], fill=255)
                outside = ImageChops.subtract(diff, mask).getbbox()
                assert bbox is not None and outside is None, (eid, f["index"], bbox, regions)
                report.append({"episode_id": eid, "frame": f["index"], "changed_bbox": list(bbox),
                               "allowed_regions": [list(r) for r in regions]})
                tiles.append((eid, f["index"], a.copy(), b.copy(), bbox))
    for eid in fm["direction_text_changes"]:
        d = fm["direction_text_changes"][eid]
        for t in new["episodes"][eid]["direction_text"].values():
            for n in re.findall(r"OPENING in Image (\d+)", t):
                assert d["new_reference_frame"] is None or int(n) in new["episodes"][eid]["opening_frames"], (eid, t)
    sheet = Path(sheet or F.RESULTS / "stage2" / "stage2_frames_contact.jpg")
    sheet.parent.mkdir(parents=True, exist_ok=True)
    W = 640
    canvas = Image.new("RGB", (2 * W + 10, len(tiles) * (W * 4 // 5 + 34)), "white")
    d = ImageDraw.Draw(canvas)
    for i, (eid, k, a, b, bbox) in enumerate(tiles):
        y = i * (W * 4 // 5 + 34)
        d.text((4, y + 4), f"{eid} Image {k}: ring frame (left) / stage2_frames (right); changed pixels within {bbox}",
               fill="black")
        canvas.paste(a.resize((W, W * 4 // 5)), (0, y + 28))
        canvas.paste(b.resize((W, W * 4 // 5)), (W + 10, y + 28))
    canvas.save(sheet, quality=90)
    print(f"stage2_frames ok: {n_same} frames byte-identical, {len(report)} changed only inside their callout regions; "
          f"opening frames removed {sorted((c['episode_id'], c['frame']) for c in fm['changed_frames'])}; walks with no "
          f"opening frame left {fm['episodes_without_opening_frames']}; contact sheet {sheet}")
    return report


# ── run ───────────────────────────────────────────────────────────────────────
def _now():
    return datetime.now(timezone.utc).isoformat()


def code_hashes():
    files = [REPO / "scripts" / n for n in ("final_s2.py", "final_common.py", "final_s2_prompts.py", "final_s2_variants.py",
                                            "open_models_stage2.py")]
    files += [REPO / "blockmind/level2" / n for n in ("spec.py", "prompts.py", "runner.py", "dataset.py")]
    files += [REPO / "blockmind/openai_compat_client.py"]
    return {str(p.relative_to(REPO)): F.sha256_file(p) for p in files}


def experiments_of(v, phases):
    """The experiment ids a variant's phases answer."""
    if v["base"] == "final_blind":
        return ["S2-X"]
    if v["base"] == "final_free":
        return ["S2-F"]
    fams = set(spec.L2_FAMILIES if "vision" in phases else spec.THINKING_FAMILIES if "thinking" in phases else ())
    if "memory" in phases:
        fams |= set(spec.MEMORY_FAMILIES) | ({"note"} if v["kind"] != "memory_control" else set())
    if v["families"]:
        fams &= set(v["families"])
    return sorted({EXPERIMENT_OF[f] for f in fams})


def write_run_record(vdir, vid, settings, cfg, rec, eids, phases, ctx):
    """run.json: final_common.RUN_RECORD_FIELDS + the runner settings export needs; episodes / phases are unions."""
    path = vdir / "run.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if old and old.get("prompt_sha256") != rec["sha256"]:
        raise SystemExit(f"{vdir}: variant texts changed since this directory was started; use a new --out-root")
    if old and {k: old["runner"].get(k) for k in settings} != settings:
        raise SystemExit(f"{vdir}: started with other runner settings {old['runner']}; use a new --out-root")
    v = parse_variant(vid)
    if settings["closed"]:
        caps = runner.MODELS[settings["model"]]
        sampling = "provider fixed (no temperature sent)"
        temperature = F.TEMPERATURE_POLICY["closed_reasoning"]
        thinking = (f"adaptive at effort {settings['effort']} in every request" if caps["thinking"] == "adaptive"
                    else f"budget {CAP} tokens in every request")
        image = "1280x1024 JPEG frames sent; provider-side resizing is not reported"
    else:
        sampling = cfg["thinking"].get("sampling")
        temperature = f"{F.TEMPERATURE_POLICY['thinking_open']}: {sampling}"
        thinking = f"on in every request ({cfg['thinking']['parser']} reasoning split)"
        image = f"1280x1024 JPEG frames; {cfg['image']}"
    all_phases = sorted(set(old.get("experiment_set", {}).get("phases", [])) | set(phases))
    experiments = experiments_of(v, all_phases)
    dataset = {"stage2_ring_manifest": F.sha256_file(DATASET / "manifest.json"), "facts": rec["facts_sha256"]}
    for p in (ANSWERS, FACTS, ORACLE_NOTES, F.SPLITS):
        if p.exists():
            dataset[str(p.relative_to(REPO))] = F.sha256_file(p)
    body = {"protocol": TAG,
            "experiment_set": {"variant": vid, "variant_label": variant_label(v), "experiments": experiments,
                               "phases": all_phases,
                               "families": list(v["families"]) if v["families"] else None,
                               "episodes": sorted(set(old.get("experiment_set", {}).get("episodes", [])) | set(eids))},
            "model": settings["tag"], "model_version": old.get("model_version"), "provider": settings["provider"],
            "date_started": old.get("date_started", _now()), "temperature": temperature, "sampling": sampling,
            "thinking": thinking, "reasoning_cap": CAP, "effort": settings["effort"],
            "answer_budgets": {**spec.MAX_TOKENS, "note": NOTE_BUDGET}, "image_resolution": image,
            "dataset_sha256": dataset, "prompt_sha256": rec["sha256"], "code_sha256": code_hashes(),
            "runner": {**settings, "runner_version": runner.RUNNER_VERSION, "prompt_version": spec.PROMPT_VERSION},
            "three_samples": {"families": list(spec.THINKING_FAMILIES), "samples": F.SAMPLES_3}}
    if ctx and ctx.get("notes_stopped"):
        body["notes_only_stopped_chains"] = {
            "rule": "the final run's note after Image empty_note came back empty, so its M_note asked no later round; "
                    "memory:notes_only asks the same rounds",
            "chains": ctx["notes_stopped"]}
    assert set(F.RUN_RECORD_FIELDS) <= set(body)
    path.write_text(json.dumps(body, indent=2) + "\n")
    return body


class FinalLocalClient(LocalVLMClient):
    """LocalVLMClient that also logs, per request, the server's cached prompt tokens (vLLM
    --enable-prompt-tokens-details), the reasoning token count and the number of server calls."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._tl = threading.local()

    def _call(self, method, path, body=None):
        raw = super()._call(method, path, body)
        calls = getattr(self._tl, "calls", None)
        if path == "/v1/chat/completions" and calls is not None:
            calls.append(raw.get("usage") or {})
        return raw

    def _count_tokens(self, text):
        try:
            return self._call("POST", "/tokenize", {"model": self.model, "prompt": text,
                                                    "add_special_tokens": False}).get("count")
        except (ProviderError, ValueError, KeyError):
            return None

    def create(self, **kw):
        self._tl.calls = []
        try:
            raw = super().create(**kw).model_dump(mode="json")
            calls = self._tl.calls
        finally:
            self._tl.calls = None
        usage = raw.setdefault("usage", {})
        usage["cached_input_tokens"] = (calls[0].get("prompt_tokens_details") or {}).get("cached_tokens") if calls else None
        usage["server_calls"] = len(calls)
        reasoning = "".join(b.get("thinking", "") for b in raw.get("content", []) if b.get("type") == "thinking")
        if raw.get("thinking_mode") == "client-two-step" or usage.get("answer_after_unclosed_reasoning"):
            usage["reasoning_tokens"] = calls[0].get("completion_tokens") if calls else None
            usage["reasoning_tokens_method"] = "first server call's completion tokens"
        elif reasoning:
            usage["reasoning_tokens"] = self._count_tokens(reasoning)
            usage["reasoning_tokens_method"] = "server /tokenize of the reasoning text"
        else:
            usage["reasoning_tokens"] = 0 if kw.get("thinking", {}).get("type") == "enabled" else None
        return V5._Dumped(raw)


def wait_for_gpus(gpus, max_used_mib=1500, poll=60):
    from final_backends import gpu2_held      # GPU 2 only while the final pool holds the shared lock (as final_s1)
    for g in gpus:
        if g in F.FORBIDDEN_GPUS or (g == "2" and not gpu2_held()) or (g != "2" and g not in F.ALLOWED_GPUS):
            raise SystemExit(f"GPU {g} is not allowed for final runs (allowed: {F.ALLOWED_GPUS}, GPU 2 needs its lock)")
    while True:
        out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
        used = {line.split(",")[0].strip(): int(line.split(",")[1]) for line in out.strip().splitlines()}
        busy = {g: used[g] for g in gpus if used[g] > max_used_mib}
        if not busy:
            return
        print(f"{time.strftime('%F %T')} waiting for GPUs {busy} (MiB used)", flush=True)
        time.sleep(poll)


def final_notes_for(model_dir, settings, eids, free=False):
    """The final variant's own notes ({eid: {k: text}}) rebuilt from its ledger, for memory:notes_only, and the chains
    that stop early ({eid: {"notes", "needed", "empty_note"}}). A chain may stop only where the final run's note came
    back completed but empty (the reasoning used the whole budget): the final run then asked M_note only up to that
    round, and memory:notes_only asks the same rounds. An unfinished final run still refuses."""
    fdir = model_dir / "final" / "runner"
    if not (fdir / "requests.jsonl").exists():
        raise SystemExit(f"memory:notes_only needs the final variant's notes: {fdir} has no ledger")
    done = _completed_index(fdir)
    apply_settings(settings)
    with applied("final", make_context("final"), free=free):
        ds = dataset_mod.load(DATASET)
        _, notes = note_chains(ds, eids, completed=done.get)
        need = runner.note_rounds_needed(ds, set(eids))
        stopped, unfinished = {}, {}
        for e, r in need.items():
            have = len(notes.get(e, {}))
            if have >= r:
                continue
            nxt = done.get(runner.note_request(ds, ds["episodes"][e], have + 1, notes[e].get(have))["request_id"])
            if nxt is not None and not nxt.get("response_text", "").strip():
                stopped[e] = {"notes": have, "needed": r, "empty_note": have + 1, "stop_reason": nxt.get("stop_reason")}
            else:
                unfinished[e] = (have, r)
    if unfinished:
        raise SystemExit(f"memory:notes_only: the final run's note chains are unfinished {unfinished}")
    if stopped:
        print(f"memory:notes_only: note chains that stop at an empty note (later rounds not asked, as in the final "
              f"run's M_note): {stopped}", flush=True)
    return notes, stopped


def prepare_variant(model_dir, vid, settings, cfg, eids, phases, free, notes_dir=None):
    vdir = model_dir / variant_dir_name(vid)
    (vdir / "runner").mkdir(parents=True, exist_ok=True)
    notes, stopped = (final_notes_for(notes_dir or model_dir, settings, eids, free)
                      if parse_variant(vid)["control"] == "notes_only" else (None, None))
    ctx = make_context(vid, notes=notes, notes_stopped=stopped)
    apply_settings(settings)
    with applied(vid, ctx, free=free) as rec:
        # preflight: every request of this invocation passes the protocol assertions before anything is sent
        ds, reqs = variant_requests(vid, eids, phases, placeholder="(preflight note)")
        items = {r["item_id"]: r for r in ds["items"]}
        v = parse_variant(vid)
        for r in reqs:
            assert_request(r, v, settings, items.get(r["item_id"]), ctx)
        vr = vdir / "variant.json"
        if vr.exists() and json.loads(vr.read_text())["sha256"] != rec["sha256"]:
            raise SystemExit(f"{vdir}: variant texts changed; use a new --out-root")
        vr.write_text(json.dumps(rec, indent=2) + "\n")
        write_run_record(vdir, vid, settings, cfg, rec, eids, phases, ctx)
    if free:
        (vdir / "answer_format.json").write_text(json.dumps({
            "answer_format": "free_text", "parser": "extract_json_object, then the frozen prompts.parse",
            "raw_answers": "free_text_raw.jsonl (by provider_id)", "reason": "final_s2_prompts.FREE_TEXT",
            "format_line": V5.FORMAT_LINE}, indent=2) + "\n")
    return vdir, ctx, len({r["request_id"] for r in reqs})


def run(model, variants, eids_for, *, gpus=None, port=None, phases_only=None, out_root=OUT_ROOT, workers=None,
        effort=None, max_cost=None, batch=False, dry_run=False, client=None, shared_schema=False):
    """Run variants for one model. client: injected (tests); else a local vLLM server (open) or the provider's."""
    settings, cfg = model_settings(model, effort, shared_schema)
    free = settings["free_text"]
    # a dry run plans in its own tree: the runner binds a directory to its settings at the first call (batch, effort)
    name = f"{model}_freetext" if free else model
    model_dir = Path(out_root) / ("_dry_run" if dry_run else "") / name
    if dry_run and model_dir.exists() and model_dir.parent.name == "_dry_run":
        shutil.rmtree(model_dir)            # a plan is throw-away: never let an old plan bind or block anything
    model_dir.mkdir(parents=True, exist_ok=True)
    if settings["closed"] and max_cost is None and not dry_run and client is None:
        raise SystemExit("closed models need --max-cost (USD per variant directory)")
    if not settings["closed"] and client is None and not dry_run:
        engine = engine_record(model, cfg)
        for vid in variants:
            vdir = model_dir / variant_dir_name(vid)
            vdir.mkdir(parents=True, exist_ok=True)
            rec = vdir / "open_model_engine.json"
            if rec.exists():
                changed = [k for k in O.ENGINE_KEYS if json.loads(rec.read_text()).get(k) != engine.get(k)]
                if changed:
                    raise SystemExit(f"{vdir}: resume refused, serving configuration changed ({changed})")
            else:
                rec.write_text(json.dumps(engine, indent=2) + "\n")
    plans = []
    for vid in variants:
        v = parse_variant(vid)
        phases = tuple(p for p in v["phases"] if not phases_only or p in phases_only)
        if not phases:
            raise SystemExit(f"{vid}: none of its phases {v['phases']} selected")
        plans.append((vid, phases, eids_for(v)))
    problems = []
    server = None
    try:
        if client is None and not settings["closed"] and not dry_run:
            # preflight everything that does not need earlier variants' results before taking the GPU
            for vid, phases, eids in plans:
                if parse_variant(vid)["control"] != "notes_only":
                    prepare_variant(model_dir, vid, settings, cfg, eids, phases, free)
            wait_for_gpus(gpus)
            print(f"{time.strftime('%F %T')} {model}{' (free-text answers)' if free else ''}: GPUs {','.join(gpus)} "
                  f"port {port} variants {variants}", flush=True)
            server = O.start_server(model, gpus, port, model_dir / f"server_{time.strftime('%Y%m%d_%H%M%S')}.log", cfg)
            client = FinalLocalClient(f"http://127.0.0.1:{port}", cfg["model"], timeout=3600,
                                      request_extra=cfg["nothink"], thinking=cfg["thinking"])
            if client.server_version() != O.engine_config(model, cfg)["server_version"]:
                raise SystemExit("server version differs from the engine config")
        for vid, phases, eids in plans:
            vdir, ctx, n = prepare_variant(model_dir, vid, settings, cfg, eids, phases, free,
                                           notes_dir=Path(out_root) / name)     # a dry run reads the real notes
            apply_settings(settings)
            with applied(vid, ctx, free=free):
                print(f"{time.strftime('%F %T')} {model} {vid}: {n} requests planned (notes and M_note included) on "
                      f"{len(eids)} walks, phases {phases}", flush=True)
                use = client
                if free and client is not None:
                    use = V5.FreeTextAnswers(client, vdir / "free_text_raw.jsonl")
                kw = dict(episodes=eids, phases=phases, max_attempts=3, client=use, model=settings["model"],
                          think_all=True, dry_run=dry_run)
                if settings["closed"]:
                    kw.update(workers=workers or 6, max_cost=max_cost if max_cost is not None else 0.0,
                              effort=settings["effort"], shared_schema=settings["shared_schema"], cache_ttl="1h",
                              batch=batch)
                else:
                    kw.update(workers=workers or (cfg or {}).get("workers", 8), max_cost=1.0)
                result = runner.run(DATASET, vdir / "runner", **kw)
            if dry_run:
                print(json.dumps({"variant": vid, "plan": {k: result[k] for k in ("requests_now", "note_chain_requests",
                                  "m_note_requests_after_chains", "expected_cost_usd", "reserved_upper_bound_usd")}}))
                continue
            lines, p = O.check_run(vdir / "runner", cfg)
            print("\n".join(lines))
            print(f"PROBLEMS {vid}: " + ("; ".join(p) if p else "none"), flush=True)
            problems += [f"{vid}: {x}" for x in p]
            _update_model_version(vdir)
    finally:
        if server is not None:
            O.stop_server(server)
    return problems


def _completed_index(runner_dir):
    done = {}
    for r in runner._read_ledger(Path(runner_dir) / "requests.jsonl"):
        if r["status"] == "completed":
            done[r["request_id"]] = r
    return done


def _update_model_version(vdir):
    path = vdir / "run.json"
    body = json.loads(path.read_text())
    versions = Counter(r.get("response_model") for r in _completed_index(vdir / "runner").values())
    body["model_version"] = dict(versions)
    if body["provider"] == "local-vllm" and (vdir / "open_model_engine.json").exists():
        eng = json.loads((vdir / "open_model_engine.json").read_text())
        body["model_version"] = {"returned": dict(versions), "checkpoint_revision": eng["checkpoint_revision"],
                                 "server_version": eng["server_version"]}
    path.write_text(json.dumps(body, indent=2) + "\n")


# ── export ────────────────────────────────────────────────────────────────────
def norm_usage(u):
    if not u:
        return None
    if "cached_input_tokens" in u:           # local server: input_tokens = the whole prompt
        inp, cached = u.get("input_tokens"), u.get("cached_input_tokens")
    else:                                    # Anthropic-shaped: input_tokens excludes cache reads and writes
        inp = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
            (u.get("cache_creation_input_tokens") or 0)
        cached = u.get("cache_read_input_tokens")
    return {"input_tokens": inp, "cached_input_tokens": cached, "output_tokens": u.get("output_tokens"),
            "reasoning_tokens": u.get("reasoning_tokens")}


def _condition(r):
    if r["family"] == "note":
        return f"note:k={r['note_round']}"
    if r["phase"] == "memory":
        return f"{r['condition']}:k={r['round']}" if r["round"] is not None else r["condition"]
    return r["phase"]


_SHOWN_LABEL = re.compile(r"^(\S+)\s+\([^()]*\)\s*$")


def _strip_shown_labels(obj, shown):
    """'second (marker 7)' -> 'second' in every string value (nested dicts / lists) when that exact text is shown in the
    question (`shown` = the request's text), so a self-contradictory 'second (marker 1)' stays invalid; the strict
    parser then decides whether the remaining value is a listed option."""
    if isinstance(obj, dict):
        return {k: _strip_shown_labels(v, shown) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip_shown_labels(v, shown) for v in obj]
    if isinstance(obj, str):
        m = _SHOWN_LABEL.match(obj.strip())
        return m.group(1) if m and obj.strip() in shown else obj
    return obj


def export_variant(model_dir, vid, allow_incomplete=False):
    vdir = model_dir / variant_dir_name(vid)
    run_rec = json.loads((vdir / "run.json").read_text())
    settings = run_rec["runner"]
    v = parse_variant(vid)
    eids, phases = run_rec["experiment_set"]["episodes"], tuple(p for p in spec.PHASES
                                                               if p in run_rec["experiment_set"]["phases"])
    if not settings["closed"]:
        O.register(settings["tag"], final_config(settings["tag"]))
    apply_settings(settings)
    done = _completed_index(vdir / "runner")
    notes, stopped = (final_notes_for(model_dir, settings, eids, settings["free_text"]) if v["control"] == "notes_only"
                      else (None, None))
    ctx = make_context(vid, notes=notes, notes_stopped=stopped)
    apply_settings(settings)
    with applied(vid, ctx, free=settings["free_text"]) as rec:
        if rec["sha256"] != run_rec["prompt_sha256"]:
            raise SystemExit(f"{vdir}: variant texts differ from the run's; cannot rebuild its requests")
        ds, reqs = variant_requests(vid, eids, phases, completed=done.get)
        schemas = {r["request_id"]: family_schema(r) for r in reqs}
        # free text (Kimi-VL): the frozen extract_json_object keeps a trailing code fence when the answer starts with
        # "{", so a valid object was recorded invalid_json; re-parse those with final_common.json_from_text and the
        # same frozen strict parser (nothing else is relaxed; 2026-12-10, analysis plan deviations log)
        repaired = {}
        if settings["free_text"]:
            cat_ids = sorted(spec.material_type_of())
            for r in reqs:
                rec_ = done.get(r["request_id"]) or {}
                p0 = rec_.get("parsed") or {}
                if r["family"] == "note" or not p0 or p0.get("valid"):
                    continue
                raw = (rec_.get("response_text") or "").strip()
                text = F.json_from_text(raw)
                cand = prompts.parse(r["family"], text, cat_ids) if text != raw else p0
                if not cand.get("valid"):
                    # a value written with its shown label ("second (marker 7)", "none (open sky)") counts as the option
                    # it starts with when that is listed (analysis plan deviations log, 2026-12-10; format only)
                    try:
                        obj = json.loads(text)
                    except ValueError:
                        obj = None
                    stripped = _strip_shown_labels(obj, request_text(r))
                    if obj is not None and stripped != obj:
                        alt = prompts.parse(r["family"], json.dumps(stripped), cat_ids)
                        cand = alt if alt.get("valid") or len(alt.get("errors", [])) < len(cand.get("errors", [])) else cand
                if cand is not p0:
                    repaired[r["request_id"]] = cand
    uniq = list({r["key"]: r for r in reqs}.values())
    thinking_ids = {r["request_id"] for r in uniq if r["phase"] == "thinking"}
    rows, missing = [], []
    experiment = "S2-X" if v["base"] == "final_blind" else "S2-F" if v["base"] == "final_free" else None
    for r in uniq:
        if r["phase"] == "vision" and r["family"] in spec.THINKING_FAMILIES and r["request_id"] in thinking_ids:
            continue                         # the vision A/B/C request is thinking sample 1 (same request): one row
        rec_ = done.get(r["request_id"])
        if rec_ is None:
            missing.append(r["key"])
            continue
        if r["family"] == "note":
            text = rec_.get("response_text", "").strip()
            answer, valid = {"note": V5.limit_note(text)}, bool(text)
        else:
            parsed = repaired.get(r["request_id"]) or rec_.get("parsed") or {}
            fields = list(schemas[r["request_id"]]["properties"])
            answer = parsed.get("answer") if isinstance(parsed.get("answer"), dict) else {f: None for f in fields}
            valid = bool(parsed.get("valid"))
        rows.append(F.prediction_row(
            stage="s2", experiment=experiment or EXPERIMENT_OF[r["family"]], family=r["family"],
            item_id=r["item_id"] or r["episode_id"], condition=_condition(r), variant=variant_label(v),
            sample=(r["sample"] - 1) if r["sample"] else 0, answer=answer, valid=valid,
            stop_reason=rec_.get("stop_reason"), model=run_rec["model"], model_version=rec_.get("response_model"),
            request_id=r["request_id"], usage=norm_usage(rec_.get("usage"))))
    if missing and not allow_incomplete:
        raise SystemExit(f"{vdir}: {len(missing)} planned requests have no completed answer (e.g. {missing[:3]}); "
                         "resume the run or pass --allow-incomplete")
    with (vdir / "predictions.jsonl").open("w") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = {"exported_at": _now(), "rows": len(rows), "missing": len(missing), "missing_keys": missing[:50],
               "by_experiment_condition": dict(Counter(f"{x['experiment']} {x['condition'].split(':')[0]}" for x in rows)),
               "invalid": sum(not x["valid"] for x in rows),
               "repaired_json": {"rows": len(repaired), "now_valid": sum(bool(p.get("valid")) for p in repaired.values())},
               "stop_reasons": dict(Counter(x["stop_reason"] for x in rows)),
               "model_versions": dict(Counter(x["model_version"] for x in rows))}
    (vdir / "export_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    _update_model_version(vdir)
    print(f"{vdir}: {len(rows)} rows, {len(missing)} missing, invalid {summary['invalid']}, "
          f"stop reasons {summary['stop_reasons']}")
    return summary


# ── status ────────────────────────────────────────────────────────────────────
def status(out_root=OUT_ROOT):
    for run_json in sorted(Path(out_root).glob("*/*/run.json")):
        vdir = run_json.parent
        body = json.loads(run_json.read_text())
        ledger = runner._read_ledger(vdir / "runner" / "requests.jsonl")
        done = {r["request_id"]: r for r in ledger if r["status"] == "completed"}
        failed = sum(r["status"] == "failed" for r in ledger)
        plan = json.loads((vdir / "runner" / "plan.json").read_text()) if (vdir / "runner" / "plan.json").exists() else {}
        invalid = sum(1 for r in done.values() if r.get("parsed") and not r["parsed"]["valid"])
        capped = sum(r.get("stop_reason") == "max_tokens" for r in done.values())
        spent = sum(r.get("cost_usd", 0.0) for r in ledger)
        exported = (vdir / "predictions.jsonl").exists()
        print(f"{vdir.parent.name:32s} {body['experiment_set']['variant']:26s} walks "
              f"{len(body['experiment_set']['episodes']):2d} completed {len(done):5d} "
              f"(planned now {plan.get('requests_now', '?')} + notes {plan.get('note_chain_requests', '?')} + "
              f"M_note {plan.get('m_note_requests_after_chains', '?')}) failed attempts {failed} invalid {invalid} "
              f"at cap {capped} spent ${spent:.2f}{' exported' if exported else ''}")


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--model", default="minicpmv47_35b_a3b_fp8", help="open tag")
    c.add_argument("--closed", default="claude-sonnet-5-5")
    c.add_argument("--effort", default="high", help="closed model's effort (adaptive models)")
    c.add_argument("--quiet", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, help="open tag (open_models_stage2.THINK_ALL_CONTEXT) or closed model id")
    r.add_argument("--variants", required=True)
    g = r.add_mutually_exclusive_group()
    g.add_argument("--split", choices=["all", "dev", "test", "robustness"])
    g.add_argument("--episodes", default="")
    r.add_argument("--phases", default="", help="subset of each variant's phases (e.g. vision)")
    r.add_argument("--gpus", default="", help="open models: allowed GPUs (final_common.ALLOWED_GPUS)")
    r.add_argument("--port", type=int)
    r.add_argument("--workers", type=int)
    r.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    r.add_argument("--max-cost", type=float, help="closed models: USD cap per variant directory")
    r.add_argument("--batch", action="store_true", help="closed models: provider batch API (half price)")
    r.add_argument("--shared-schema", action="store_true",
                   help="closed models: one answer schema for all families (Anthropic rejects it: grammar too large)")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--out-root", default=str(OUT_ROOT))
    e = sub.add_parser("export")
    e.add_argument("--model", required=True)
    e.add_argument("--variants", default="")
    e.add_argument("--allow-incomplete", action="store_true")
    e.add_argument("--out-root", default=str(OUT_ROOT))
    s = sub.add_parser("status")
    s.add_argument("--out-root", default=str(OUT_ROOT))
    fr = sub.add_parser("frames", help="check data/benchmark/stage2_frames against data/stage2_walks")
    fr.add_argument("action", choices=["check"])
    a = ap.parse_args()
    if a.cmd == "check":
        check(a.model, a.closed, a.effort, verbose=not a.quiet)
    elif a.cmd == "status":
        status(a.out_root)
    elif a.cmd == "frames":
        check_frames()
    elif a.cmd == "export":
        model_dir = Path(a.out_root) / (f"{a.model}_freetext" if a.model in V5.FREE_TEXT else a.model)
        variants = [x for x in a.variants.split(",") if x] or \
            [json.loads(p.read_text())["experiment_set"]["variant"] for p in sorted(model_dir.glob("*/run.json"))]
        for vid in variants:
            export_variant(model_dir, vid, a.allow_incomplete)
    else:
        variants = [x for x in a.variants.split(",") if x]
        for vid in variants:
            parse_variant(vid)
        explicit = [x for x in a.episodes.split(",") if x]

        def eids_for(v):
            if explicit:
                return explicit
            if a.split:
                return split_episodes(a.split)
            if v["robust"]:
                eps, src = robustness_episodes()
                print(f"{v['id']}: robustness walks from {src}: {eps}")
                return eps
            raise SystemExit(f"{v['id']}: pass --split or --episodes")
        open_model = a.model in O.REGISTRY
        if open_model and not a.dry_run and (not a.gpus or a.port is None):
            raise SystemExit("open models need --gpus and --port")
        problems = run(a.model, variants, eids_for, gpus=[x for x in a.gpus.split(",") if x], port=a.port,
                       phases_only=set(x for x in a.phases.split(",") if x), out_root=a.out_root, workers=a.workers,
                       effort=a.effort, max_cost=a.max_cost, batch=a.batch, dry_run=a.dry_run,
                       shared_schema=a.shared_schema)
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
