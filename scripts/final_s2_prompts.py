"""The final Stage 2 prompt layer on top of blockmind.level2: definitions with the annotation form's glass line, the sideways-weather rule, option shuffling, the note length limit, free-text answers (Kimi-VL) and the format line."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import threading
REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
import final_s2_variants as V1  # noqa: E402
from blockmind.level2 import dataset as dataset_mod, prompts, runner, spec  # noqa: E402
from blockmind.openai_compat_client import LocalVLMClient, extract_json_object  # noqa: E402
NS = spec.NOT_SURE
NOTE_WORDS = 150
SHUFFLE = True            # check() turns this off to build the unshuffled reference wording
FREE_NOTE_REQUEST = ("Rewrite your notes so they keep what you think you will need from the walk so far. Keep the notes "
                     "under 150 words. Reply with the updated notes only.")
GLASS_LINE = next(line for line in spec.SCENARIO_DEFINITIONS.split("\n") if line.startswith("- Clear glass")) + "\n"
V5_DEFINITIONS = V1.NOHINTS_DEFINITIONS.replace("- From above means", GLASS_LINE + "- From above means", 1)
V5_SPEC = {**V1.VARIANTS["nohints"]["spec"], "SCENARIO_DEFINITIONS": V5_DEFINITIONS, "D_EXCLUDED_TYPES": set()}
SYSTEM_JSON_SENTENCE = ('Answer with the requested JSON only, using exactly the listed option values. Choose '
                        '"not_sure" only when you cannot decide.')
NOTE_SYSTEM_SENTENCE = "For this request, write your notes as plain text, not JSON."
_NOTE_CALL = threading.local()
SIDEWAYS_TEXT = ("Sideways weather: low-angle sunlight or wind-driven rain coming in from the open air outside, from whichever "
                 "outdoor direction can reach a point; it is not one parallel ray. An outdoor point is hit if some low-angle "
                 "path from the open air reaches it. An indoor point is hit only if such a path reaches it through the "
                 "OPENING{where}. Keep all other walls and covers in place. This is a hypothetical scenario, not observed weather.")
SIDEWAYS_FROZEN = re.compile(
    r"From the exterior side horizontally toward the opening (?:marked OPENING in Image (\d+)|you walked through) and into the "
    r"indoor room \(opposite to the walk across the threshold\)\. Imagine sunlight or wind-driven rain arriving sideways along "
    r"that exterior-to-interior direction\. Keep all other walls and covers in place\.(?: The arrow marks the opening reference, "
    r"not a ray\.)? This is a hypothetical scenario, not observed weather\.(?: " + re.escape(spec.PARALLEL_RAYS) + ")?")
FREE_TEXT = {"kimivl_a3b_thinking2506", "kimivl_a3b_instruct"}
FORMAT_LINE = ("Answer format: reply with one JSON object and nothing else, in exactly this form, replacing each <option> "
               "with one of the options listed for that question, written exactly as listed and without the description "
               "in parentheses: {template}")


def answer_template(schema):
    """The answer schema as a JSON shape: exact keys, '"<option>"' for each value, '["<option>", ...]' for a list."""
    t = schema.get("type")
    if t == "object":
        return "{" + ", ".join(f'"{k}": {answer_template(v)}' for k, v in schema["properties"].items()) + "}"
    if t == "array":
        return "[" + answer_template(schema["items"]) + ", ...]"
    if t == "string" and schema.get("enum"):
        return '"<option>"'
    raise ValueError(f"no answer template for {schema}")


def format_line(schema):
    return FORMAT_LINE.format(template=answer_template(schema))


def filled_template(line, schema):
    """check(): the line's JSON shape with each "<option>" replaced by an allowed value, so the frozen parser can test it."""
    shape = json.loads(line.split("in parentheses: ", 1)[1].replace(", ...]", "]"))

    def fill(node, sch):
        if isinstance(node, dict):
            assert list(node) == list(sch["properties"]), (list(node), list(sch["properties"]))
            return {k: fill(node[k], sch["properties"][k]) for k in node}
        if isinstance(node, list):
            return [fill(node[0], sch["items"])]
        assert node == "<option>"
        return next(v for v in sch["enum"] if v not in (NS, "nothing", "none"))
    return json.dumps(fill(shape, schema))


