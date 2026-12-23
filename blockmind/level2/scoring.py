"""Score a Stage 2 run against the frozen single-rater references.

Closed-form only: every score is an exact match between an option value chosen by
the model and the reference value. Headline accuracy keeps every planned eligible
answer in the denominator: missing, failed, invalid and "not_sure" answers all
count as wrong. Coverage and not_sure rates are reported beside it. Intervals
resample whole buildings (Matterport scans), because scenes of one building are
correlated; per-episode intervals stay in metrics.json.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re

from . import dataset as dataset_mod, spec

NS = spec.NOT_SURE
BOOTSTRAP = 2000
VHC_ORDER = dataset_mod.VHC_ORDER
L2_SCORED_CONDITIONS = ("vision", "blind", "rules", "thinking", "variance")
OPEN_ORACLE_CONDITIONS = ("M_full", "M_note", "M_oracle_plain", "M_oracle")


def building_of(episode_id):
    return episode_id.split("_")[2]


def _rows(path):
    path = Path(path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def _horizon_bin(h):
    if h is None:
        return "all_frames"
    return "h0" if h == 0 else "h1-3" if h <= 3 else "h4-7" if h <= 7 else "h8+"


def mentions_marker(text, number):
    """Whether a note refers to a marker: "marker 7", "#7", "M7", or a list item "- **7:** ..."."""
    inline = rf"(?:marker|#|\bM)\s*#?\s*{number}\b"
    listed = rf"^\s*(?:[-*\u2022]\s*)?\**\s*{number}\s*\**\s*[:.)\u2013\u2014-]"
    return bool(re.search(inline, text or "", re.IGNORECASE) or re.search(listed, text or "", re.MULTILINE))


def thermal_classes(hierarchy):
    """Entry -> volumetric heat capacity class, for entries with an uncontested class."""
    return {key: m["vhc_class"] for key, m in hierarchy.items()
            if m.get("vhc_class") in VHC_ORDER and not m.get("vhc_class_contested")}


# ── per-answer field outcomes ─────────────────────────────────────────────────
def field_outcomes(item, gold_row, pred, type_of, thermal_of=None):
    """One row per eligible reference field: correct, not_sure, missing, reference and choice."""
    family = item["family"]
    gold, eligible = gold_row["gold"], gold_row["eligible"]
    answer = pred["answer"] if pred and pred["status"] == "completed" else None
    missing = answer is None
    out = []

    def add(field, ok, chosen, ref, not_sure=None):
        out.append({"field": field, "correct": bool(ok) and not missing,
                    "not_sure": chosen == NS if not_sure is None else not_sure,
                    "missing": missing, "ref": ref, "chosen": chosen})

    if family in ("P_surface", "M_recall"):
        for field in ("reference_entry", "reflectance", "finish", "shelter"):
            if field not in gold or not eligible.get(field):
                continue
            chosen = answer.get(field) if answer else None
            add(field, chosen == gold[field], chosen, gold[field])
        chosen = answer.get("reference_entry") if answer else None
        if eligible.get("reference_type"):
            add("reference_type", type_of.get(chosen) == gold["reference_type"], chosen, gold["reference_type"])
        # Thermal class implied by the chosen entry: a property score beside the exact entry.
        if thermal_of is not None and eligible.get("reference_entry") and gold["reference_entry"] in thermal_of:
            ref = thermal_of[gold["reference_entry"]]
            add("thermal_class", thermal_of.get(chosen) == ref, chosen, ref)
    elif family == "P_opening":
        for field in ("kind", "width", "see_through", "blocking", "state"):
            if eligible.get(field):
                chosen = answer.get(field) if answer else None
                add(field, chosen == gold[field], chosen, gold[field])
    elif family in ("A_exposure", "M_applyA"):
        for key in sorted(gold):
            for channel in ("sun", "rain"):
                if eligible[key][channel]:
                    chosen = ((answer.get(key) or {}).get(channel)) if answer else None
                    add(f"{key}.{channel}", chosen == gold[key][channel], chosen, gold[key][channel])
    elif family == "B_passage":
        if eligible["passes"]:
            chosen = answer.get("passes") if answer else None
            unsure = chosen == [NS]
            add("passes", chosen == gold["passes"], json.dumps(chosen), json.dumps(gold["passes"]), unsure)
            for channel in spec.PASSAGE_CHANNELS:
                truth = channel in gold["passes"]
                got = None if chosen is None or unsure else channel in chosen
                add(f"channel.{channel}", got is not None and got == truth, got, truth, unsure)
    elif family == "V_reseen":
        if eligible["images"]:
            chosen = answer.get("images") if answer else None
            unsure = chosen == [NS]
            add("images", chosen == gold["images"], json.dumps(chosen), json.dumps(gold["images"]), unsure)
            truth_any = gold["images"] != ["none"]
            got_any = None if chosen in (None, [NS]) else chosen != ["none"]
            add("any_visible", got_any is not None and got_any == truth_any, got_any, truth_any, unsure)
            for image in spec.EXTERIOR_IMAGES:
                truth = image in gold["images"]
                got = None if chosen in (None, [NS]) else image in chosen
                add(f"image.{image}", got is not None and got == truth, got, truth, unsure)
    elif family in ("D_same_type", "C_heating", "M_applyD"):
        chosen = answer.get("answer") if answer else None
        add("answer", chosen == gold["answer"], chosen, gold["answer"])
    return out


def _item_exact(item, gold_row, pred):
    """Whole-item exactness for multi-cell items (A tables, M_applyA grids)."""
    if item["family"] not in ("A_exposure", "M_applyA"):
        return None
    cells = [o for o in field_outcomes(item, gold_row, pred, {})]
    return all(o["correct"] for o in cells) if cells else None


def compute_outcomes(ds, predictions, type_of, thermal_of):
    """Field rows and item rows for predictions whose item is in this dataset."""
    items = {row["item_id"]: row for row in ds["items"]}
    answers = ds["answers"]
    outcomes, item_rows = [], []
    for pred in predictions:
        if pred["item_id"] not in items:          # e.g. an older run scored against a gated dataset
            continue
        item, gold_row = items[pred["item_id"]], answers[pred["item_id"]]
        base = {k: pred.get(k) for k in ("item_id", "family", "condition", "episode_id", "split", "round", "sample")}
        h = pred["round"] - item["last_seen"] if pred["round"] is not None and "last_seen" in item else None
        base["horizon"] = None if item["family"] in spec.MEMORY_FAMILIES and pred["condition"] == "M0" else h
        for o in field_outcomes(item, gold_row, pred, type_of, thermal_of):
            outcomes.append({**base, **o})
        item_rows.append({**base, "exact": _item_exact(item, gold_row, pred), "pred": pred})
    return outcomes, item_rows


def a_cell_meta(ds, outcome):
    """Side and annotator shelter of the marker behind an A/M_applyA cell."""
    key = outcome["field"].split(".")[0]
    answer = ds["answers"][outcome["item_id"]]
    if outcome["family"] == "A_exposure":
        number = key.split("_")[1]
        side = answer["tags"]["side"][key]
    else:
        number, side = str(ds_item(ds, outcome["item_id"])["marker"]), "indoor"
    return {"side": side, "shelter": ds["oracle"][outcome["episode_id"]]["markers"][number]["shelter"]}


COVER_TYPES = ("none", "slats_lattice", "overhead", "partial")


def outdoor_cover(ds, outcome):
    """The annotator's cover type of the outdoor space (scene level); None before dataset v3."""
    return ds["answers"][outcome["item_id"]]["tags"].get("outdoor_cover")


