#!/usr/bin/env python3
"""Raycast labels for every Level 2 exposure (A) cell: the geometric cross-check of final-runs protocol 1.6.

Never a reference for any decision (see blockmind/level2/raycast.py for the labelling rules). For every
episode with A items: each marker's 3D point is recomputed by casting from its anchor camera through the
annotated pixel onto the Matterport mesh (and checked against the site's stored point and its object-ID
map); every cell (marker x direction x OPEN/SEALED x sun/rain) is labelled hit / not_hit / indeterminate;
the labels are compared with annotator 1 (and annotator 2 when a second label file is given).

Outputs in --out:
  cells.jsonl      one row per A cell: raycast label, reason, blocker, flags, annotator label(s), agreement,
                   suggested disagreement category
  markers.jsonl    marker points, normals and the point checks
  summary.md       label counts, agreement (raw, Cohen's kappa, Gwet's AC1; building-clustered 95% intervals)
                   overall and by direction x side, the all-agree subset, disagreements with suggested categories
  sheets/          verification images: the ray drawn into the anchor frame and the frame that shows it best

Directions: d1 straight up; d2 against the frozen horizontal travel direction (--d2 file; scenes are
labelled with the file's status and flags); --inclined DEG adds a ray rising at DEG degrees toward the d2
source (the protocol's 45-degree exploratory set), written as direction "i<DEG>".

    python scripts/l2_raycast_labels.py --out results/raytraced_exposure_parallel [--sheets 40]
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from blockmind.level2 import dataset as dataset_mod, raycast as rc  # noqa: E402
from blockmind.level2.scoring import building_of  # noqa: E402

SITE = Path("data/annotation_tasks/stage2")
EXPORT = Path("not_released/annotator_1_stage2_first_export.json")
D2 = REPO / "results" / "door_directions" / "d2_directions_proposed.json"
FONT = "data/fonts/DejaVuSans-Bold.ttf"
THIN_RATIO = 0.5          # boundary box thin/wide radius above this: the box may hold a swung leaf


# ── inputs ────────────────────────────────────────────────────────────────────
def closure_sun(boundary):
    """SEALED polygon for the sun channel, from the annotator's closure answers."""
    glazing, pane = boundary.get("glazing"), boundary.get("pane_transparency")
    if glazing == "absent" or pane == "opaque":
        return "block"
    if glazing == "present" and pane == "clear":
        return "pass"
    if glazing == "present" and pane in ("obscured", "frosted", "tinted_obscured"):
        return "block"
    return "unknown"


def object_boxes(geometry, exclude):
    boxes = []
    for oid, o in geometry["objects"].items():
        if int(oid) == exclude or o.get("mpcat40_name") not in rc.GLAZING_UNKNOWN:
            continue
        a0, a1 = np.asarray(o["obb_axis0"], dtype=float), np.asarray(o["obb_axis1"], dtype=float)
        boxes.append(rc.Box(np.asarray(o["obb_center_m"], dtype=float), np.stack([a0, a1, np.cross(a0, a1)]),
                            np.asarray(o["obb_radii_m"], dtype=float)))
    return boxes


def marker_point(scene, frame, marker, boundary_object):
    """Cast from the anchor camera through the marker pixel; take the first hit on the marker's object."""
    origin, d = rc.camera_ray(frame, marker["x"], marker["y"])
    hits = [(t, f) for t, f in scene.hits(origin, d) if t < 30.0]
    target = marker.get("object_id")
    chosen, note = None, "first hit on the annotated object"
    for t, f in hits:
        if int(scene.face_object[f]) == target:
            chosen = (t, f)
            break
    if chosen is None:
        visible = [(t, f) for t, f in hits if int(scene.face_object[f]) != boundary_object] or hits
        if not visible:
            return None
        chosen, note = visible[0], f"annotated object {target} not on the camera ray; first visible surface used"
    t, f = chosen
    normal = scene.face_normal[f].astype(float)
    if normal @ d > 0:
        normal = -normal                                 # the visible side faces the camera
    first = int(scene.face_object[hits[0][1]])
    return {"point": origin + t * d, "normal": normal, "face": f, "object": int(scene.face_object[f]),
            "distance_from_camera_m": round(t, 3), "note": note,
            "occluded_by": None if first == int(scene.face_object[f]) else scene.category.get(first, "unlabeled")}