class FreeTextAnswers:
    """Client wrapper for FREE_TEXT models: the request goes out without the JSON-schema format; the answer text is
    reduced to its JSON object (code fences stripped, else first '{' to last '}') for the strict parser, and every
    original answer text is appended to raw_log with the provider id the ledger records."""

    def __init__(self, client, raw_log):
        self.client, self.messages, self.raw_log, self.lock = client, self, Path(raw_log), threading.Lock()

    def create(self, **kw):
        oc = dict(kw.pop("output_config", None) or {})
        wanted_json = oc.pop("format", None) is not None
        if oc:
            kw["output_config"] = oc
        raw = self.client.create(**kw).model_dump(mode="json")
        if wanted_json:
            for b in raw.get("content", []):
                if b.get("type") == "text":
                    original, b["text"] = b["text"], extract_json_object(b["text"])
                    with self.lock, self.raw_log.open("a") as fh:
                        fh.write(json.dumps({"provider_id": raw.get("id"), "text": original}) + "\n")
        return _Dumped(raw)

    def server_version(self):
        return self.client.server_version()

    def served_models(self):
        return self.client.served_models()


class _Dumped:
    def __init__(self, raw):
        self._raw = raw

    def model_dump(self, mode="json"):
        return self._raw


def sideways_rewrite(text):
    """Replace every frozen sideways scenario sentence (A, B, M_applyA, both the Image-N and the memory wording)."""
    def sub(m):
        n = m.group(1)
        return SIDEWAYS_TEXT.format(where=f" marked in Image {n}" if n else " you walked through")
    return SIDEWAYS_FROZEN.sub(sub, text)
VARIANTS = {
    "v5": {"phases": ("vision", "thinking", "memory"), "spec": V5_SPEC, "forced": False, "shuffle": True, "notes": True},
    "v5blind": {"phases": ("blind",), "spec": {**V5_SPEC, "SCENARIO_DEFINITIONS": V5_DEFINITIONS.replace(
                    "- If the OPENING has no closure, or its material is unknown, the SEALED scenario cannot be judged: "
                    "answer not_sure for it.\n", ""), "BLIND_NOTE": V1.FORCED_BLIND_NOTE}, "forced": True,
                "shuffle": True, "notes": False},
    "v5free": {"phases": ("memory",), "spec": {**V5_SPEC, "NOTE_REQUEST": FREE_NOTE_REQUEST}, "forced": False,
               "shuffle": True, "notes": True},
}


def _rendered(values, labels=None):
    """The option items exactly as prompts._options renders them, one string per option."""
    labels = labels or {}
    return [f"{v} ({labels[v]})" if v in labels and labels[v] != v.replace("_", " ") else v for v in values]


def option_lists(item):
    """Every rendered option list that can appear in this item's question, as (items, fixed_last)."""
    fam = item["family"]
    L = []
    if fam in ("A_exposure", "M_applyA"):
        L.append(_rendered(spec.HIT))
    if fam == "B_passage":
        L.append([f"- {c}: {spec.PASSAGE_CHANNEL_LABELS[c]}" for c in spec.PASSAGE_CHANNELS])
    if fam in ("D_same_type", "M_applyD"):
        L.append(_rendered(spec.SAME_TYPE))
    if fam == "C_heating":
        a, b = item["marker_a"], item["marker_b"]
        L.append([f"first (marker {a})", f"second (marker {b})", "about_the_same", NS])
    if fam in ("P_surface", "M_recall"):
        L.append(_rendered(spec.REFLECTANCE))
    if fam == "P_surface":
        L.append(_rendered(spec.FINISH, spec.FINISH_LABELS))
        L.append(_rendered(spec.SHELTER, spec.SHELTER_LABELS))
    if fam == "P_opening":
        L.append(["door", "window", "open_passage (open gap with no door)", NS])
        L.append(_rendered(spec.WIDTH))
        L.append(_rendered(spec.SEE_THROUGH, spec.SEE_THROUGH_LABELS))
        L.append(["none", "curtains", "blinds", "screen", "furniture", "multiple (more than one blocker)", "other", NS])
        L.append(_rendered(spec.STATE, spec.STATE_LABELS))
    return L


def shuffle_options(text, item):
    """Replace each rendered option list in the question text by a seeded permutation (not_sure stays last)."""
    rng = random.Random(f"v5-options|{item['item_id']}")
    replaced = 0
    for items in option_lists(item):
        joiner = "\n" if items and items[0].startswith("- ") else ", "
        original = joiner.join(items)
        if original not in text:
            raise ValueError(f"{item['item_id']}: option list not found in the question: {original[:60]!r}")
        movable = [x for x in items if x != NS]
        rng.shuffle(movable)
        permuted = joiner.join(movable + ([NS] if NS in items else []))
        text = text.replace(original, permuted, 1)
        replaced += 1
    return text, replaced
THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def limit_note(text):
    """Strip reasoning and keep the first NOTE_WORDS words (what the model is told it may keep)."""
    if not text:
        return text
    t = THINK_BLOCK.sub("", text)
    if "</think>" in t.lower():                       # unclosed opening tag: keep what follows the last close,
        parts = re.split(r"</think>", t, flags=re.IGNORECASE)  # unless nothing does: then the close tag is a stray
        t = parts[-1] if parts[-1].strip() else "".join(parts[:-1])  # one after the note (Kimi-VL)
    t = t.replace("<think>", "").strip()
    words = t.split()
    return " ".join(words[:NOTE_WORDS]) if len(words) > NOTE_WORDS else t


def variant_record(name, free=False):
    v = VARIANTS[name]
    body = {"variant": name, "phases": list(v["phases"]), "spec": {k: sorted(x) if isinstance(x, set) else x for k, x in v["spec"].items()},
            "forced_choice": v["forced"], "forced_text": V1.FORCED_TEXT if v["forced"] else None,
            "option_shuffle": {"seed": "v5-options|<item_id>", "not_sure_last": True} if v["shuffle"] else None,
            "note_limit_words": NOTE_WORDS if v["notes"] else None,
            "note_system_sentence": NOTE_SYSTEM_SENTENCE if v["notes"] else None,
            "sideways_text": SIDEWAYS_TEXT, "sideways_frozen_pattern": SIDEWAYS_FROZEN.pattern,
            "frozen": {k: (sorted(getattr(spec, k)) if isinstance(getattr(spec, k), set) else getattr(spec, k)) for k in v["spec"]}}
    if free:   # only FREE_TEXT runs carry it, so the other models' records (and their resumes) are unchanged
        body["answer_format_line"] = FORMAT_LINE
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


@contextmanager
def applied(name, free=False):
    v, rec = VARIANTS[name], variant_record(name, free)
    saved_spec = {k: getattr(spec, k) for k in [*v["spec"], "PROMPT_VERSION"]}
    saved_prompts = {k: getattr(prompts, k) for k in ("question_text", "schema", "system_text")}
    saved_runner = {k: getattr(runner, k) for k in ("RUNNER_VERSION", "note_request", "build_requests")}
    try:
        for k, val in v["spec"].items():
            setattr(spec, k, val)
        spec.PROMPT_VERSION = f"{saved_spec['PROMPT_VERSION']}+{name}" + ("+answer_format" if free else "")
        runner.RUNNER_VERSION = f"{saved_runner['RUNNER_VERSION']}+variant:{name}:{rec['sha256'][:12]}"
        q, s, st = saved_prompts["question_text"], saved_prompts["schema"], saved_prompts["system_text"]

        def question_text(item, episode, **kw):
            text = sideways_rewrite(q(item, episode, **kw))
            if v["shuffle"] and SHUFFLE:
                text, _ = shuffle_options(text, item)
            text = V1._strip_text(text) if v["forced"] else text
            # keys only, so the frozen schema serves (v5blind's stripped schema has the same keys)
            return text + "\n" + format_line(s(item["family"], sorted(spec.material_type_of()))) if free else text
        prompts.question_text = question_text
        if v["forced"]:
            prompts.schema = lambda *a, **k: V1._strip_schema(s(*a, **k))
            prompts.system_text = lambda *a, **k: V1._strip_text(st(*a, **k))
        if v["notes"]:
            nr, br = saved_runner["note_request"], saved_runner["build_requests"]

            def system_text(*a, **k):
                text = st(*a, **k)
                return text.replace(SYSTEM_JSON_SENTENCE, NOTE_SYSTEM_SENTENCE) if getattr(_NOTE_CALL, "on", False) else text
            prompts.system_text = system_text

            def note_request(ds, episode, k, previous):
                _NOTE_CALL.on = True
                try:
                    return nr(ds, episode, k, limit_note(previous))
                finally:
                    _NOTE_CALL.on = False
            runner.note_request = note_request
            runner.build_requests = lambda ds, eids, phases, notes=None: br(
                ds, eids, phases, None if notes is None else {e: {k: limit_note(t) for k, t in ks.items()} for e, ks in notes.items()})
        yield rec
    finally:
        for k, val in saved_spec.items():
            setattr(spec, k, val)
        for k, fn in saved_prompts.items():
            setattr(prompts, k, fn)
        for k, val in saved_runner.items():
            setattr(runner, k, val)
