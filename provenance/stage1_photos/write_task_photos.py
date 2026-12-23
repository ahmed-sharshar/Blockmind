#!/usr/bin/env python3
"""
Build annotation tasks for the static labelling site.

For each chosen frame this writes three files into <out>/data/<task_id>/:

    image.jpg   the frame the annotator sees, resized for the browser
    seg.png     a lookup image, NOT shown to the annotator:
                  R = mpcat40 class index (0-41)
                  G,B = segment id, low and high byte
                The page reads a pixel from this on every click, so the class
                and object under the cursor are known exactly rather than
                guessed from a polygon.
    meta.json   per-frame facts: which classes are present, how big each
                segment is, and the valid material set for each class

plus <out>/tasks.json listing every task, and <out>/catalogue.json holding the
material list and the controlled vocabularies.

Frames are filtered for segment richness — a frame that is 95% one wall wastes
an annotator's time, and one sampled frame had only 3 segments over 5000px.

    python scripts/make_annotation_task.py --n_scenes 1 --images_per_scene 1
    python scripts/make_annotation_task.py --n_scenes 90 --images_per_scene 3 \
        --min_segments 6 --out annotation
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from blockmind import config, hierarchy                      # noqa: E402
from blockmind.label_projector import LabelProjector          # noqa: E402
from blockmind.scene_loader import SceneLoader, INVALID_LABEL  # noqa: E402

# Classes that carry no useful material question.
SKIP_CLASSES = set(config.EXCLUDED_MPCAT40)

# ── controlled vocabularies ────────────────────────────────────────────────────
# Everything the annotator picks comes from here, so the output needs no text
# normalisation later. Order is the order shown in the dropdown.

VOCAB: Dict[str, List[Dict[str, str]]] = {
    "finish": [
        {"v": "raw",        "l": "Raw / unfinished",      "h": "bare material, no coating"},
        {"v": "painted",    "l": "Painted",               "h": "opaque paint film"},
        {"v": "sealed",     "l": "Sealed / varnished / lacquered", "h": "clear protective coat, grain still visible"},
        {"v": "glazed",     "l": "Glazed / vitrified",    "h": "fired ceramic glaze"},
        {"v": "polished",   "l": "Polished",              "h": "mechanically polished stone or metal"},
        {"v": "clad",       "l": "Clad / laminated / veneered", "h": "a thin different material bonded on top"},
        {"v": "unclear",    "l": "Cannot tell",           "h": ""},
    ],
    "reflectance": [
        {"v": "matte",      "l": "Matte",      "h": "no sheen at any angle, flat and diffuse"},
        {"v": "semi-gloss", "l": "Semi-gloss", "h": "slight sheen, faint highlights, no mirror effect"},
        {"v": "gloss",      "l": "Gloss",      "h": "clear specular highlights, reflections visible"},
        {"v": "unclear",    "l": "Cannot tell", "h": ""},
    ],
    "porosity": [
        {"v": "porous",      "l": "Porous",      "h": "would absorb a spilled liquid"},
        {"v": "semi-porous", "l": "Semi-porous", "h": "would absorb slowly or only at edges"},
        {"v": "non-porous",  "l": "Non-porous",  "h": "liquid would sit on top"},
        {"v": "unclear",     "l": "Cannot tell", "h": ""},
    ],
    "confidence": [
        {"v": "certain",  "l": "Certain",  "h": "I would defend this"},
        {"v": "probable", "l": "Probable", "h": "most likely, some doubt"},
        {"v": "guess",    "l": "Guess",    "h": "flag it — will be excluded from scoring"},
    ],
    "visibility": [
        {"v": "clear",     "l": "Clear",           "h": ""},
        {"v": "occluded",  "l": "Partly occluded", "h": ""},
        {"v": "blurred",   "l": "Blurred",         "h": ""},
        {"v": "blown",     "l": "Over-exposed",    "h": ""},
        {"v": "dark",      "l": "Deep shadow",     "h": ""},
    ],
    "lighting": [
        {"v": "diffuse",    "l": "Diffuse / ambient", "h": ""},
        {"v": "direct",     "l": "Direct sunlight",   "h": ""},
        {"v": "shadow",     "l": "In shadow",         "h": ""},
        {"v": "artificial", "l": "Artificial light",  "h": ""},
        {"v": "mixed",      "l": "Mixed",             "h": ""},
    ],
    "specular": [
        {"v": "no",  "l": "No visible highlight", "h": ""},
        {"v": "yes", "l": "Highlight visible",    "h": ""},
    ],
    "condition": [
        {"v": "dry",     "l": "Dry / clean", "h": ""},
        {"v": "wet",     "l": "Wet",         "h": ""},
        {"v": "stained", "l": "Stained / soiled", "h": ""},
    ],
    "wear": [
        {"v": "new",     "l": "New / good",  "h": ""},
        {"v": "worn",    "l": "Worn",        "h": ""},
        {"v": "damaged", "l": "Damaged",     "h": ""},
    ],
}

#: Fields whose default is safe to leave untouched, so the annotator only edits
#: what differs. Keeping this list short is what makes the task fast.
DEFAULTS = {
    "confidence": "certain", "visibility": "clear", "lighting": "diffuse",
    "specular": "no", "condition": "dry", "wear": "new",
}

#: Coarse families for the material picker. The hierarchy's own `parent` field
#: is too fine to group by — 60-odd families, most with a single member — so a
#: wall's 57 candidates would still arrive as 57 near-identical groups.
#: Order matters: first match wins.
FAMILY_RULES = [
    ("Wood & timber",      r"wood|timber|bamboo|plywood|mdf|glulam|clt|cork|oak|pine|maple|teak|merbau|ipe|decking"),
    ("Stone",              r"stone|granite|marble|limestone|slate|flagstone|basalt|laterite|coral"),
    ("Concrete",           r"concrete|terrazzo|aac_|cementitious"),
    ("Brick & masonry",    r"brick|adobe|mudbrick|qingzhuan|masonry|block"),
    ("Ceramic & tile",     r"ceramic|tile|zellige|kawara|porcelain"),
    ("Glass & mirror",     r"glass|mirror"),
    ("Metal",              r"metal|steel|aluminum|aluminium|copper|zinc|galvanized"),
    ("Plaster, paint & render", r"plaster|paint|stucco|render|tadelakt|lime|eifs|gypsum|juss"),
    ("Earth & vernacular", r"earth|rammed|cob|hempcrete|straw|thatch|palm|soil|turf|grass"),
    ("Insulation & board", r"insulation|mineral_wool|fiber_cement|fibre|board|panel"),
    ("Floor & textile",    r"carpet|fabric|linoleum|vinyl|rubber|tatami|shoji|upholstery"),
]

#: A finish that is implied by the material NAME ITSELF, and only then.
#: Pre-selecting turns "choose one of seven" into "confirm this", which is most
#: of the speed — but a wrong suggestion is worse than none, because a default
#: gets accepted. So these fire only where the key literally states the finish:
#: paint_matte is painted, ceramic_tile_glazed is glazed. Everything else,
#: including glass (the vocab's "glazed" means fired ceramic glaze, not window
#: glazing) and concrete (painted_concrete_exterior exists), is left blank for
#: the annotator to judge from the photo.
#: Order matters — painted_concrete_exterior must match "painted", not "raw".
FINISH_HINT = [
    (r"^paint_|painted_",   "painted"),
    (r"unglazed",           "raw"),
    (r"_glazed|glazed_",    "glazed"),
    (r"polished_|_polished","polished"),
]


def family_of(key: str) -> str:
    import re as _re
    for name, pat in FAMILY_RULES:
        if _re.search(pat, key, _re.I):
            return name
    return "Other"


def finish_hint_for(key: str) -> str:
    import re as _re
    for pat, fin in FINISH_HINT:
        if _re.search(pat, key, _re.I):
            return fin
    return ""


def _one_frame(job: Dict[str, Any]) -> Dict[str, Any]:
    """Render one frame's assets. Top level so ProcessPoolExecutor can pickle it."""
    scan_id, img_name = job["scan_id"], job["image_id"]
    try:
        loader = SceneLoader(job["scans_root"])
        proj = LabelProjector(loader)
        poses = loader.load_camera_poses(scan_id)
        paths = loader.scene_paths(scan_id)
        mp = proj.project_mpcat40_to_image(scan_id, img_name)
        seg = proj.project_labels_to_image(scan_id, img_name)
    except Exception as exc:                                   # noqa: BLE001
        return {"ok": False, "scan_id": scan_id, "image_id": img_name, "error": str(exc)}

    src = paths.scan_dir / poses.color_directory / img_name
    img = cv2.imread(str(src))
    if img is None:
        return {"ok": False, "scan_id": scan_id, "image_id": img_name,
                "error": "image unreadable"}

    h, w = img.shape[:2]
    # segment inventory, ignoring classes that carry no material question
    segs: Dict[int, Dict[str, Any]] = {}
    for sid in np.unique(seg):
        if sid < 0:
            continue
        m = seg == sid
        n = int(m.sum())
        if n < job["min_segment_px"]:
            continue
        classes, counts = np.unique(mp[m], return_counts=True)
        cls = int(classes[int(np.argmax(counts))])
        if cls in SKIP_CLASSES or cls == INVALID_LABEL:
            continue
        ys, xs = np.nonzero(m)
        # An interior point, not the centroid. A concave segment — an L-shaped
        # window frame, a doorway — has its centroid outside itself, and a
        # "representative point" that lands on a different surface would send an
        # annotator to the wrong object.
        k = len(ys) // 2
        segs[int(sid)] = {
            "segment_id": int(sid), "mpcat40": cls, "n_px": n,
            "point": [int(xs[k]), int(ys[k])],
            "centroid": [int(xs.mean()), int(ys.mean())],
            "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        }
    if len(segs) < job["min_segments"]:
        return {"ok": False, "scan_id": scan_id, "image_id": img_name,
                "error": f"only {len(segs)} usable segments"}

    task_id = f"{scan_id}__{Path(img_name).stem}"
    out_dir = Path(job["out"]) / "data" / task_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # colour image, resized for the browser
    scale = job["max_edge"] / max(h, w)
    disp = cv2.resize(img, (int(w * scale), int(h * scale)),
                      interpolation=cv2.INTER_AREA) if scale < 1.0 else img
    cv2.imwrite(str(out_dir / "image.jpg"), disp, [cv2.IMWRITE_JPEG_QUALITY, 88])
    dh, dw = disp.shape[:2]

    # lookup image at DISPLAY resolution so a click maps 1:1 with no rounding.
    # nearest-neighbour: these are labels, never interpolate them.
    mp_s = cv2.resize(mp.astype(np.int32), (dw, dh), interpolation=cv2.INTER_NEAREST)
    sg_s = cv2.resize(seg.astype(np.int32), (dw, dh), interpolation=cv2.INTER_NEAREST)
    lut = np.zeros((dh, dw, 3), dtype=np.uint8)
    lut[:, :, 2] = np.clip(np.where(mp_s < 0, 0, mp_s), 0, 255).astype(np.uint8)   # R
    sid_safe = np.where(sg_s < 0, 0, sg_s).astype(np.int32)
    lut[:, :, 1] = (sid_safe & 0xFF).astype(np.uint8)                              # G
    lut[:, :, 0] = ((sid_safe >> 8) & 0xFF).astype(np.uint8)                       # B
    cv2.imwrite(str(out_dir / "seg.png"), lut)     # PNG: lossless, labels intact

    meta = {
        "task_id": task_id, "scene_id": scan_id, "image_id": img_name,
        "display_size": [dw, dh], "original_size": [w, h],
        "scale": dw / w,
        "segments": sorted(segs.values(), key=lambda s: -s["n_px"]),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1))
    return {"ok": True, "task_id": task_id, "scene_id": scan_id,
            "image_id": img_name, "n_segments": len(segs),
            "classes": sorted({s["mpcat40"] for s in segs.values()})}