# ── agreement statistics ──────────────────────────────────────────────────────
def agreement(pairs):
    """pairs: [(a, b)] binary labels -> raw agreement, Cohen's kappa, Gwet's AC1."""
    if not pairs:
        return None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a == "hit" for a, _ in pairs) / n
    pb = sum(b == "hit" for _, b in pairs) / n
    pe_k = pa * pb + (1 - pa) * (1 - pb)
    kappa = (po - pe_k) / (1 - pe_k) if pe_k < 1 else float("nan")
    pi = (pa + pb) / 2
    pe_g = 2 * pi * (1 - pi)
    ac1 = (po - pe_g) / (1 - pe_g) if pe_g < 1 else float("nan")
    return {"n": n, "agreement": po, "kappa": kappa, "ac1": ac1}


def clustered_ci(rows, stat, reps=2000, seed=20261028):
    by = defaultdict(list)
    for r in rows:
        by[r["building"]].append((r["a"], r["b"]))
    buildings = sorted(by)
    if len(buildings) < 3:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        sample = [p for b in (rng.choice(buildings) for _ in buildings) for p in by[b]]
        v = agreement(sample)[stat]
        if v == v:
            vals.append(v)
    vals.sort()
    return (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]) if vals else None


def category(cell):
    """Suggested disagreement category (protocol 1.6); a human makes the final call."""
    flags, reason, blocker = cell["flags"], cell["reason"], cell.get("blocker") or ""
    if "edge ambiguous" in flags:
        return "point ambiguity"
    if any(c.startswith(("sealed clear glazing", "annotated slats")) for c in cell["crossed"]) or \
            blocker in rc.GLAZING_UNKNOWN or blocker in rc.THIN or "sealed closure" in reason:
        return "thin or transparent element"
    if "back-facing" in flags or "grazing" in flags or blocker in rc.FURNITURE:
        return "convention"
    if cell["raycast"] == "hit" or "near blocker" in flags or "crosses a mesh hole before the blocker" in flags \
            or blocker in ("unlabeled", "void", "misc", "objects"):
        return "mesh artifact"
    return "unexplained (review)"


# ── verification sheets ───────────────────────────────────────────────────────
def draw_ray(img, frame, start, u, end_t, label, font, marker_xy):
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    w, h = img.size
    pts = []
    for t in np.linspace(0.0, end_t, 160):
        q = rc.project(start + t * u, frame)
        pts.append(None if q is None else (q[0] * w, q[1] * h))
    color = {"hit": (40, 200, 60), "not_hit": (230, 40, 40), "indeterminate": (255, 170, 0)}[label]
    for a, b in zip(pts, pts[1:]):
        if a and b and -w < a[0] < 2 * w and -h < a[1] < 2 * h:
            draw.line([a, b], fill=color, width=5)
    if pts[-1] and label != "hit":
        x, y = pts[-1]
        draw.ellipse([x - 10, y - 10, x + 10, y + 10], outline=color, width=4)
    if marker_xy:
        x, y = marker_xy[0] * w, marker_xy[1] * h
        draw.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(255, 0, 0), outline=(255, 255, 255), width=3)
    return img


def visible_length(frame, start, u, end_t):
    n = 0
    for t in np.linspace(0.0, end_t, 60):
        q = rc.project(start + t * u, frame)
        n += q is not None and 0 <= q[0] <= 1 and 0 <= q[1] <= 1
    return n


