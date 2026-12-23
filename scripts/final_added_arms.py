#!/usr/bin/env python3
"""The four arms added after the analysis plan was frozen (exploratory). Each changes one sentence of the main run's
request and nothing else; this wrapper registers them and then runs final_s1's / final_questions' own command line, so
ledgers, resume and export work as in the main run.

  Stage 1 physics (S1-P)
    wording:plain     the sentence "Imagine a thick, solid block of this material." deleted
    wording:as_laid   that sentence replaced by AS_LAID, the convention of the published values
    named:photo       photograph and ring as in the main run, plus the annotator's material name
  Question sets (same-side heating, warm after dark)
    rule:stated       the rule for "about the same" stated: the published ranges of the two materials overlap

  python scripts/final_added_arms.py check                       # offline: every request differs in that sentence only
  python scripts/final_added_arms.py stage1 run --model TAG --split test --gpus 0 --port 8000 \\
      --variants wording:plain,wording:as_laid \\
      --ids-file data/benchmark/robustness/added_arms/thermal_clear_cut_test.json --out-root results/mine/stage1
  python scripts/final_added_arms.py stage1 run --model TAG --split test --gpus 0 --port 8000 --variants named:photo \\
      --ids-file data/benchmark/robustness/added_arms/physics_clear_cut_test.json --out-root results/mine/stage1
  python scripts/final_added_arms.py questions run --model TAG --scope test --gpus 0 --port 8000 \\
      --families heating_sameside,warm_after_dark --variants rule:stated --res results/mine/questions

Closed models take the settings of final_closed_launch.py (docs/RUNNING_MODELS.md). Published answers:
results/stage1/<configuration>/{wording_plain,wording_as_laid,named_photo} and results/questions/<model>/rule_stated.
Scores: scripts/final_added_arms_scores.py.
"""
import copy
import json
from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "scripts")]

IDS_DIR = REPO / "data/benchmark/robustness/added_arms"
BLOCK = "Imagine a thick, solid block of this material. "
AS_LAID = ("Take the material as it is found in the building, with the air it normally holds (the pile of a carpet, the "
           "pores of a brick, the cells of a foam). ")
WORDING = {"plain": "", "as_laid": AS_LAID}
UNNAMED = ("The object is not named; judge everything from the photograph. The material name is not supplied; infer the "
           "bulk substrate and predict its properties.")
NAMED = ('The object is not named. The surface\'s material is named "{label}"; infer the bulk substrate and predict its '
         "properties.")
HEAT_OLD = "Choose about_the_same only if the two materials store about the same amount of heat per unit volume."
RULE = ("Published heat capacities of a building material vary from product to product. Choose about_the_same when the "
        "published ranges of the two materials overlap, that is, when you could not say which of the two stores more "
        "heat per unit volume without knowing the exact products.")
DARK_ANCHOR = "Assume each marked surface is a thick, solid layer of its material."
RULE_SWAP = {"heating_sameside": (HEAT_OLD, RULE), "warm_after_dark": (DARK_ANCHOR, DARK_ANCHOR + " " + RULE)}


def patch_stage1():
    import final_s1 as F
    parse0, init0, record0, request0 = F.parse_variant, F.Variant.__init__, F.Variant.record, F.build_request
    labels = {}

    def label_of(sample_id):
        if not labels:
            for line in F.FINAL_ANSWERS.open():
                a = json.loads(line)
                labels[a["sample_id"]] = " ".join(str(a.get("human_material") or "").lower().split())
        return labels.get(sample_id)

    def parse_variant(v):
        kind, _, arg = v.partition(":")
        return (kind, arg) if (kind == "wording" and arg in WORDING) or v == "named:photo" else parse0(v)

    def init(self, name, thinking):
        init0(self, name, thinking)
        if self.kind == "wording":
            self.regex = [(re.escape(BLOCK), WORDING[self.arg])]

    def record(self):
        rec = record0(self)
        if self.kind == "wording":
            rec["wording_arm"] = {"sentence": BLOCK, "replacement": WORDING[self.arg]}
        elif self.kind == "named":
            rec["named_arm"] = {"sentence": UNNAMED, "replacement": NAMED,
                                "label_rule": "answers.jsonl human_material, lower case, whitespace collapsed"}
        return rec

    def build_request(data, item, cond, variant, backend_id, model):
        # the sentences are in the S1-P prompt only; the export plans the other conditions too (never sent), unchanged
        kind = getattr(variant, "kind", None)
        if kind not in ("wording", "named"):
            return request0(data, item, cond, variant, backend_id, model)
        v = copy.copy(variant)
        if cond != "P":
            v.regex = []
        elif kind == "named":
            label = label_of(item["sample_id"])
            if not label:
                return None
            v.regex = [(re.escape(UNNAMED), NAMED.format(label=label).replace("\\", "\\\\"))]
        return request0(data, item, cond, v, backend_id, model)

    F.parse_variant, F.Variant.__init__, F.Variant.record, F.build_request = parse_variant, init, record, build_request
    F.DEFAULTS["wording"] = F.DEFAULTS["named"] = (("P",), None)
    F.added_arm_label = label_of
    return F