def main() -> int:
    ap = argparse.ArgumentParser(description="build annotation tasks")
    ap.add_argument("--out", default="annotation")
    ap.add_argument("--scans_root", default=str(config.SCANS_ROOT))
    ap.add_argument("--n_scenes", type=int, default=1)
    ap.add_argument("--images_per_scene", type=int, default=1)
    ap.add_argument("--scan_ids", default=None)
    ap.add_argument("--candidates_per_scene", type=int, default=8,
                    help="frames examined per scene before picking the richest")
    ap.add_argument("--min_segments", type=int, default=4,
                    help="reject frames with fewer usable segments")
    ap.add_argument("--min_segment_px", type=int, default=1500)
    ap.add_argument("--max_edge", type=int, default=1280)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max_images", type=int, default=None,
                    help="stop after this many frames (coverage-greedy order)")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    loader = SceneLoader(args.scans_root)
    lookup = hierarchy.load_lookup()
    mats = hierarchy.load_hierarchy(hierarchy.SPEC_V26.hierarchy_path)

    scans = ([s.strip() for s in args.scan_ids.split(",")] if args.scan_ids
             else sorted(random.Random(args.seed).sample(
                 loader.available_scans(),
                 min(args.n_scenes, len(loader.available_scans())))))

    jobs = []
    for s in scans:
        try:
            frames = loader.load_camera_poses(s).frames
        except Exception:
            continue
        step = max(1, len(frames) // args.candidates_per_scene)
        for fr in frames[::step][:args.candidates_per_scene]:
            jobs.append({"scan_id": s, "image_id": Path(fr.color_filename).name,
                         "scans_root": args.scans_root, "out": str(out),
                         "min_segments": args.min_segments,
                         "min_segment_px": args.min_segment_px,
                         "max_edge": args.max_edge})

    print(f"examining {len(jobs)} candidate frames from {len(scans)} scenes "
          f"(keeping the {args.images_per_scene} richest per scene)")
    for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "TBB_NUM_THREADS"):
        os.environ[v] = str(max(2, (os.cpu_count() or 8) // max(args.workers, 1)))

    kept: Dict[str, List[dict]] = {}
    ctx = multiprocessing.get_context("spawn")
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=ctx) as pool:
        futs = [pool.submit(_one_frame, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            if r.get("ok"):
                kept.setdefault(r["scene_id"], []).append(r)
            if i % 10 == 0:
                print(f"  ... {i}/{len(jobs)}")

    # -- select frames for CLASS COVERAGE, not raw segment count ────────────────
    # Taking the richest frames per scene biases hard toward big generic rooms,
    # which is how 190 images ended up covering the same walls, floors and
    # ceilings repeatedly while bathtub, fireplace and stool stayed at n<5.
    # Greedy set-cover instead: each round takes the frame whose classes are
    # currently the most under-represented, so rare surfaces get picked up
    # early and common ones stop earning credit once they are well covered.
    pool = [r for rs in kept.values() for r in rs]
    per_scene = {s: 0 for s in kept}
    seen = Counter()
    tasks: List[dict] = []
    budget = args.max_images if args.max_images else len(pool)

    def value(r):
        # 1/(1+n) so the first sighting of a class is worth far more than the
        # fiftieth, and a frame of nothing but wall/floor/ceiling scores low
        # once those are covered.
        return sum(1.0 / (1.0 + seen[c]) for c in r["classes"])

    while pool and len(tasks) < budget:
        pool.sort(key=lambda r: (-value(r), -r["n_segments"]))
        pick = None
        for r in pool:
            if per_scene[r["scene_id"]] < args.images_per_scene:
                pick = r
                break
        if pick is None:
            break
        pool.remove(pick)
        per_scene[pick["scene_id"]] += 1
        seen.update(pick["classes"])
        tasks.append(pick)

    tasks.sort(key=lambda r: (r["scene_id"], r["task_id"]))

    print(f"\nclass coverage across the {len(tasks)} selected frames:")
    names = {int(k): v for k, v in
             {str(i): lookup[i].get("mpcat40_name", str(i)) for i in lookup}.items()}
    rare = [(names.get(c, str(c)), n) for c, n in sorted(seen.items(), key=lambda kv: kv[1])]
    print("   rarest :", ", ".join(f"{n}x {c}" for c, n in rare[:8]))
    print("   richest:", ", ".join(f"{n}x {c}" for c, n in rare[-6:]))
    print(f"   {len(seen)} distinct surface classes represented")

    # Assets are written for every candidate that passes the filter, but only
    # the richest few per scene become tasks. Drop the rest: at 90 scenes x 8
    # candidates the orphans would outweigh the data set several times over.
    keep_ids = {t["task_id"] for t in tasks}
    dropped = 0
    for d in (out / "data").iterdir():
        if d.is_dir() and d.name not in keep_ids:
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
            dropped += 1
    if dropped:
        print(f"removed {dropped} unused candidate folders")

    (out / "tasks.json").write_text(json.dumps(
        {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
         "n_tasks": len(tasks), "tasks": tasks}, indent=1))

    class_names, valid_sets = {}, {}
    for idx, e in lookup.items():
        if idx in SKIP_CLASSES:
            continue
        class_names[str(idx)] = e.get("mpcat40_name", f"class {idx}")
        valid_sets[str(idx)] = e.get("valid_materials", [])
    material_meta = {
        k: {"family": family_of(k),
            "desc": (e.get("visual_descriptors") or "")[:210],
            "finish_hint": finish_hint_for(k)}
        for k, e in mats.items()
    }
    (out / "catalogue.json").write_text(json.dumps({
        "class_names": class_names, "valid_sets": valid_sets,
        "all_materials": sorted(mats), "material_meta": material_meta,
        "families": [f for f, _ in FAMILY_RULES] + ["Other"],
        "vocab": VOCAB, "defaults": DEFAULTS,
    }, indent=1))

    print(f"\n{len(tasks)} tasks written to {out}/ in {time.time()-t0:.0f}s")
    for t in tasks[:10]:
        print(f"   {t['task_id']}  ({t['n_segments']} segments, "
              f"{len(t['classes'])} classes)")
    print(f"\nserve with:  cd {out} && python -m http.server 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