def sheet(path, site_ep, marker, mp, u, outcome, cells_text, font_path):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(font_path, 22)
    start = mp["point"] + rc.OFFSET * mp["normal"]
    end_t = outcome.t if outcome.t is not None else 6.0
    frames = {f["id"]: f for f in site_ep["frames"]}
    anchor = frames[marker["anchor_frame"]]
    best = max((f for f in site_ep["frames"] if f["id"] != anchor["id"]),
               key=lambda f: visible_length(f, start, u, end_t))
    panels = []
    for f in (anchor, best):
        img = Image.open(SITE / f["image"]).convert("RGB")
        xy = rc.project(mp["point"], f)
        draw_ray(img, f, start, u, end_t, outcome.label, font, xy)
        ImageDraw.Draw(img).text((12, 10), f"{f['id']} ({f['side']})", fill=(255, 255, 0), font=font)
        panels.append(img.resize((640, 512)))
    canvas = Image.new("RGB", (1280, 512 + 34 * (len(cells_text) + 1)), (20, 20, 20))
    canvas.paste(panels[0], (0, 0))
    canvas.paste(panels[1], (640, 0))
    draw = ImageDraw.Draw(canvas)
    y = 518
    for line in cells_text:
        draw.text((12, y), line, fill=(235, 235, 235), font=font)
        y += 34
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path, quality=88)