def patch_questions():
    import final_questions as Q
    parse0, request0 = Q.parse_variant, Q.Context.request

    def parse_variant(variant):
        return ("rule", "stated") if variant == "rule:stated" else parse0(variant)

    def request(self, it):
        r = request0(self, it)
        if self.kind != "rule" or r is None:
            return r
        if it["family"] not in RULE_SWAP:
            return None
        old, new = RULE_SWAP[it["family"]]
        if sum(b["text"].count(old) for b in r["blocks"] if b["type"] == "text") != 1:
            raise SystemExit(f"rule:stated: {it['item_id']}: the sentence to change is not there exactly once")
        r["blocks"] = [{**b, "text": b["text"].replace(old, new)} if b["type"] == "text" else b for b in r["blocks"]]
        return r

    Q.parse_variant, Q.Context.request = parse_variant, request
    return Q


def text_of(req):
    return "\n".join(b["text"] for b in req["blocks"] if b["type"] == "text")


def check():
    F = patch_stage1()
    data = F.Data()
    items = {it["sample_id"]: it for it in data.items}
    for name, variants in (("thermal_clear_cut_test", ("wording:plain", "wording:as_laid")),
                           ("physics_clear_cut_test", ("named:photo",))):
        ids = json.loads((IDS_DIR / f"{name}.json").read_text())
        for v in variants:
            for i in ids:
                a = F.build_request(data, items[i], "P", F.Variant("main", False), "check", "check")
                b = F.build_request(data, items[i], "P", F.Variant(v, False), "check", "check")
                old, new = (BLOCK, WORDING[v.split(":")[1]]) if v.startswith("wording") else \
                    (UNNAMED, NAMED.format(label=F.added_arm_label(i)))
                assert text_of(a).count(old) == 1 and text_of(b) == text_of(a).replace(old, new), (v, i)
                assert [x for x in a["blocks"] if x["type"] == "image"] == [x for x in b["blocks"] if x["type"] == "image"], (v, i)
                assert a["system"] == b["system"] and a["request_id"] != b["request_id"], (v, i)
            print(f"{v}: {len(ids)} points, each request differs from the main run's in the one sentence")
    Q = patch_questions()
    D = Q.load_set(Q.OUT)
    main, rule = Q.Context(D, "main", False, True), Q.Context(D, "rule:stated", False, True)
    n = dict.fromkeys(RULE_SWAP, 0)
    for it in D["items"]:
        a, b = main.request(it), rule.request(it)
        if it["family"] not in RULE_SWAP:
            assert b is None
            continue
        assert text_of(b) == text_of(a).replace(*RULE_SWAP[it["family"]]) and text_of(a) != text_of(b), it["item_id"]
        assert {k: v for k, v in a.items() if k != "blocks"} == {k: v for k, v in b.items() if k != "blocks"}
        n[it["family"]] += 1
    print(f"rule:stated: {n} items, each request differs from the main run's in the one sentence")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "check":
        check()
    elif mode in ("stage1", "questions"):
        if any(a.startswith(("gpt-", "claude-", "gemini-")) for a in sys.argv):
            import final_closed_launch  # noqa: F401  (registers the closed models and applies their settings)
        mod = patch_stage1() if mode == "stage1" else patch_questions()
        sys.argv = [sys.argv[0], *sys.argv[2:]]
        mod.main()
    else:
        raise SystemExit(__doc__)