def sample_spread(rows):
    """Accuracy per repeated sample, their mean, standard deviation and range."""
    by = defaultdict(list)
    for o in rows:
        by[o["sample"]].append(o["correct"])
    if len(by) < 2:
        return None
    accs = [_mean(v) for _, v in sorted(by.items())]
    mean = _mean(accs)
    sd = (sum((a - mean) ** 2 for a in accs) / (len(accs) - 1)) ** 0.5
    return {"samples": len(accs), "by_sample": accs, "mean": mean, "sd": sd, "min": min(accs), "max": max(accs)}


def ds_item(ds, item_id):
    if "_item_index" not in ds:
        ds["_item_index"] = {row["item_id"]: row for row in ds["items"]}
    return ds["_item_index"][item_id]


# ── bootstrap over clusters ───────────────────────────────────────────────────
def cluster_ci(values_by_cluster, seed=20261020):
    """values_by_cluster: {cluster: [0/1 ...]}. Percentile CI of the pooled mean."""
    clusters = sorted(c for c, v in values_by_cluster.items() if v)
    if len(clusters) < 3:
        return None
    rng = random.Random(seed)
    stats = []
    for _ in range(BOOTSTRAP):
        sample = [rng.choice(clusters) for _ in clusters]
        pooled = [v for c in sample for v in values_by_cluster[c]]
        stats.append(sum(pooled) / len(pooled))
    stats.sort()
    return [stats[int(0.025 * BOOTSTRAP)], stats[int(0.975 * BOOTSTRAP) - 1]]


def paired_diff_ci(a_by_cluster, b_by_cluster, seed=20261020):
    """CI for mean(a) - mean(b) resampling whole clusters (same draw for both)."""
    clusters = sorted(set(a_by_cluster) & set(b_by_cluster))
    if len(clusters) < 3:
        return None
    rng = random.Random(seed)
    stats = []
    for _ in range(BOOTSTRAP):
        sample = [rng.choice(clusters) for _ in clusters]
        a = [v for c in sample for v in a_by_cluster[c]]
        b = [v for c in sample for v in b_by_cluster[c]]
        if a and b:
            stats.append(sum(a) / len(a) - sum(b) / len(b))
    stats.sort()
    n = len(stats)
    return [stats[int(0.025 * n)], stats[int(0.975 * n) - 1]] if n else None


def _summary(outcomes):
    n = len(outcomes)
    if not n:
        return None
    by_episode, by_building = defaultdict(list), defaultdict(list)
    for o in outcomes:
        by_episode[o["episode_id"]].append(1 if o["correct"] else 0)
        by_building[building_of(o["episode_id"])].append(1 if o["correct"] else 0)
    return {"n": n, "accuracy": _mean(o["correct"] for o in outcomes),
            "ci95_building": cluster_ci(by_building), "ci95_episode": cluster_ci(by_episode),
            "coverage": 1 - _mean(o["missing"] for o in outcomes),
            "not_sure_rate": _mean(o["not_sure"] for o in outcomes),
            "episodes": len(by_episode), "buildings": len(by_building)}


def _balanced(outcomes):
    """Mean of per-reference-class accuracy (e.g. hit and not_hit recall)."""
    by = defaultdict(list)
    for o in outcomes:
        by[o["ref"]].append(o["correct"])
    return _mean(_mean(v) for v in by.values()) if len(by) > 1 else None