# ── main ──────────────────────────────────────────────────────────────────────
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=str(REPO / "not_released" / "stage2_walks_second_pass"))
    ap.add_argument("--export", default=str(EXPORT))
    ap.add_argument("--d2", default=str(D2))
    ap.add_argument("--annotator2", default="", help="optional JSONL: item_id, marker, channel, label")
    ap.add_argument("--episodes", default="", help="comma-separated (default: every episode with A items)")
    ap.add_argument("--inclined", type=float, default=0.0, help="also label a ray rising at this angle (degrees)")
    ap.add_argument("--sheets", type=int, default=40, help="verification sheets (all disagreements first)")
    ap.add_argument("--d2-converging", action="store_true",
                    help="diagnostic: also label d2 as rays converging on the opening centre (direction 'd2c'), "
                         "the reading of the site's text without the parallel-ray sentence")
    ap.add_argument("--omni", type=int, default=0,
                    help="diagnostic: also label sideways as 'hit if ANY low-angle ray from outdoors reaches "
                         "the point' (indoor points: through the OPENING), the annotator's stated reading of sideways "
                         "weather; N azimuths x --omni-elev elevations, written as direction 'omni'")
    ap.add_argument("--omni-elev", default="0,15,30", help="elevations in degrees for --omni")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    ds = dataset_mod.load(args.dataset)
    export = json.loads(Path(args.export).read_text())
    records = {e["episode_id"]: e for e in export["episodes"]}
    layouts = {e["episode_id"]: e for e in export["tasks"]["layout"]["episodes"]}
    site = {e["id"]: e for e in json.loads((SITE / "dataset.json").read_text())["episodes"]}
    obbs = json.loads((SITE / "boundary-measurements.json").read_text())["episodes"]
    d2rows = {r["episode_id"]: r for r in json.loads(Path(args.d2).read_text())["episodes"]}
    a_items = [i for i in ds["items"] if i["family"] == "A_exposure"]
    episodes = sorted({i["episode_id"] for i in a_items})
    if args.episodes:
        episodes = [e for e in episodes if e in set(args.episodes.split(","))]
    second = defaultdict(dict)
    if args.annotator2:
        for line in Path(args.annotator2).read_text().splitlines():
            r = json.loads(line)
            second[(r["item_id"], r["marker"])][r["channel"]] = r["label"]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cells, markers, sheet_jobs = [], [], []
    by_scan = defaultdict(list)
    for eid in episodes:
        by_scan[site[eid]["scan_id"]].append(eid)
    for scan, eids in sorted(by_scan.items()):
        xyz, tris, face_object = rc.read_house_mesh(scan)
        geometry = json.loads((SITE / "data" / "geometry" / f"{scan}.json").read_text())
        names = {int(k): v.get("mpcat40_name", "unlabeled") for k, v in geometry["objects"].items()}
        all_holes = rc.find_holes(xyz, tris, face_object=face_object)
        npz = np.load(SITE / "data" / "geometry" / f"{scan}.npz")
        npz_index = {str(n): i for i, n in enumerate(npz["image_names"])}
        base_scene = None
        print(f"{scan}: {len(tris)} triangles, {len(all_holes.centers)} hole loops; episodes {len(eids)}", flush=True)
        for eid in eids:
            sep, lay, rec = site[eid], layouts[eid], records[eid]
            boundary = int(sep["boundary_object_id"])
            obb = obbs[eid]["native_obb"]
            rect, ratio = rc.opening_rect(obb)
            box = rc.Box(np.asarray(obb["center_m"], dtype=float), np.asarray(obb["axes_world"], dtype=float),
                         np.asarray(obb["radii_m"], dtype=float))
            artifacts = frozenset(int(k) for k, v in geometry["objects"].items() if v.get("raw_category") == "remove")
            scene = rc.Scene(xyz, tris, face_object, names, all_holes.without(box), object_boxes(geometry, boundary),
                             artifacts=artifacts) if base_scene is None else base_scene
            if base_scene is not None:
                scene.holes, scene.openings = all_holes.without(box), object_boxes(geometry, boundary)
            base_scene = scene
            ep = rc.Episode(boundary, rect, closure_sun(rec["answers"]["boundary"]),
                            opening_reliable=ratio is not None and ratio <= THIN_RATIO)
            d2row = d2rows.get(eid)
            travel = np.asarray(d2row["proposed_d2_travel"], dtype=float) if d2row else None
            directions = {"d1": np.array([0.0, 0.0, 1.0])}
            if travel is not None:
                travel = travel / np.linalg.norm(travel)
                directions["d2"] = -travel
                if args.inclined:
                    a = math.radians(args.inclined)
                    v = -travel * math.cos(a) + np.array([0.0, 0.0, 1.0]) * math.sin(a)
                    directions[f"i{int(args.inclined)}"] = v / np.linalg.norm(v)
            frames = {f["id"]: f for f in sep["frames"]}
            proposed = {m["id"]: m for m in sep["proposed_markers"]}
            # d2 sign check: indoor markers must lie downstream of the opening along the travel direction,
            # exterior markers upstream (markers within 30 cm of the opening plane carry no information)
            d2_suspect = False
            if travel is not None:
                votes = []
                for pm in sep["proposed_markers"]:
                    if pm.get("world_point") is None:
                        continue
                    sd = float((np.asarray(pm["world_point"]) - rect.center) @ travel)
                    if abs(sd) >= 0.3:
                        votes.append((sd > 0) == (pm["side"] == "indoor"))
                d2_suspect = bool(votes) and sum(votes) <= len(votes) / 2
                d2_votes = f"{sum(votes)}/{len(votes)}"
            number_of = {mid: m["number"] for mid, m in ds["episodes"][eid]["markers"].items()}
            ep_items = [i for i in a_items if i["episode_id"] == eid]
            for m in lay["markers"]:
                mid = m["id"]
                frame = frames[m["anchor_frame"]]
                mp = marker_point(scene, frame, m, boundary)
                surface = rec["answers"]["surfaces"].get(mid) or {}
                check = {"episode_id": eid, "marker_id": mid, "number": number_of.get(mid), "side": m["side"],
                         "anchor_frame": m["anchor_frame"], "object_id": m.get("object_id"),
                         "object": names.get(m.get("object_id"), "unlabeled")}
                if mp:
                    check.update(point=[round(float(v), 4) for v in mp["point"]],
                                 normal=[round(float(v), 4) for v in mp["normal"]], note=mp["note"],
                                 occluded_by=mp["occluded_by"], object_match=mp["object"] == m.get("object_id"))
                    pm = proposed.get(mid)
                    if pm and pm["anchor_frame"] == m["anchor_frame"] and pm.get("world_point"):
                        check["distance_to_site_point_m"] = round(float(np.linalg.norm(np.asarray(pm["world_point"]) - mp["point"])), 4)
                    idx = npz_index.get(frame["source_image"])
                    if idx is not None:
                        px, py = min(int(m["x"] * 160), 159), min(int(m["y"] * 128), 127)
                        check["npz_instance_matches"] = int(npz["instance_ids"][idx, py, px]) == m.get("object_id")
                        depth = float(npz["depths"][idx, py, px])
                        if depth == depth:
                            cam_z = -(np.linalg.inv(np.asarray(frame["camera_to_world"], dtype=float)) @ np.append(mp["point"], 1.0))[2]
                            check["npz_depth_residual_m"] = round(float(cam_z - depth), 4)
                markers.append(check)
                slats = surface.get("shelter") == "slats_lattice"
                marker_dirs = dict(directions)
                if args.d2_converging and mp is not None:
                    v = rect.center - mp["point"] if m["side"] == "indoor" else mp["point"] - rect.center
                    v[2] = 0.0
                    if np.linalg.norm(v) > 1e-6:
                        marker_dirs["d2c"] = v / np.linalg.norm(v)  # toward the source: through the opening / away from it
                if args.omni and mp is not None:
                    marker_dirs["omni"] = None
                for dname, u in marker_dirs.items():
                    results = {}
                    for condition in ("open", "sealed"):
                        for channel in ("sun", "rain"):
                            if mp is None:
                                o, flags = rc.Outcome("indeterminate", "no 3D point for the marker"), []
                            elif dname == "omni":
                                o, flags = omni_label(scene, ep, mp, m["side"], args.omni, args.omni_elev, condition=condition,
                                                      channel=channel, slats_overhead=slats,
                                                      clear_glass=surface.get("hierarchy_id") in rc.CLEAR_GLASS)
                            elif d2_suspect and dname != "d1":
                                o, flags = rc.Outcome("indeterminate", f"d2 direction suspect: only {d2_votes} markers "
                                                      "on the expected side of the opening"), []
                            elif m.get("object_id") == boundary:
                                o, flags = rc.Outcome("indeterminate", "marker on the boundary closure"), []
                            else:
                                o, flags = rc.label_cell(scene, ep, mp["point"], mp["normal"], u, condition=condition,
                                                         channel=channel, side=m["side"], slats_overhead=slats,
                                                         clear_glass=surface.get("hierarchy_id") in rc.CLEAR_GLASS)
                            results[(condition, channel)] = (o, flags)
                    for item in ep_items:
                        variant = dname.startswith("i") or dname in ("d2c", "omni")
                        if item["direction"] != dname and not (variant and item["direction"] == "d2"):
                            continue
                        answer = ds["answers"][item["item_id"]]
                        key = f"marker_{number_of[mid]}"
                        if key not in answer["gold"]:
                            continue
                        pending = set(answer["tags"].get("pending") or [])
                        for channel in ("sun", "rain"):
                            o, flags = results[(item["condition"], channel)]
                            gold = answer["gold"][key][channel]
                            scored = bool(answer["eligible"][key][channel]) and f"{key}.{channel}" not in pending \
                                and gold in ("hit", "not_hit")
                            cell = {"item_id": item["item_id"], "episode_id": eid, "building": building_of(eid),
                                    "marker": number_of[mid], "marker_id": mid, "side": m["side"],
                                    "object": surface.get("object_name"), "entry": surface.get("hierarchy_id"),
                                    "shelter": surface.get("shelter"), "direction": dname, "condition": item["condition"],
                                    "channel": channel, "raycast": o.label, "reason": o.reason, "blocker": o.blocker,
                                    "distance_m": None if o.t is None else round(o.t, 3), "flags": flags,
                                    "crossed": o.crossed, "annotator1": gold, "scored": scored and not variant,
                                    "variant": variant,
                                    "annotator2": second.get((item["item_id"], key), {}).get(channel),
                                    "d2_status": d2row["status"] if d2row else None,
                                    "d2_flags": (d2row["flags"] if d2row else ["no d2 vector"])
                                                + ([f"sign suspect ({d2_votes} markers on the expected side)"] if d2_suspect else []),
                                    "closure_sun": ep.closure_sun, "opening_reliable": ep.opening_reliable}
                            if scored and o.label != "indeterminate":
                                cell["agree1"] = o.label == gold
                                if not cell["agree1"]:
                                    cell["category"] = category(cell)
                            cells.append(cell)
                    if mp is not None and dname in ("d1", "d2"):
                        sheet_jobs.append((eid, m, mp, dname, u, results))

    (out / "cells.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cells))
    (out / "markers.jsonl").write_text("".join(json.dumps(m) + "\n" for m in markers))

    # ── summary ──
    main_cells = [c for c in cells if not c["variant"]]
    scored = [c for c in main_cells if c["scored"]]
    det = [c for c in scored if c["raycast"] != "indeterminate"]
    pct = lambda a, b: f"{100 * a / b:.1f}%" if b else "—"

    def stats_row(name, rows):
        pairs = [{"building": c["building"], "a": c["annotator1"], "b": c["raycast"]} for c in rows]
        s = agreement([(p["a"], p["b"]) for p in pairs])
        if not s:
            return f"| {name} | 0 | — | — | — |"
        ci = {k: clustered_ci(pairs, k) for k in ("agreement", "kappa", "ac1")}
        f = lambda k: f"{s[k]:.2f}" + (f" [{ci[k][0]:.2f}, {ci[k][1]:.2f}]" if ci[k] else "")
        return f"| {name} | {s['n']} | {f('agreement')} | {f('kappa')} | {f('ac1')} |"

    mk = markers
    L = ["# Raycast labels for Level 2 exposure (A) cells", "",
         f"Dataset `{Path(args.dataset).name}`, {len(episodes)} episodes, d2 from `{Path(args.d2).parent.name}` "
         "(proposed, not yet verified by the annotator). A geometric cross-check, never a reference. Rules: "
         "`blockmind/level2/raycast.py`.", "",
         "## Marker points", "",
         f"- {len(mk)} markers; 3D point found for {sum('point' in m for m in mk)}; on the annotated object for "
         f"{sum(bool(m.get('object_match')) for m in mk)}; seen through another element for "
         f"{sum(bool(m.get('occluded_by')) for m in mk)} (glass or open closure in front)",
         f"- distance to the site's stored point: median "
         f"{np.median([m['distance_to_site_point_m'] for m in mk if 'distance_to_site_point_m' in m]):.4f} m, max "
         f"{max([m['distance_to_site_point_m'] for m in mk if 'distance_to_site_point_m' in m] or [0]):.4f} m "
         f"({sum('distance_to_site_point_m' in m for m in mk)} markers with a stored point)",
         f"- the site's object-ID map at the marker pixel matches the annotated object: "
         f"{sum(bool(m.get('npz_instance_matches')) for m in mk)}/{sum('npz_instance_matches' in m for m in mk)}; "
         f"depth residual median {np.median([abs(m['npz_depth_residual_m']) for m in mk if 'npz_depth_residual_m' in m]):.3f} m", "",
         "## Labels", "",
         f"All A cells: {len(main_cells)} ({Counter(c['raycast'] for c in main_cells)}). Scored by annotator 1 "
         f"(eligible, not pending, hit/not_hit): {len(scored)}; raycast determinate on {len(det)} ({pct(len(det), len(scored))}).", "",
         "| indeterminate reason | cells |", "|---|---|"]
    for reason, n in Counter(c["reason"] for c in main_cells if c["raycast"] == "indeterminate").most_common():
        L.append(f"| {reason} | {n} |")
    L += ["", "## Agreement with annotator 1 (determinate cells; building-clustered 95% intervals)", "",
          "| cells | n | agreement | Cohen's kappa | Gwet's AC1 |", "|---|---|---|---|---|", stats_row("all", det)]
    for d in ("d1", "d2"):
        for side in ("indoor", "exterior"):
            L.append(stats_row(f"{d} x {side}", [c for c in det if c["direction"] == d and c["side"] == side]))
    for ch in ("sun", "rain"):
        L.append(stats_row(f"channel {ch}", [c for c in det if c["channel"] == ch]))
    for cond in ("open", "sealed"):
        L.append(stats_row(f"condition {cond}", [c for c in det if c["condition"] == cond]))
    conf = Counter((c["annotator1"], c["raycast"]) for c in det)
    L += ["", "Confusion (annotator 1 / raycast): " + ", ".join(f"{a}/{b}: {n}" for (a, b), n in sorted(conf.items())), ""]
    rule_wrong = [c for c in det if (c["side"] == "indoor") == (c["annotator1"] == "hit")]
    L += [f"All-agree subset (annotator 1 = raycast): {sum(c['agree1'] for c in det)} cells, of which "
          f"{sum(c['agree1'] for c in rule_wrong)} are rule-wrong (the headline cells). With annotator 2 the "
          "subset also requires annotator 2's agreement.", ""]
    dis = [c for c in det if not c["agree1"]]
    L += ["## Disagreements (suggested categories; final categories are a human call)", "",
          "| category | cells |", "|---|---|"]
    for cat, n in Counter(c["category"] for c in dis).most_common():
        L.append(f"| {cat} | {n} |")
    L += ["", "| episode | marker | side | object / entry | dir | condition.channel | annotator 1 | raycast | reason | flags | category |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in sorted(dis, key=lambda c: (c["episode_id"], c["marker"], c["direction"], c["condition"], c["channel"])):
        L.append(f"| {c['episode_id'][:9]} | {c['marker']} ({c['marker_id']}) | {c['side']} | {c['object']} / {c['entry']} | "
                 f"{c['direction']} | {c['condition']}.{c['channel']} | {c['annotator1']} | {c['raycast']} | {c['reason']} | "
                 f"{', '.join(c['flags']) or '—'} | {c['category']} |")
    # d2 reading and d2 vector diagnostics (annotator 1 vs raycast on the same scored d2 cells)
    def variant_rows(name):
        return [c for c in cells if c["direction"] == name and "agree1" in c]
    L += ["## Sideways (d2) diagnostics", "",
          "| d2 cells | n | agreement with annotator 1 |", "|---|---|---|"]
    d2_main = [c for c in det if c["direction"] == "d2"]
    for label_, rows in [("proposed door normal, parallel rays (frozen candidate)", d2_main),
                         ("  scenes whose proposed d2 matches the camera path (no flags)", [c for c in d2_main if not c["d2_flags"]]),
                         ("  scenes with a flagged d2", [c for c in d2_main if c["d2_flags"]]),
                         ("  horizontal surfaces (grazing)", [c for c in d2_main if "grazing" in c["flags"]]),
                         ("  other surfaces", [c for c in d2_main if "grazing" not in c["flags"]])] + \
            ([("converging on the opening centre (diagnostic)", variant_rows("d2c"))] if args.d2_converging else []) + \
            ([("any low-angle outdoor direction (omni diagnostic)", variant_rows("omni")),
              ("  omni x indoor", [c for c in variant_rows("omni") if c["side"] == "indoor"]),
              ("  omni x exterior", [c for c in variant_rows("omni") if c["side"] == "exterior"])] if args.omni else []) + \
            ([(f"inclined {args.inclined:.0f} degrees (diagnostic, vs the d2 label)", variant_rows(f"i{int(args.inclined)}"))]
             if args.inclined else []):
        n_ = len(rows)
        L.append(f"| {label_} | {n_} | {pct(sum(c['agree1'] for c in rows), n_)} |")
    L.append("")
    if args.inclined:
        inc = [c for c in cells if c["direction"].startswith("i")]
        L += ["", f"## Inclined {args.inclined:.0f}-degree ray (exploratory; labels need the 20% human spot-check)", "",
              f"{len(inc) // 2} marker x condition rows per channel; {Counter(c['raycast'] for c in inc)}."]
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))

    # ── verification sheets: every marker/direction with a disagreement first, then a random sample ──
    if args.sheets:
        dis_keys = {(c["episode_id"], c["marker_id"], c["direction"]) for c in dis}
        rng = random.Random(7)
        jobs = [j for j in sheet_jobs if (j[0], j[1]["id"], j[3]) in dis_keys]
        rest = [j for j in sheet_jobs if (j[0], j[1]["id"], j[3]) not in dis_keys]
        rng.shuffle(rest)
        jobs = (jobs + rest)[: args.sheets]
        gold = defaultdict(dict)
        for c in main_cells:
            gold[(c["episode_id"], c["marker_id"], c["direction"])][(c["condition"], c["channel"])] = c["annotator1"]
        for eid, m, mp, dname, u, results in jobs:
            o_main = results[("open", "sun")][0]
            text = [f"{eid}  marker {m['id']} ({m['side']}, {names_for(eid, m, site)})  {dname}  "
                    f"[{'DISAGREEMENT' if (eid, m['id'], dname) in dis_keys else 'sample'}]"]
            for (cond, ch), (o, flags) in results.items():
                g = gold[(eid, m["id"], dname)].get((cond, ch), "—")
                text.append(f"{cond:6s} {ch:4s}: raycast {o.label:13s} annotator {str(g):16s} {o.reason}"
                            + (f" @ {o.t:.2f} m" if o.t is not None else "") + (f"  [{', '.join(flags)}]" if flags else ""))
            sheet(out / "sheets" / f"{eid[:9]}_{m['id']}_{dname}.jpg", site[eid], m, mp, u, o_main, text, FONT)
        print(f"{len(jobs)} verification sheets in {out / 'sheets'}")


