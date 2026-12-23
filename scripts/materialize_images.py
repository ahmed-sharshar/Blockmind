#!/usr/bin/env python3
"""Rebuild every image the benchmark shows a model from the raw Matterport3D photos in dataset/.

The repository ships no Matterport photo and nothing drawn on one. This script recreates them, byte for byte, from the
official `undistorted_color_images` of the scans listed in data/images_manifest_stage{1,2}.jsonl (one row per image:
output path, recipe, raw source photo, parameters, expected sha256). Rows that build on another row's output (a marker
drawn on a site copy, a question image drawn on a frame) run after it.

  python scripts/materialize_images.py                   # everything (about 8,300 images, ~4 GB, a minute on 32 cores)
  python scripts/materialize_images.py --only stage1     # or stage2
  python scripts/materialize_images.py --verify          # check the images already on disk, write nothing

Each image is reported as byte-identical (expected), pixel-identical (same decoded pixels, different encoder output:
other Pillow / libjpeg-turbo / zlib builds) or different. The benchmark's own loaders check the byte hashes, so use the
pinned Pillow in requirements.txt. Exit status 1 if any image is different or a source photo is missing.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from materialize import stage1, stage2  # noqa: E402

MODULES = {"stage1": stage1, "stage2": stage2}


def load(only):
    rows = []
    for name, mod in MODULES.items():
        if only and name != only:
            continue
        for line in open(REPO / f"data/images_manifest_{name}.jsonl"):
            r = json.loads(line)
            r["_stage"] = name
            rows.append(r)
    return rows


def levels(rows):
    """Rows grouped so that every row comes after the row whose output it reads."""
    by_out = {r["out"]: r for r in rows}
    depth = {}

    def d(r):
        if r["out"] not in depth:
            src = r.get("from")
            depth[r["out"]] = 0 if not src or src not in by_out else d(by_out[src]) + 1
        return depth[r["out"]]
    out = {}
    for r in rows:
        out.setdefault(d(r), []).append(r)
    return [out[k] for k in sorted(out)]


def one(args):
    row, dataset, verify = args
    mod = MODULES[row["_stage"]]
    dst = REPO / row["out"]
    try:
        if verify:
            if not dst.exists():
                return row["out"], "missing output"
            data = dst.read_bytes()
        elif dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == row["sha256"]:
            return row["out"], "byte-identical"
        else:
            data = mod.render(row, dataset, REPO)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
    except FileNotFoundError as e:
        return row["out"], f"missing source: {e}"
    if hashlib.sha256(data).hexdigest() == row["sha256"]:
        return row["out"], "byte-identical"
    if row.get("pixels_sha256") and mod.pixels_sha256(data) == row["pixels_sha256"]:
        return row["out"], "pixel-identical"
    return row["out"], "different"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dataset", default=str(REPO / "dataset"), help="folder holding v1/scans/<scan>/...")
    ap.add_argument("--only", choices=sorted(MODULES))
    ap.add_argument("--workers", type=int, default=min(32, os.cpu_count() or 1))
    ap.add_argument("--verify", action="store_true", help="check existing images only")
    a = ap.parse_args()
    dataset = Path(a.dataset)
    if not (dataset / "v1/scans").is_dir():
        raise SystemExit(f"{dataset}/v1/scans not found: download Matterport3D first (see dataset/README.md)")
    rows = load(a.only)
    counts, bad = Counter(), []
    with ProcessPoolExecutor(a.workers) as pool:
        for level in levels(rows):
            for out, status in pool.map(one, [(r, dataset, a.verify) for r in level], chunksize=16):
                key = status.split(":")[0]
                counts[key] += 1
                if key not in ("byte-identical", "pixel-identical"):
                    bad.append((out, status))
    print(json.dumps({"images": len(rows), **counts}))
    for out, status in bad[:20]:
        print(f"  {status}: {out}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
