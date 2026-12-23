#!/usr/bin/env python3
"""BLOCKMIND final protocol (2026-12-09): development / test split, robustness subset, anchor set and item tags.

  dev         6 Stage 2 buildings that have exactly one walk and whose walk passes the site's scene gates
              (data/stage2_walks manifest gates.failed_scenes), drawn with
              random.Random("final-20261209-dev") from the sorted candidates; their walks and every Stage 1 v6 point in
              those buildings are dev. Dev is for the trial run and later changes only, never in reported results.
  test        every other building (all its Stage 1 points and Stage 2 walks).
  robustness  from test only. Stage 2: 10 whole walks that pass the gates, at most 2 per building: the passing test
              walks in sorted order, shuffled with random.Random("final-20261209-robustness"), taken in that order.
              Stage 1: 200 test points (the same Random, continued), stratified by the final gold material class
              (proportional, largest remainder, at least 2 per class where the class has 2; points unscored for
              material form their own stratum), and within each class proportionally by reflectance (at least one of
              each reflectance where the class has both and its share is 2 or more). Points scored for nothing are left
              out. Classes come from final_keys.s1_material_key (merge + paint rule), before QC removals.
  anchor      from test only, random.Random("final-20261209-anchor"), outside the robustness subset: 20 Stage 1 points
              scored for material; 30 Stage 2 single-request vision items scored in the frozen key (P_surface 9,
              P_opening 7, D_same_type 7, V_reseen 7) from test walks outside the robustness walks.
  tags        every item: data source "matterport3d" (no private photos). Stage 1: eyes_off = the 807 points not in
              the point list shown to models before the freeze (never sent to any model). Stage 2 scenario items (A_exposure, B_passage and the four
              M_applyA scenarios): whether the scenario contradicts the door as photographed (their observed state): SEALED
              while open / ajar, FULLY OPEN while closed. The final Stage 2 key refines this with qc/door_state_flags.json
              ("mixed" when the state changes between images).

  $PY scripts/final_splits.py build      # -> data/benchmark/splits.json (refuses to overwrite)
  $PY scripts/final_splits.py check      # rebuilds in memory, compares, and checks the invariants
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys

NEW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NEW), str(NEW / "scripts")]
import final_common as C  # noqa: E402
import final_keys as K  # noqa: E402
from blockmind.level2 import spec  # noqa: E402

SEED_DEV, SEED_ROB, SEED_ANCHOR = "final-20261209-dev", "final-20261209-robustness", "final-20261209-anchor"
N_DEV_BUILDINGS = 6
N_ROB_WALKS, MAX_ROB_PER_BUILDING = 10, 2
N_ROB_S1, MIN_PER_CLASS = 200, 2
N_ANCHOR_S1 = 20
ANCHOR_S2 = {"P_surface": 9, "P_opening": 7, "D_same_type": 7, "V_reseen": 7}
UNSCORED = "(material unscored)"


def largest_remainder(total, sizes, minimum):
    """Proportional integer allocation of total over {key: size} with a per-key floor min(minimum, size)."""
    n = sum(sizes.values())
    floor = {k: min(minimum, s) for k, s in sizes.items()}
    quota = {k: total * s / n for k, s in sizes.items()}
    alloc = {k: max(floor[k], min(s, int(quota[k]))) for k, s in sizes.items()}
    order = sorted(sizes, key=lambda k: (-(quota[k] - int(quota[k])), k))
    while sum(alloc.values()) < total:
        grew = False
        for k in order:
            if sum(alloc.values()) >= total:
                break
            if alloc[k] < sizes[k] and alloc[k] < quota[k] + 1:
                alloc[k] += 1
                grew = True
        if not grew:
            for k in sorted(sizes, key=lambda k: (-(sizes[k] - alloc[k]), k)):
                if alloc[k] < sizes[k]:
                    alloc[k] += 1
                    break
    while sum(alloc.values()) > total:          # floors pushed the sum over: take from the most over-quota class
        k = max((k for k in alloc if alloc[k] > floor[k]), key=lambda k: (alloc[k] - quota[k], k))
        alloc[k] -= 1
    return alloc


def build_splits():
    manifest = json.loads((C.S2_RING / "manifest.json").read_text())
    failed = set(manifest["gates"]["failed_scenes"])
    episodes = sorted(manifest["episodes"])
    s2_items = K.rows(C.S2_RING / "items.jsonl")
    s2_answers = {r["item_id"]: r for r in K.rows(C.S2_RING / "answers.jsonl")}
    s1_items = K.rows(C.S1_RING / "items.jsonl")
    s1_answers = {r["sample_id"]: r for r in K.rows(C.S1_RING / "answers.jsonl")}
    # the points shown to a model before the protocol was frozen: every point outside the recorded eyes-off list
    # (the earlier point list that defined it is not part of the release)
    v4_ids = set(s1_answers) - set(json.loads(C.SPLITS.read_text())["tags"]["stage1_eyes_off"])
    classes = K.stage1_material_classes()
    export = {e["episode_id"]: e for e in json.loads(C.ANN_S2.read_text())["episodes"]}

    walks = defaultdict(list)
    for e in episodes:
        walks[C.building_of_episode(e)].append(e)
    s1_buildings = sorted({r["scene_id"] for r in s1_items})
    if not set(walks) <= set(s1_buildings):
        raise SystemExit("a Stage 2 building has no Stage 1 points")

    # dev
    candidates = sorted(b for b, ws in walks.items() if len(ws) == 1 and ws[0] not in failed)
    dev_buildings = sorted(random.Random(SEED_DEV).sample(candidates, N_DEV_BUILDINGS))
    buildings = {b: ("dev" if b in dev_buildings else "test") for b in s1_buildings}
    dev_eps = sorted(e for b in dev_buildings for e in walks[b])
    test_eps = sorted(e for e in episodes if buildings[C.building_of_episode(e)] == "test")
    dev_s1 = sorted(r["sample_id"] for r in s1_items if buildings[r["scene_id"]] == "dev")
    test_s1 = sorted(r["sample_id"] for r in s1_items if buildings[r["scene_id"]] == "test")

    # robustness: Stage 2 walks
    rng = random.Random(SEED_ROB)
    pool = sorted(e for e in test_eps if e not in failed)
    rng.shuffle(pool)
    rob_eps, per_building = [], Counter()
    for e in pool:
        b = C.building_of_episode(e)
        if per_building[b] < MAX_ROB_PER_BUILDING:
            rob_eps.append(e)
            per_building[b] += 1
        if len(rob_eps) == N_ROB_WALKS:
            break
    rob_eps = sorted(rob_eps)
    rob_items = sorted(i["item_id"] for i in s2_items if i["episode_id"] in set(rob_eps))
    fam_cover = {}
    for e in rob_eps:
        its = [i for i in s2_items if i["episode_id"] == e]
        fam_cover[e] = {f: {"items": sum(i["family"] == f for i in its),
                            "items_scored_frozen_key": sum(i["family"] == f and K.any_true(s2_answers[i["item_id"]]["eligible"])
                                                           for i in its)}
                        for f in sorted({i["family"] for i in s2_items})}

    # robustness: Stage 1 points (same Random, continued)
    strata = defaultdict(lambda: defaultdict(list))
    for sid in test_s1:
        label, m_ok, r_ok = classes[sid]
        if not (m_ok or r_ok):
            continue
        cls = label if m_ok else UNSCORED
        strata[cls][s1_answers[sid]["reflectance"]].append(sid)
    sizes = {c: sum(len(v) for v in d.values()) for c, d in strata.items()}
    alloc = largest_remainder(N_ROB_S1, sizes, MIN_PER_CLASS)
    rob_s1, strata_report = [], {}
    for cls in sorted(strata):
        cells = {r: sorted(ids) for r, ids in strata[cls].items()}
        sub = largest_remainder(alloc[cls], {r: len(v) for r, v in cells.items()}, 1 if alloc[cls] >= 2 else 0)
        for r in sorted(cells):
            take = sorted(rng.sample(cells[r], sub[r]))
            rob_s1 += take
        strata_report[cls] = {"population": {r: len(v) for r, v in sorted(cells.items())}, "drawn": dict(sorted(sub.items()))}
    rob_s1 = sorted(rob_s1)

    # anchor
    arng = random.Random(SEED_ANCHOR)
    rob_set = set(rob_s1)
    s1_pool = [s for s in test_s1 if classes[s][1] and s not in rob_set]
    anchor_s1 = sorted(arng.sample(s1_pool, N_ANCHOR_S1))
    rob_ep_set = set(rob_eps)
    anchor_s2 = []
    for fam, n in ANCHOR_S2.items():
        fam_pool = sorted(i["item_id"] for i in s2_items if i["family"] == fam and i["episode_id"] in set(test_eps)
                          and i["episode_id"] not in rob_ep_set and K.any_true(s2_answers[i["item_id"]]["eligible"]))
        anchor_s2 += sorted(arng.sample(fam_pool, n))

    # tags
    state = {e: K.opening_frozen(export[e])["state"] for e in episodes}
    s2_tags = {}
    for i in s2_items:
        t = {"data_source": "matterport3d"}
        if i["family"] in ("A_exposure", "B_passage"):
            t["scenario_vs_photo"] = K.scenario_tag(i["condition"], state[i["episode_id"]], None)
        elif i["family"] == "M_applyA":
            t["scenario_vs_photo"] = {sid: K.scenario_tag(cond, state[i["episode_id"]], None)
                                      for sid, _, cond in spec.SCENARIOS}
        s2_tags[i["item_id"]] = t
    eyes_off = sorted(set(s1_answers) - v4_ids)
    if len(eyes_off) != 807:
        raise SystemExit(f"expected 807 eyes-off points, found {len(eyes_off)}")

    def s1_counts(ids):
        return dict(sorted(Counter(K.s1_source(s) for s in ids).items())) | {"total": len(ids)}
    contra = Counter()
    for iid, t in s2_tags.items():
        sv = t.get("scenario_vs_photo")
        if sv is None:
            continue
        for v in (sv.values() if "scenario" not in sv else [sv]):
            contra[f"{iid.split(':')[0]}|contradicts={v['contradicts']}"] += 1
    counts = {
        "buildings": {"dev": len(dev_buildings), "test": sum(v == "test" for v in buildings.values()),
                      "stage2_buildings_test": len({C.building_of_episode(e) for e in test_eps})},
        "walks": {"dev": len(dev_eps), "test": len(test_eps), "test_passing_gates": sum(e not in failed for e in test_eps)},
        "stage1_points": {"dev": s1_counts(dev_s1), "test": s1_counts(test_s1),
                          "eyes_off": {"dev": sum(s in set(dev_s1) for s in eyes_off),
                                       "test": sum(s in set(test_s1) for s in eyes_off)}},
        "stage2_items": {"dev": sum(buildings[C.building_of_episode(i["episode_id"])] == "dev" for i in s2_items),
                         "test": sum(buildings[C.building_of_episode(i["episode_id"])] == "test" for i in s2_items)},
        "robustness": {"walks": len(rob_eps), "buildings": len({C.building_of_episode(e) for e in rob_eps}),
                       "stage2_items": len(rob_items), "stage1_points": s1_counts(rob_s1),
                       "stage1_reflectance": dict(Counter(s1_answers[s]["reflectance"] for s in rob_s1)),
                       "stage1_eyes_off": sum(s in set(eyes_off) for s in rob_s1)},
        "anchor": {"stage1": len(anchor_s1), "stage2": dict(Counter(i.split(":")[0] for i in anchor_s2))},
        "scenario_vs_photo": dict(sorted(contra.items())),
    }
    return {
        "protocol": C.PROTOCOL,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "seed": {"dev": SEED_DEV, "robustness": SEED_ROB, "anchor": SEED_ANCHOR},
        "rules": {"dev": f"{N_DEV_BUILDINGS} of the {len(candidates)} one-walk Stage 2 buildings whose walk passes the "
                         "scene gates: random.Random(seed.dev).sample(sorted candidates); all their Stage 1 points",
                  "robustness_stage2": f"{N_ROB_WALKS} test walks passing the gates, <= {MAX_ROB_PER_BUILDING} per building "
                                       "(sorted, shuffled with Random(seed.robustness), taken in order)",
                  "robustness_stage1": f"{N_ROB_S1} test points, same Random continued: final material class "
                                       f"(merge + paint rule, before QC) proportional, >= {MIN_PER_CLASS} per class, "
                                       "reflectance proportional within class (>= 1 each when the share is >= 2); "
                                       f"'{UNSCORED}' = points scored for reflectance only",
                  "anchor": "Random(seed.anchor): Stage 1 points scored for material outside the robustness subset, then "
                            f"Stage 2 items {ANCHOR_S2} scored in the frozen key, from test walks outside the robustness walks",
                  "scenario_vs_photo": "SEALED while their observed state is open / ajar, or FULLY OPEN while closed; the final "
                                       "Stage 2 key adds 'mixed' for walks whose door state changes"},
        "buildings": buildings,
        "dev": {"buildings": dev_buildings, "candidates": candidates, "episodes": dev_eps, "stage1": dev_s1},
        "test": {"episodes": test_eps},
        "robustness": {"episodes": rob_eps, "items": rob_items, "stage1": rob_s1, "episode_families": fam_cover,
                       "stage1_strata": strata_report},
        "anchor": {"stage1": anchor_s1, "stage2_items": anchor_s2},
        "tags": {"data_source": "matterport3d", "stage1_eyes_off": eyes_off,
                 "stage1": {s: {"data_source": "matterport3d", "eyes_off": s in set(eyes_off)} for s in sorted(s1_answers)},
                 "stage2": s2_tags},
        "counts": counts,
        "inputs": {name: K.file_record(p) for name, p in (
            ("stage1_items", C.S1_RING / "items.jsonl"), ("stage1_answers", C.S1_RING / "answers.jsonl"),
            ("stage2_manifest", C.S2_RING / "manifest.json"),
            ("stage2_items", C.S2_RING / "items.jsonl"), ("stage2_answers", C.S2_RING / "answers.jsonl"),
            ("stage2_export", C.ANN_S2))},
        "code_sha256": {str(Path(p).resolve()): C.sha256_file(p) for p in (Path(__file__), Path(K.__file__), Path(C.__file__))},
    }


def check_splits(s, rebuilt=None):
    """Invariants of a splits document; with rebuilt, also that a fresh build gives the same selection."""
    b = s["buildings"]
    dev = {x for x, v in b.items() if v == "dev"}
    assert dev == set(s["dev"]["buildings"]) and not dev & {x for x, v in b.items() if v == "test"}
    assert len(dev) == N_DEV_BUILDINGS and set(b.values()) <= {"dev", "test"}
    s1 = {r["sample_id"]: r["scene_id"] for r in K.rows(C.S1_RING / "items.jsonl")}
    manifest = json.loads((C.S2_RING / "manifest.json").read_text())
    failed = set(manifest["gates"]["failed_scenes"])
    walks = Counter(C.building_of_episode(e) for e in manifest["episodes"])
    for e in s["dev"]["episodes"]:
        assert e not in failed and walks[C.building_of_episode(e)] == 1
    assert set(s["dev"]["stage1"]) == {x for x, sc in s1.items() if b[sc] == "dev"}
    assert set(s["dev"]["episodes"]) | set(s["test"]["episodes"]) == set(manifest["episodes"])
    assert not set(s["dev"]["episodes"]) & set(s["test"]["episodes"])
    rob = s["robustness"]
    assert len(rob["episodes"]) == N_ROB_WALKS and all(e in s["test"]["episodes"] and e not in failed for e in rob["episodes"])
    assert max(Counter(C.building_of_episode(e) for e in rob["episodes"]).values()) <= MAX_ROB_PER_BUILDING
    assert len(rob["stage1"]) == N_ROB_S1 and all(b[s1[x]] == "test" for x in rob["stage1"])
    assert all(i.split(":")[1] in rob["episodes"] for i in rob["items"])
    anc = s["anchor"]
    assert len(anc["stage1"]) == N_ANCHOR_S1 and all(b[s1[x]] == "test" for x in anc["stage1"])
    assert not set(anc["stage1"]) & set(rob["stage1"])
    assert len(anc["stage2_items"]) == sum(ANCHOR_S2.values())
    assert all(i.split(":")[1] in s["test"]["episodes"] and i.split(":")[1] not in rob["episodes"] for i in anc["stage2_items"])
    assert len(s["tags"]["stage1_eyes_off"]) == 807 and len(s["tags"]["stage1"]) == len(s1)
    assert all(t["data_source"] == "matterport3d" for t in list(s["tags"]["stage1"].values()) + list(s["tags"]["stage2"].values()))
    if rebuilt is not None:
        for key in ("buildings", "dev", "test", "robustness", "anchor", "tags", "counts"):
            assert s[key] == rebuilt[key], f"splits.json {key} differs from a fresh build"
    return True


def report(s):
    c = s["counts"]
    lines = [f"dev buildings {s['dev']['buildings']}", f"dev walks {s['dev']['episodes']}",
             f"walks dev / test: {c['walks']['dev']} / {c['walks']['test']} (test passing gates {c['walks']['test_passing_gates']})",
             f"Stage 1 points dev {c['stage1_points']['dev']}", f"Stage 1 points test {c['stage1_points']['test']}",
             f"eyes-off dev / test: {c['stage1_points']['eyes_off']}",
             f"Stage 2 items dev / test: {c['stage2_items']}",
             f"robustness walks {s['robustness']['episodes']}", f"robustness counts {c['robustness']}",
             f"anchor {c['anchor']}", f"scenario vs photo {c['scenario_vs_photo']}"]
    for e, fams in s["robustness"]["episode_families"].items():
        lines.append(f"  {e}: " + ", ".join(f"{f} {v['items_scored_frozen_key']}/{v['items']}" for f, v in fams.items()))
    print("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "check"])
    ap.add_argument("--out", default=str(C.SPLITS))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.cmd == "build":
        K.refuse_nonempty(out)
        s = build_splits()
        check_splits(s)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(s, indent=1, sort_keys=True) + "\n")
        report(s)
        print(f"-> {out}")
    else:
        s = json.loads(out.read_text())
        for name, rec in s["inputs"].items():
            if name == "stage1_v4_items":      # the earlier point list behind the eyes-off tags (not shipped)
                continue
            if C.sha256_file(rec["path"]) != rec["sha256"]:
                raise SystemExit(f"input {name} changed since the split was built")
        check_splits(s, build_splits())
        report(s)
        print("splits ok")


if __name__ == "__main__":
    main()