def _paired(ra, rb):
    """Accuracy of ra and rb on their common (item, field, round) keys, CI by building."""
    key = lambda o: (o["item_id"], o["field"], o["round"])
    kb = {key(o) for o in rb}
    ra = [o for o in ra if key(o) in kb]
    ka = {key(o) for o in ra}
    rb = [o for o in rb if key(o) in ka]
    if not ra:
        return None
    ea, eb = defaultdict(list), defaultdict(list)
    for o in ra:
        ea[building_of(o["episode_id"])].append(int(o["correct"]))
    for o in rb:
        eb[building_of(o["episode_id"])].append(int(o["correct"]))
    a, b = _mean(o["correct"] for o in ra), _mean(o["correct"] for o in rb)
    return {"n_fields": len(ra), "first": a, "second": b, "difference": a - b,
            "ci95_building": paired_diff_ci(ea, eb)}


# ── main ──────────────────────────────────────────────────────────────────────
def score_run(dataset_dir, run_dir):
    ds = dataset_mod.load(dataset_dir)
    run = Path(run_dir)
    items = {row["item_id"]: row for row in ds["items"]}
    answers = ds["answers"]
    type_of = spec.material_type_of()
    hierarchy = json.loads(Path(ds["manifest"]["sources"]["hierarchy"]).read_text())["materials"]
    if dataset_mod.sha256_file(ds["manifest"]["sources"]["hierarchy"]) != ds["manifest"]["source_sha256"]["hierarchy"]:
        raise ValueError("Hierarchy source changed since the dataset was frozen")
    thermal_of = thermal_classes(hierarchy)
    predictions = _rows(run / "predictions.jsonl")
    notes = defaultdict(dict)
    for row in _rows(run / "notes.jsonl"):
        if row["text"]:
            notes[row["episode_id"]][row["round"]] = row["text"]
    outcomes, item_rows = compute_outcomes(ds, predictions, type_of, thermal_of)

    metrics = {"dataset": str(ds["root"]), "run": str(run), "reference": ds["manifest"]["reference_status"],
               "reference_corrections": ds["manifest"].get("corrections"),
               "intervals": "95% percentile bootstrap resampling whole buildings (Matterport scans)",
               "families": {}, "comparisons": {}, "baselines": {}, "diagnostics": {}, "memory": {},
               "variance": {}}

    def select(family=None, condition=None, **extra):
        rows = [o for o in outcomes if (family is None or o["family"] == family)
                and (condition is None or o["condition"] == condition)]
        for key, value in extra.items():
            rows = [o for o in rows if value(o)] if callable(value) else [o for o in rows if o.get(key) == value]
        return rows

    direction_of = lambda o: items[o["item_id"]].get("direction")
    side_guess = lambda o: "hit" if a_cell_meta(ds, o)["side"] == "exterior" else "not_hit"

    # ── L2 families: field-level summaries per condition ──────────────────────
    fields_of = defaultdict(set)
    for o in outcomes:
        fields_of[o["family"]].add(o["field"])
    for family in spec.L2_FAMILIES:
        fam = {}
        for condition in L2_SCORED_CONDITIONS:
            rows = select(family, condition)
            if not rows:
                continue
            block = {"all_fields": _summary(rows)}
            spread = sample_spread(rows)
            if spread:
                block["sample_spread"] = spread
            if family in ("A_exposure", "B_passage") and any(outdoor_cover(ds, o) for o in rows):
                for cover in COVER_TYPES:
                    sub = [o for o in rows if outdoor_cover(ds, o) == cover
                           and (family == "A_exposure" or o["field"].startswith("channel."))]
                    if sub:
                        block[f"outdoor_cover_{cover}"] = _summary(sub)
            if family == "A_exposure":
                for channel in ("sun", "rain"):
                    block[f"cells_{channel}"] = _summary([o for o in rows if o["field"].endswith("." + channel)])
                for direction in ("d1", "d2"):
                    block[f"cells_{direction}"] = _summary([o for o in rows if direction_of(o) == direction])
                block["balanced_accuracy"] = _balanced(rows)
                for direction in ("d1", "d2"):
                    block[f"balanced_{direction}"] = _balanced([o for o in rows if direction_of(o) == direction])
                block["cells_side_heuristic_wrong"] = _summary([o for o in rows if side_guess(o) != o["ref"]])
                block["cells_indoor_hit"] = _summary([o for o in rows if o["ref"] == "hit"
                                                      and a_cell_meta(ds, o)["side"] == "indoor"])
                block["cells_exterior_not_hit"] = _summary([o for o in rows if o["ref"] == "not_hit"
                                                            and a_cell_meta(ds, o)["side"] == "exterior"])
                for shelter in COVER_TYPES:
                    sub = [o for o in rows if a_cell_meta(ds, o)["shelter"] == shelter]
                    if sub:
                        block[f"marker_shelter_{shelter}"] = _summary(sub)
                block["answered_hit_share"] = _mean(o["chosen"] == "hit" for o in rows)
                tables = [r for r in item_rows if r["family"] == family and r["condition"] == condition]
                block["table_exact"] = {"n": len(tables), "accuracy": _mean(bool(r["exact"]) for r in tables)}
                pairs = defaultdict(list)
                for r in tables:
                    pairs[(items[r["item_id"]]["pair_id"], r["sample"])].append(bool(r["exact"]))
                block["pair_exact"] = {"n": len(pairs), "accuracy": _mean(all(v) and len(v) == 2 for v in pairs.values())}
            elif family == "B_passage":
                block["exact_set"] = _summary([o for o in rows if o["field"] == "passes"])
                for direction in ("d1", "d2"):
                    block[f"exact_set_{direction}"] = _summary([o for o in rows if o["field"] == "passes"
                                                                and direction_of(o) == direction])
                block["channels"] = _summary([o for o in rows if o["field"].startswith("channel.")])
                for channel in spec.PASSAGE_CHANNELS:
                    for direction in ("d1", "d2"):
                        block[f"{channel}_{direction}"] = _summary(
                            [o for o in rows if o["field"] == f"channel.{channel}" and direction_of(o) == direction])
                for tag in ("agree", "conflict", "undetermined"):
                    block[f"exact_set_rule_{tag}"] = _summary(
                        [o for o in rows if o["field"] == "passes" and answers[o["item_id"]]["tags"]["draft_rule"] == tag])
                exact = defaultdict(list)
                for o in rows:
                    if o["field"] == "passes":
                        exact[(items[o["item_id"]]["pair_id"], o["sample"])].append(o["correct"])
                block["pair_exact"] = {"n": len(exact), "accuracy": _mean(all(v) and len(v) == 2 for v in exact.values())}
            elif family == "V_reseen":
                for field in ("images", "any_visible"):
                    block[field] = _summary([o for o in rows if o["field"] == field])
                block["per_image"] = _summary([o for o in rows if o["field"].startswith("image.")])
                block["any_visible_balanced"] = _balanced([o for o in rows if o["field"] == "any_visible"])
            elif family == "C_heating":
                for ask in ("more", "less"):
                    block[f"ask_{ask}"] = _summary([o for o in rows if items[o["item_id"]]["ask"] == ask])
                block["balanced_accuracy"] = _balanced(rows)
                for order in ("original", "swapped"):
                    sub = [o for o in rows if answers[o["item_id"]]["tags"].get("order") == order]
                    if sub:
                        block[f"order_{order}"] = _summary(sub)
                pairs = defaultdict(list)
                for o in rows:
                    pairs[(items[o["item_id"]]["pair_id"], o["sample"])].append(o["correct"])
                block["pair_exact"] = {"n": len(pairs), "accuracy": _mean(all(v) and len(v) == 2 for v in pairs.values())}
            else:
                for field in sorted(fields_of[family]):
                    block[field] = _summary([o for o in rows if o["field"] == field])
                for field in ("finish", "shelter", "reflectance", "state", "width", "see_through"):
                    sub = [o for o in rows if o["field"] == field]
                    if sub:
                        block[f"{field}_balanced"] = _balanced(sub)
                if family == "P_surface":
                    for side in ("indoor", "exterior"):
                        block[f"shelter_{side}"] = _summary([o for o in rows if o["field"] == "shelter"
                                                             and answers[o["item_id"]]["tags"]["side"] == side])
            fam[condition] = block
        if fam:
            metrics["families"][family] = fam

    # ── paired comparisons (same items and fields; CI resamples buildings) ────
    def compare(name, ra, rb, labels):
        result = _paired(ra, rb)
        if result:
            result[labels[0]], result[labels[1]] = result.pop("first"), result.pop("second")
            metrics["comparisons"][name] = result

    for family in spec.L2_FAMILIES:
        for a, b in (("vision", "blind"), ("rules", "vision"), ("thinking", "vision")):
            compare(f"{family}: {a} - {b}", select(family, a), select(family, b), (a, b))
            if family == "A_exposure" and a != "vision":
                for direction in ("d1", "d2"):
                    keep = lambda o, d=direction: direction_of(o) == d
                    compare(f"{family} {direction}: {a} - {b}", [o for o in select(family, a) if keep(o)],
                            [o for o in select(family, b) if keep(o)], (a, b))

    # ── baselines from the reference itself, on the items this run answered ───
    answered = {r["item_id"] for r in item_rows if r["condition"] in ("vision", "M0")}
    base = metrics["baselines"]
    a_cells = [o for o in select("A_exposure", "vision")]
    if a_cells:
        model = _summary(a_cells)["accuracy"]
        base["A_exposure"] = {
            "model_vision": model,
            "all_not_hit": _mean(o["ref"] == "not_hit" for o in a_cells),
            "side_heuristic": _mean(side_guess(o) == o["ref"] for o in a_cells),
            "side_heuristic_balanced": _balanced([{**o, "correct": side_guess(o) == o["ref"]} for o in a_cells]),
            "model_balanced": _balanced(a_cells), "all_not_hit_balanced": 0.5}
        for direction in ("d1", "d2"):
            cells = [o for o in a_cells if direction_of(o) == direction]
            base["A_exposure"][f"{direction}_model"] = _mean(o["correct"] for o in cells)
            base["A_exposure"][f"{direction}_all_not_hit"] = _mean(o["ref"] == "not_hit" for o in cells)
            base["A_exposure"][f"{direction}_side_heuristic"] = _mean(side_guess(o) == o["ref"] for o in cells)
    b_items = [o for o in select("B_passage", "vision") if o["field"] == "passes"]
    if b_items:
        tags = [answers[o["item_id"]]["tags"]["draft_rule"] for o in b_items]
        majority = Counter(o["ref"] for o in b_items).most_common(1)[0]
        base["B_passage"] = {"model_vision_exact_set": _mean(o["correct"] for o in b_items),
                             "draft_rule_exact_set_undetermined_wrong": _mean(t == "agree" for t in tags),
                             "draft_rule_determined_items": sum(t != "undetermined" for t in tags),
                             "majority_set": majority[0], "majority_set_accuracy": majority[1] / len(b_items)}
    majority = {}
    for family in spec.L2_FAMILIES + spec.MEMORY_FAMILIES:
        values = defaultdict(Counter)
        for item_id, row in answers.items():
            if row["family"] != family or item_id not in answered:
                continue
            for field, value in row["gold"].items():
                if row["eligible"].get(field) is True:
                    values[field][json.dumps(value)] += 1
        majority[family] = {f: {"majority_value": json.loads(c.most_common(1)[0][0]),
                                "majority_accuracy": c.most_common(1)[0][1] / sum(c.values()), "n": sum(c.values())}
                            for f, c in values.items() if c}
    base["majority_reference_value"] = majority
    m_cells = [o for o in select("M_applyA", "M0")]
    if m_cells:
        base["M_applyA"] = {"model_M0": _mean(o["correct"] for o in m_cells),
                            "model_M0_balanced": _balanced(m_cells),
                            "all_not_hit": _mean(o["ref"] == "not_hit" for o in m_cells)}

    # ── consistency of D and C with the model's own material answers ─────────
    own_entry, gold_entry = {}, {}
    for r in item_rows:
        if r["family"] == "P_surface" and r["condition"] == "vision" and r["pred"]["status"] == "completed":
            own_entry[(r["episode_id"], items[r["item_id"]]["marker"])] = (r["pred"]["answer"] or {}).get("reference_entry")
    for item_id, row in answers.items():
        if row["family"] == "P_surface":
            gold_entry[(row["episode_id"], items[item_id]["marker"])] = row["gold"]["reference_entry"]

    def implied_answer(family, item, ea, eb):
        if ea not in hierarchy or eb not in hierarchy:
            return None
        if family == "D_same_type":
            ta, tb = type_of[ea], type_of[eb]
            return None if {ta, tb} & spec.D_EXCLUDED_TYPES else ("same" if ta == tb else "different")
        va, vb = hierarchy[ea].get("vhc_class"), hierarchy[eb].get("vhc_class")
        if va not in VHC_ORDER or vb not in VHC_ORDER:
            return None
        if va == vb:
            return "about_the_same"
        first_more = VHC_ORDER[va] < VHC_ORDER[vb]
        return "first" if first_more == (item["ask"] == "more") else "second"

    for family in ("D_same_type", "C_heating"):
        for condition in ("vision", "thinking"):
            agree, implied_correct = [], []
            for r in item_rows:
                if r["family"] != family or r["condition"] != condition or r["pred"]["status"] != "completed":
                    continue
                item = items[r["item_id"]]
                implied = implied_answer(family, item, own_entry.get((r["episode_id"], item["marker_a"])),
                                         own_entry.get((r["episode_id"], item["marker_b"])))
                if implied is None:
                    continue
                agree.append((r["pred"]["answer"] or {}).get("answer") == implied)
                implied_correct.append(implied == answers[r["item_id"]]["gold"]["answer"])
            if agree:
                metrics["comparisons"][f"{family} ({condition}): agrees with model's own material answers"] = {
                    "n": len(agree), "agreement": _mean(agree),
                    "accuracy_if_derived_from_own_materials": _mean(implied_correct)}

    # ── C diagnostics: conditional on own materials, MORE/LESS consistency ───
    for condition in ("vision", "thinking"):
        rows = [o for o in select("C_heating", condition)]
        if not rows:
            continue
        diag = {}
        for name, test in (("both_entries_exact", lambda e, g: e == g),
                           ("both_types_right", lambda e, g: type_of.get(e) == type_of.get(g)),
                           ("both_thermal_classes_right", lambda e, g: e in thermal_of and thermal_of.get(e) == thermal_of.get(g))):
            subset = []
            for o in rows:
                item = items[o["item_id"]]
                keys = [(o["episode_id"], item["marker_a"]), (o["episode_id"], item["marker_b"])]
                if all(test(own_entry.get(k), gold_entry.get(k)) for k in keys):
                    subset.append(o)
            diag[f"where_{name}"] = _summary(subset) or {"n": 0}
        by_pair = defaultdict(dict)
        for o in rows:
            by_pair[items[o["item_id"]]["pair_id"]][items[o["item_id"]]["ask"]] = o["chosen"]
        complete = [p for p in by_pair.values() if len(p) == 2]
        diag["pairs"] = len(complete)
        diag["pairs_same_first_or_second_for_more_and_less"] = sum(
            p["more"] == p["less"] and p["more"] in ("first", "second") for p in complete)
        diag["pairs_not_sure_both"] = sum(p["more"] == p["less"] == NS for p in complete)
        for ask in ("more", "less"):
            directed = [o for o in rows if items[o["item_id"]]["ask"] == ask and o["ref"] in ("first", "second")
                        and o["chosen"] in ("first", "second")]
            diag[f"ask_{ask}_reversed_share"] = {"n": len(directed),
                                                 "reversed": _mean(o["chosen"] != o["ref"] for o in directed)}
        directed = [o for o in rows if o["chosen"] in ("first", "second")]
        diag["share_answering_first"] = {
            ask: _mean(o["chosen"] == "first" for o in directed if items[o["item_id"]]["ask"] == ask)
            for ask in ("more", "less")}
        twins = defaultdict(dict)
        for o in rows:
            item = items[o["item_id"]]
            if item.get("pair_key"):
                order = answers[o["item_id"]]["tags"].get("order")
                chosen = o["chosen"]
                if order == "swapped" and chosen in ("first", "second"):
                    chosen = "second" if chosen == "first" else "first"      # back to the original order
                twins[(item["pair_key"], item["ask"], o["sample"])][order] = chosen
        complete_twins = [t for t in twins.values() if len(t) == 2]
        if complete_twins:
            diag["same_material_named_in_both_orders"] = {
                "n": len(complete_twins), "agreement": _mean(t["original"] == t["swapped"] for t in complete_twins)}
        metrics["diagnostics"][f"C_heating_{condition}"] = diag

    # ── memory ────────────────────────────────────────────────────────────────
    for family in spec.MEMORY_FAMILIES:
        fam = {}
        for condition in spec.MEMORY_CONDITIONS:
            rows = select(family, condition)
            if not rows:
                continue
            block = {"all": _summary(rows)}
            if family == "M_recall":
                for field in ("reference_entry", "reference_type", "thermal_class", "reflectance"):
                    block[field] = _summary([o for o in rows if o["field"] == field])
            if condition in OPEN_ORACLE_CONDITIONS:
                for bin_name in ("h0", "h1-3", "h4-7", "h8+"):
                    block[bin_name] = _summary([o for o in rows if _horizon_bin(o["horizon"]) == bin_name])
                block["round_12"] = _summary([o for o in rows if o["round"] == 12])
                block["post_crossing_rounds"] = _summary([o for o in rows if o["round"] >= 7])
            fam[condition] = block
        if not fam:
            continue
        m0 = {(o["item_id"], o["field"]): o["correct"] for o in select(family, "M0")}
        full12 = {(o["item_id"], o["field"]): o["correct"] for o in select(family, "M_full") if o["round"] == 12}
        common = sorted(set(m0) & set(full12))
        if common:
            fam["transition_collapse_M0_minus_full_at_12"] = {
                "n": len(common), "M0": _mean(m0[k] for k in common), "M_full@12": _mean(full12[k] for k in common),
                "difference": _mean(m0[k] for k in common) - _mean(full12[k] for k in common)}
        # Note gaps: ID oracle - own notes mixes forgetting with how precisely facts are written
        # down; the plain oracle states the same facts without catalogue entries.
        for name, a, b in (("gap_id_oracle_minus_own_notes", "M_oracle", "M_note"),
                           ("gap_plain_oracle_minus_own_notes", "M_oracle_plain", "M_note"),
                           ("gap_id_oracle_minus_plain_oracle", "M_oracle", "M_oracle_plain")):
            result = _paired(select(family, a), select(family, b))
            if result:
                result[a], result[b] = result.pop("first"), result.pop("second")
                if family == "M_recall":
                    result["by_field"] = {}
                    for field in ("reference_entry", "reference_type", "thermal_class", "reflectance"):
                        sub = _paired(select(family, a, field=field), select(family, b, field=field))
                        if sub:
                            result["by_field"][field] = {"n": sub["n_fields"], a: sub["first"], b: sub["second"],
                                                         "difference": sub["difference"]}
                fam[name] = result
        metrics["memory"][family] = fam
    # Did the model's own notes mention the target marker at all?
    mention = []
    for o in select(condition="M_note"):
        item = items[o["item_id"]]
        if o["round"] and o["round"] > 1:
            text = notes[o["episode_id"]].get(o["round"] - 1, "")
            mention.append({"mentioned": mentions_marker(text, item["marker"]), "correct": o["correct"]})
    if mention:
        metrics["memory"]["note_mentions_target"] = {
            "rate": _mean(m["mentioned"] for m in mention),
            "accuracy_when_mentioned": _mean(m["correct"] for m in mention if m["mentioned"]),
            "accuracy_when_not_mentioned": _mean(m["correct"] for m in mention if not m["mentioned"])}

    # ── run-to-run variance (temperature 1 repeats vs temperature 0) ─────────
    vision_answer = {r["item_id"]: r["pred"]["answer"] for r in item_rows
                     if r["condition"] == "vision" and r["pred"]["status"] == "completed"}
    repeats = [r for r in item_rows if r["condition"] == "variance" and r["pred"]["status"] == "completed"]
    if repeats:
        same = [r["pred"]["answer"] == vision_answer.get(r["item_id"]) for r in repeats if r["item_id"] in vision_answer]
        by_sample = defaultdict(list)
        for o in select(condition="variance"):
            by_sample[o["sample"]].append(o["correct"])
        metrics["variance"] = {"n_repeats": len(repeats), "identical_to_temperature_0": _mean(same),
                               "accuracy_by_sample": {str(s): _mean(v) for s, v in sorted(by_sample.items())}}

    (run / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    (run / "report.md").write_text(render_report(metrics) + "\n")
    return metrics


# ── comparing two runs on the same items ──────────────────────────────────────
def compare_runs(dataset_dir, run_a, run_b, out_path=None):
    """Score two runs against one dataset and compare them on their common answers.

    Rows are keyed by (condition, item, field, round, sample), so only answers both runs
    gave to the same question slot are compared; the CI resamples buildings."""
    ds = dataset_mod.load(dataset_dir)
    items = {row["item_id"]: row for row in ds["items"]}
    type_of = spec.material_type_of()
    hierarchy = json.loads(Path(ds["manifest"]["sources"]["hierarchy"]).read_text())["materials"]
    thermal_of = thermal_classes(hierarchy)
    keyed = []
    for run in (run_a, run_b):
        outcomes, _ = compute_outcomes(ds, _rows(Path(run) / "predictions.jsonl"), type_of, thermal_of)
        # Repeated samples (variance, thinking) are averaged per question slot.
        grouped = defaultdict(list)
        for o in outcomes:
            grouped[(o["condition"], o["item_id"], o["field"], o["round"])].append(o)
        keyed.append({k: {**v[0], "correct": _mean(int(o["correct"]) for o in v),
                          "not_sure": _mean(int(o["not_sure"]) for o in v)} for k, v in grouped.items()})
    common = [k for k in keyed[0] if k in keyed[1]]
    rows = []

    def block(label, keep):
        keys = [k for k in common if keep(keyed[0][k])]
        if not keys:
            return
        by_a, by_b = defaultdict(list), defaultdict(list)
        for k in keys:
            building = building_of(keyed[0][k]["episode_id"])
            by_a[building].append(keyed[0][k]["correct"])
            by_b[building].append(keyed[1][k]["correct"])
        a = _mean(keyed[0][k]["correct"] for k in keys)
        b = _mean(keyed[1][k]["correct"] for k in keys)
        rows.append({"measure": label, "n": len(keys), "a": a, "b": b, "difference": b - a,
                     "ci95_building": paired_diff_ci(by_b, by_a),
                     "not_sure_a": _mean(keyed[0][k]["not_sure"] for k in keys),
                     "not_sure_b": _mean(keyed[1][k]["not_sure"] for k in keys)})

    conditions = sorted({k[0] for k in common}, key=lambda c: (L2_SCORED_CONDITIONS + spec.MEMORY_CONDITIONS).index(c))
    for family in spec.L2_FAMILIES + spec.MEMORY_FAMILIES:
        for condition in conditions:
            here = lambda o, f=family, c=condition: o["family"] == f and o["condition"] == c
            block(f"{family} / {condition}", here)
            if family == "A_exposure":
                for direction in ("d1", "d2"):
                    block(f"  {direction}", lambda o, h=here, d=direction: h(o) and items[o["item_id"]]["direction"] == d)
                block("  indoor points that are hit", lambda o, h=here: h(o) and o["ref"] == "hit"
                      and a_cell_meta(ds, o)["side"] == "indoor")
            elif family == "B_passage":
                block("  exact set", lambda o, h=here: h(o) and o["field"] == "passes")
                for channel in spec.PASSAGE_CHANNELS:
                    for direction in ("d1", "d2"):
                        block(f"  {channel} {direction}", lambda o, h=here, ch=channel, d=direction: h(o)
                              and o["field"] == f"channel.{ch}" and items[o["item_id"]]["direction"] == d)
            elif family in ("P_surface", "M_recall", "P_opening"):
                for field in ("reference_entry", "reference_type", "thermal_class", "reflectance", "finish", "shelter",
                              "kind", "width", "see_through", "blocking", "state"):
                    block(f"  {field}", lambda o, h=here, f=field: h(o) and o["field"] == f)
    result = {"dataset": str(ds["root"]), "a": str(run_a), "b": str(run_b), "rows": rows}
    lines = [f"# Stage 2: run comparison", "", f"A = `{run_a}`", f"B = `{run_b}`", "",
             "Both runs scored against the same frozen dataset, on the answers both runs gave to the same "
             "question slot. Difference = B - A; interval resamples whole buildings.", "",
             "| measure | n | A | B | B - A | 95% interval | not sure A → B |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        ci = r["ci95_building"]
        lines.append(f"| {r['measure']} | {r['n']} | {_pct(r['a'])} | {_pct(r['b'])} | {100 * r['difference']:+.1f} | "
                     f"{'—' if not ci else f'[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]'} | "
                     f"{_pct(r['not_sure_a'])} → {_pct(r['not_sure_b'])} |")
    text = "\n".join(lines) + "\n"
    if out_path:
        Path(out_path).write_text(text)
        Path(out_path).with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    return result, text


# ── report ────────────────────────────────────────────────────────────────────
def _pct(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def _fmt(summary):
    if summary is None:
        return "—"
    if isinstance(summary, (int, float)):
        return _pct(summary)
    if "sd" in summary:
        return (f"mean {_pct(summary['mean'])} ± {100 * summary['sd']:.1f} pts over {summary['samples']} samples "
                f"(range {_pct(summary['min'])}–{_pct(summary['max'])})")
    if "agreement" in summary:
        return f"{_pct(summary['agreement'])} (n={summary['n']})"
    if summary and all(isinstance(v, (int, float, type(None))) for v in summary.values()) and "n" not in summary:
        return ", ".join(f"{k} {_pct(v)}" for k, v in summary.items())
    if "accuracy" not in summary:
        return f"n={summary.get('n', 0)}"
    if "coverage" not in summary:
        return f"{_pct(summary['accuracy'])} (n={summary['n']})"
    ci = summary.get("ci95_building")
    text = f"{_pct(summary['accuracy'])} (n={summary['n']})"
    if ci:
        text += f" [{_pct(ci[0])}, {_pct(ci[1])}]"
    if summary.get("not_sure_rate"):
        text += f", not sure {_pct(summary['not_sure_rate'])}"
    if summary.get("coverage") is not None and summary["coverage"] < 1:
        text += f", answered {_pct(summary['coverage'])}"
    return text


def render_report(metrics):
    corrections = metrics.get("reference_corrections") or {}
    lines = ["# Stage 2 results", "", f"Reference: {metrics['reference']}."
             + (f" Annotator corrections: {corrections.get('relabels', 0)} relabels; "
                f"{corrections.get('pending_unscored', 0)} cells/items unscored pending their review."
                if corrections else ""), "",
             "Accuracy is exact match; missing, invalid and not_sure answers count as wrong. "
             "Brackets: 95% interval resampling whole buildings (shown with 3 or more buildings).", ""]
    for family, by_condition in metrics["families"].items():
        lines += [f"## {family}", "", "| measure | " + " | ".join(by_condition) + " |",
                  "|---|" + "---|" * len(by_condition)]
        measures = []
        for block in by_condition.values():
            for name in block:
                if name not in measures:
                    measures.append(name)
        for name in measures:
            lines.append(f"| {name} | " + " | ".join(_fmt(block.get(name)) for block in by_condition.values()) + " |")
        lines.append("")
    if metrics["comparisons"]:
        lines += ["## Comparisons", "", "| comparison | n | values | difference | 95% interval |", "|---|---|---|---|---|"]
        for name, c in metrics["comparisons"].items():
            if "difference" in c:
                keys = [k for k in c if k not in ("n_fields", "difference", "ci95_building")]
                values = ", ".join(f"{k} {_pct(c[k])}" for k in keys)
                ci = c.get("ci95_building")
                lines.append(f"| {name} | {c['n_fields']} | {values} | {100 * c['difference']:+.1f} pts | "
                             f"{'—' if not ci else f'[{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]'} |")
            else:
                lines.append(f"| {name} | {c['n']} | agreement {_pct(c['agreement'])}; derived accuracy "
                             f"{_pct(c['accuracy_if_derived_from_own_materials'])} | | |")
        lines.append("")
    base = metrics["baselines"]
    if base:
        lines += ["## Baselines (reference-only predictors on the same items)", ""]
        if "A_exposure" in base:
            a = base["A_exposure"]
            lines += ["| A cells | model (vision) | always not_hit | outside = hit, inside = not hit |",
                      "|---|---|---|---|",
                      f"| all | {_pct(a['model_vision'])} | {_pct(a['all_not_hit'])} | {_pct(a['side_heuristic'])} |",
                      f"| d1 (from above) | {_pct(a['d1_model'])} | {_pct(a['d1_all_not_hit'])} | {_pct(a['d1_side_heuristic'])} |",
                      f"| d2 (sideways) | {_pct(a['d2_model'])} | {_pct(a['d2_all_not_hit'])} | {_pct(a['d2_side_heuristic'])} |",
                      f"| balanced (mean of hit and not_hit recall) | {_pct(a['model_balanced'])} | 50.0% | "
                      f"{_pct(a['side_heuristic_balanced'])} |", ""]
        if "B_passage" in base:
            b = base["B_passage"]
            lines += [f"B exact set: model {_pct(b['model_vision_exact_set'])}; draft direction-agnostic rule "
                      f"{_pct(b['draft_rule_exact_set_undetermined_wrong'])} (undetermined counted wrong, "
                      f"{b['draft_rule_determined_items']} items determined); most common set {b['majority_set']} "
                      f"{_pct(b['majority_set_accuracy'])}.", ""]
        if "M_applyA" in base:
            lines += [f"Memory exposure (M_applyA cells): M0 {_pct(base['M_applyA']['model_M0'])}; always not_hit "
                      f"{_pct(base['M_applyA']['all_not_hit'])}.", ""]
        lines += ["| family | field | most common reference value | its accuracy | n |", "|---|---|---|---|---|"]
        for family, fields in base.get("majority_reference_value", {}).items():
            for field, m in fields.items():
                lines.append(f"| {family} | {field} | {m['majority_value']} | {_pct(m['majority_accuracy'])} | {m['n']} |")
        lines.append("")
    for name, diag in metrics["diagnostics"].items():
        lines += [f"## Diagnostics: {name}", ""]
        for key, value in diag.items():
            if isinstance(value, dict) and "reversed" in value:
                lines.append(f"- {key}: {_pct(value['reversed'])} of {value['n']} first/second answers point the other way")
            elif isinstance(value, dict):
                lines.append(f"- {key}: {_fmt(value)}")
            else:
                lines.append(f"- {key}: {value}")
        lines.append("")
    if metrics["memory"]:
        lines += ["## Memory across the transition", ""]
        for family, block in metrics["memory"].items():
            if family == "note_mentions_target":
                lines += [f"Own notes mention the target marker in {_pct(block['rate'])} of note-condition answers; "
                          f"accuracy when mentioned {_pct(block['accuracy_when_mentioned'])}, when not "
                          f"{_pct(block['accuracy_when_not_mentioned'])}.", ""]
                continue
            lines += [f"### {family}", "", "| condition | all | h0 | h1-3 | h4-7 | h8+ | round 12 |",
                      "|---|---|---|---|---|---|---|"]
            for condition in spec.MEMORY_CONDITIONS:
                c = block.get(condition)
                if not c:
                    continue
                lines.append(f"| {condition} | {_fmt(c['all'])} | " + " | ".join(
                    _fmt(c.get(b)) for b in ("h0", "h1-3", "h4-7", "h8+", "round_12")) + " |")
            if family == "M_recall":
                lines += ["", "| condition | entry | type | thermal class | reflectance |", "|---|---|---|---|---|"]
                for condition in spec.MEMORY_CONDITIONS:
                    c = block.get(condition)
                    if c:
                        lines.append(f"| {condition} | " + " | ".join(
                            _fmt(c.get(f)) for f in ("reference_entry", "reference_type", "thermal_class", "reflectance")) + " |")
            for key in ("transition_collapse_M0_minus_full_at_12", "gap_id_oracle_minus_own_notes",
                        "gap_plain_oracle_minus_own_notes", "gap_id_oracle_minus_plain_oracle"):
                if key in block:
                    c = block[key]
                    text = f"\n{key}: {100 * c['difference']:+.1f} pts (n={c.get('n', c.get('n_fields'))})"
                    if c.get("ci95_building"):
                        text += f" [{100 * c['ci95_building'][0]:+.1f}, {100 * c['ci95_building'][1]:+.1f}]"
                    if c.get("by_field"):
                        text += "; by field " + ", ".join(f"{f} {100 * v['difference']:+.1f}" for f, v in c["by_field"].items())
                    lines.append(text)
            lines.append("")
    if metrics["variance"]:
        v = metrics["variance"]
        lines += [f"Variance: {v['n_repeats']} temperature-1 repeats; identical to the temperature-0 answer "
                  f"{_pct(v['identical_to_temperature_0'])}; accuracy by sample "
                  + ", ".join(f"{k}: {_pct(a)}" for k, a in v["accuracy_by_sample"].items()) + ".", ""]
    return "\n".join(lines)