def omni_label(scene, ep, mp, side, n_az, elevations, *, condition, channel, slats_overhead, clear_glass):
    """Diagnostic 'omni' sideways label: hit if any low-angle ray from outdoors reaches the point.

    Rays leave the point toward every azimuth at each elevation; trace() already requires an indoor ray to
    leave through the OPENING, so an indoor hit means weather can enter through the opening at some angle.
    hit if any ray hits; not_hit if every ray is not_hit; else indeterminate."""
    labels, first_hit, n_ind = Counter(), None, 0
    for elev in (float(e) for e in str(elevations).split(",")):
        ce, se = math.cos(math.radians(elev)), math.sin(math.radians(elev))
        for k in range(n_az):
            az = 2 * math.pi * k / n_az
            u = np.array([ce * math.cos(az), ce * math.sin(az), se])
            o, _ = rc.label_cell(scene, ep, mp["point"], mp["normal"], u, condition=condition, channel=channel,
                                 side=side, slats_overhead=slats_overhead, clear_glass=clear_glass, jitter=0, n_jitter=0)
            labels[o.label] += 1
            if o.label == "hit" and first_hit is None:
                first_hit = (o, round(math.degrees(az)), elev)
    total = sum(labels.values())
    if first_hit:
        o, az, elev = first_hit
        return rc.Outcome("hit", f"reached from azimuth {az} deg, elevation {elev:.0f} deg ({labels['hit']}/{total} rays): {o.reason}",
                          o.t, o.blocker, o.crossed), [f"omni {labels['hit']}/{total} rays hit"]
    if labels["indeterminate"] == 0:
        return rc.Outcome("not_hit", f"no low-angle ray from outdoors reaches the point ({total} rays)"), ["omni 0 rays hit"]
    return rc.Outcome("indeterminate", f"no ray hits; {labels['indeterminate']}/{total} rays indeterminate"), ["omni indeterminate"]


def names_for(eid, marker, site):
    return f"object {marker.get('object_id')}"


if __name__ == "__main__":
    main()
