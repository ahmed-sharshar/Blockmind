"""Propose a frozen 3D sideways (d2) direction per Level 2 scene, for the annotator to verify.

d2 is defined in words: "from the exterior side horizontally toward the opening and into
the indoor room". The site only stored a camera-path vector (exterior f07 camera -> indoor
f06 camera), which can run along a balcony instead of through the door. This script
proposes the door normal instead: the horizontal axis with the smallest radius of the
door's Matterport bounding box, signed to point from the exterior cameras toward the
indoor ones. An open leaf can rotate that box, so a low thin/wide radius contrast is
flagged. Nothing is model-visible; a human verifies every scene.

Outputs: <out>/d2_directions_proposed.json and one verification image per scene: a
top-down plan (mesh slice at door height, door box, numbered camera positions, both
candidate arrows: green = door normal, orange = camera path) next to the reference frame.

    python provenance/stage2_walks/2_export/door_directions.py [--out DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

SITE = Path("data/annotation_tasks/stage2")
SCANS = Path("dataset/v1/scans")
PLAN_RADIUS = 7.0         # metres around the door shown in the plan
FONT = "data/fonts/DejaVuSans-Bold.ttf"
THIN_RATIO = 0.5          # thin radius / wide horizontal radius above this -> flag
ARROW_BACK, ARROW_FWD = 1.5, 1.0   # metres before and after the door centre


def project(point, frame):
    """World point -> normalized image (x, y), or None behind the camera (MP3D: -z forward, y up)."""
    c2w = np.asarray(frame["camera_to_world"], dtype=float)
    fx, fy, cx, cy, width, height = frame["intrinsics"]
    x, y, z = (np.linalg.inv(c2w) @ np.append(point, 1.0))[:3]
    if z > -0.05:
        return None
    return (fx * x / -z + cx) / width, (height - (fy * y / -z + cy)) / height


def door_normal(obb, indoor_mean, exterior_mean):
    axes, radii = np.asarray(obb["axes_world"], dtype=float), np.asarray(obb["radii_m"], dtype=float)
    horizontal = sorted((i for i in range(3) if abs(axes[i][2]) < 0.2), key=lambda i: radii[i])
    normal = axes[horizontal[0]].copy()
    normal[2] = 0
    normal /= np.linalg.norm(normal)
    if normal @ (indoor_mean - exterior_mean) < 0:
        normal = -normal
    ratio = radii[horizontal[0]] / radii[horizontal[1]] if len(horizontal) > 1 else None
    return normal, ratio


def plan_view(xyz, ep, obb, normal, camera, font, size=640):
    """Top-down slice of the mesh around the door with cameras and both candidate arrows."""
    centre = np.asarray(obb["center_m"], dtype=float)
    near = xyz[(np.abs(xyz[:, 0] - centre[0]) < PLAN_RADIUS) & (np.abs(xyz[:, 1] - centre[1]) < PLAN_RADIUS)
               & (np.abs(xyz[:, 2] - centre[2]) < 0.6)]
    scale = size / (2 * PLAN_RADIUS)
    to_px = lambda p: ((p[0] - centre[0]) * scale + size / 2, size / 2 - (p[1] - centre[1]) * scale)
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    for x, y in (to_px(p) for p in near[:: max(1, len(near) // 60000)]):
        draw.point((x, y), fill=(150, 150, 150))
    axes, radii = np.asarray(obb["axes_world"], dtype=float), np.asarray(obb["radii_m"], dtype=float)
    horizontal = [i for i in range(3) if abs(axes[i][2]) < 0.2]
    a, b = (axes[i][:2] * radii[i] for i in horizontal[:2])
    corners = [to_px(centre[:2] + sa * a + sb * b) for sa, sb in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    draw.polygon(corners, outline=(200, 0, 200), width=3)
    for f in ep["frames"]:
        x, y = to_px(np.asarray(f["camera_to_world"])[:3, 3])
        color = (30, 90, 220) if f["side"] == "indoor" else (220, 40, 40)
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=color)
        draw.text((x + 6, y - 8), str(f["index"]), fill=color, font=font)
    for vector, color in ((normal, (40, 180, 60)), (camera, (255, 150, 0))):
        start, end = to_px(centre[:2] - 2.5 * vector[:2]), to_px(centre[:2] + 1.5 * vector[:2])
        draw_arrow(draw, (1, 1), start, end, color, "", font)
    draw.text((8, size - 28), "plan view: blue = indoor cameras, red = exterior, magenta = door box", fill="black", font=font)
    return image


def draw_arrow(draw, size, start, end, color, label, font):
    if start is None or end is None:
        return False
    (x0, y0), (x1, y1) = [(p[0] * size[0], p[1] * size[1]) for p in (start, end)]
    draw.line((x0, y0, x1, y1), fill=color, width=6)
    angle = np.arctan2(y1 - y0, x1 - x0)
    for side in (-0.45, 0.45):
        draw.line((x1, y1, x1 - 28 * np.cos(angle + side), y1 - 28 * np.sin(angle + side)), fill=color, width=6)
    draw.text((x1 + 6, y1 + 4), label, fill=color, font=font, stroke_width=2, stroke_fill="black")
    return True


def read_ply(path):
    """Binary MP3D house_segmentations mesh: vertices, triangles, per-face segment id."""
    with open(path, "rb") as stream:
        header = []
        while True:
            line = stream.readline().decode("ascii").strip()
            header.append(line)
            if line == "end_header":
                break
        counts = {l.split()[1]: int(l.split()[2]) for l in header if l.startswith("element")}
        vertex = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("nx", "<f4"), ("ny", "<f4"), ("nz", "<f4"),
                           ("tx", "<f4"), ("ty", "<f4"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
        face = np.dtype([("n", "u1"), ("v", "<i4", 3), ("material_id", "<i4"), ("segment_id", "<i4"),
                         ("category_id", "<i4")])
        if "property float nx" not in header or "property int segment_id" not in header:
            raise ValueError(f"Unexpected PLY layout in {path}")
        vertices = np.frombuffer(stream.read(vertex.itemsize * counts["vertex"]), dtype=vertex)
        faces = np.frombuffer(stream.read(face.itemsize * counts["face"]), dtype=face)
    if not (faces["n"] == 3).all():
        raise ValueError("Non-triangle faces")
    xyz = np.stack([vertices["x"], vertices["y"], vertices["z"]], axis=1).astype(np.float32)
    return xyz, faces["v"].astype(np.uint32), faces["segment_id"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(REPO / "results" / "door_directions"))
    args = parser.parse_args(argv)

    site = json.loads((SITE / "dataset.json").read_text())
    obbs = json.loads((SITE / "boundary-measurements.json").read_text())["episodes"]
    prep = {d["episode_id"]: d for d in json.loads(
        (SITE / "data" / "provisional_collection_preparation.json").read_text())["direction_definitions"]}
    wanted = None
    out = Path(args.out)
    (out / "sheets").mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(FONT, 26)
    plan_font = ImageFont.truetype(FONT, 16)
    meshes = {}
    rows = []
    for ep in site["episodes"]:
        eid = ep["id"]
        if wanted is not None and eid not in wanted:
            continue
        frames = {f["id"]: f for f in ep["frames"]}
        indoor = np.mean([np.asarray(f["camera_to_world"])[:3, 3] for f in ep["frames"] if f["side"] == "indoor"], axis=0)
        exterior = np.mean([np.asarray(f["camera_to_world"])[:3, 3] for f in ep["frames"] if f["side"] == "exterior"], axis=0)
        obb = obbs[eid]["native_obb"]
        normal, ratio = door_normal(obb, indoor, exterior)
        camera = np.asarray(prep[eid]["d2_world_travel_direction"], dtype=float)
        camera /= np.linalg.norm(camera)
        angle = float(np.degrees(np.arccos(np.clip(normal @ camera, -1, 1))))
        flags = []
        if ratio is not None and ratio > THIN_RATIO:
            flags.append(f"door box not clearly thin (ratio {ratio:.2f}); an open leaf may rotate it")
        if angle > 20:
            flags.append(f"camera-path vector differs by {angle:.0f} degrees")
        centre = np.asarray(obb["center_m"], dtype=float)
        if ep["scan_id"] not in meshes:
            meshes.clear()                    # one building in memory at a time
            meshes[ep["scan_id"]] = read_ply(SCANS / ep["scan_id"] / "house_segmentations" / f"{ep['scan_id']}.ply")[0]
        panels = [plan_view(meshes[ep["scan_id"]], ep, obb, normal, camera, plan_font)]
        drawn_any = False
        for fid in [prep[eid]["reference_frame"]]:
            frame = frames[fid]
            image = Image.open(SITE / frame["image"]).convert("RGB")
            draw = ImageDraw.Draw(image)
            for vector, color, label in ((normal, (40, 220, 60), "door normal"), (camera, (255, 150, 0), "camera path")):
                drawn_any |= draw_arrow(draw, image.size, project(centre - ARROW_BACK * vector, frame),
                                        project(centre + ARROW_FWD * vector, frame), color, label, font)
            draw.text((10, 10), f"{fid}", fill="yellow", font=font, stroke_width=3, stroke_fill="black")
            panels.append(image.resize((800, 640)))
        sheet = Image.new("RGB", (sum(p.width for p in panels), 640 + 70), "white")
        x = 0
        for panel in panels:
            sheet.paste(panel, (x, 70))
            x += panel.width
        small = ImageFont.truetype(FONT, 18)
        ImageDraw.Draw(sheet).text((8, 6), f"{eid}  angle {angle:.0f} deg  " + ("; ".join(flags) or "ok"),
                                   fill="black", font=small)
        ImageDraw.Draw(sheet).text((8, 34), "Arrows point the way sideways sun/rain travels: exterior -> opening -> room. "
                                   "Green = proposed (door normal).", fill="black", font=small)
        sheet.save(out / "sheets" / f"{eid}.jpg", quality=85)
        rows.append({"episode_id": eid, "proposed_d2_travel": [round(float(v), 5) for v in normal],
                     "method": "Matterport door OBB horizontal thin axis, signed exterior->indoor cameras",
                     "camera_path_d2_travel": [round(float(v), 5) for v in camera],
                     "angle_to_camera_path_deg": round(angle, 1),
                     "thin_to_wide_radius_ratio": None if ratio is None else round(float(ratio), 3),
                     "flags": flags, "arrow_visible_in_sheet": drawn_any,
                     "status": "proposed, awaiting annotator verification", "verified_by": None})
    (out / "d2_directions_proposed.json").write_text(json.dumps(
        {"schema": "blockmind_l2_d2_directions_v1", "created": "2026-10-25", "episodes": rows}, indent=1) + "\n")
    flagged = [r for r in rows if r["flags"]]
    print(f"{len(rows)} scenes; {len(flagged)} flagged; sheets in {out / 'sheets'}")
    for r in rows:
        print(r["episode_id"], r["angle_to_camera_path_deg"], r["thin_to_wide_radius_ratio"], "; ".join(r["flags"]))


if __name__ == "__main__":
    main()
