#!/usr/bin/env python3
"""Rebuild the Stage 1 images of the BLOCKMIND benchmark from the raw Matterport3D photographs.

Standalone: Python standard library + Pillow only.

One manifest row (data/images_manifest_stage1.jsonl) describes one output file:
    {"out": <repo-relative output path>, "kind": <one of KINDS>,
     "src": "<scan>/undistorted_color_images/<file>.jpg" (relative to <dataset_root>/v1/scans) or null,
     "src_sha256": <sha256 of that raw file> or null,
     "from": <repo-relative path of an earlier row's output> or null,
     "params": {...}, "sha256": <expected output bytes>, "pixels_sha256": <sha256 of the decoded RGB bytes>}

The input of a row is the earlier row's output when "from" is set (read from <repo_root>/<from>), otherwise the raw
photograph <dataset_root>/v1/scans/<src>. "src" is also kept on rows that read "from", as the raw photograph the
chain starts at. Rows are processed in file order, so a "from" output always exists before it is read.

Kinds
  s1_site_copy  the Stage 1 annotation-site photograph of one task (data/annotation_tasks/stage1/data/<task_id>/image.jpg):
                params.mode "jpeg_reencode" = decoded and saved again as JPEG quality 88, 4:2:0 (site tasks 0-499),
                params.mode "copy" = the raw file byte for byte (tasks 500-619, the mirror / blinds images)
  s1_ring       the photograph a model sees in Stage 1: the source photograph (the site copy for an annotated Stage 1
                point; the raw frame for a point that comes from a Stage 2 marker or door) with a hollow red ring
                drawn around (x, y), saved as PNG (compress level 6), no resizing
  s1_alt        the same image with the alternative marker of the robustness arm (blue, inner radius 17 px)

Byte-identical output needs the same JPEG / PNG encoders as the release build (Pillow 12.1.1 with libjpeg-turbo 3.1.3
and zlib 1.3.1); with other versions compare "pixels_sha256" (pixels_sha256() below) instead of the file hash.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

from PIL import Image, ImageDraw


class SourceMismatch(ValueError):
    """The raw photograph on disk is not the one the manifest was built from."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pixels_sha256(data: bytes) -> str:
    """sha256 of the decoded image's RGB bytes (row-major, 8 bit per channel)."""
    with Image.open(io.BytesIO(data)) as im:
        return sha256_bytes(im.convert("RGB").tobytes())


def raw_path(dataset_root: Path, src: str) -> Path:
    """<dataset_root>/v1/scans/<scan>/undistorted_color_images/<file>; also accepts the layout left by unzipping
    undistorted_color_images.zip inside the scan folder (<scan>/undistorted_color_images/<scan>/undistorted_color_images/)."""
    scans = Path(dataset_root) / "v1" / "scans"
    p = scans / src
    if p.is_file():
        return p
    scan, folder, name = Path(src).parts
    nested = scans / scan / folder / scan / folder / name
    if nested.is_file():
        return nested
    raise FileNotFoundError(f"Matterport3D photograph not found: {p} (download undistorted_color_images for scan {scan})")


def _input(row: dict, dataset_root: Path, repo_root: Path) -> bytes:
    if row.get("from"):
        return (Path(repo_root) / row["from"]).read_bytes()
    data = raw_path(dataset_root, row["src"]).read_bytes()
    if row.get("src_sha256") and sha256_bytes(data) != row["src_sha256"]:
        raise SourceMismatch(f"{row['src']}: sha256 differs from the manifest (not the original Matterport3D v1 file)")
    return data


def _site_copy(row: dict, data: bytes) -> bytes:
    p = row["params"]
    if p["mode"] == "copy":
        return data
    if p["mode"] != "jpeg_reencode":
        raise ValueError(f"{row['out']}: unknown mode {p['mode']!r}")
    with Image.open(io.BytesIO(data)) as im:
        rgb = im.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=p["quality"], subsampling=p["subsampling"], optimize=p["optimize"],
             progressive=p["progressive"])
    return buf.getvalue()


def _ring(row: dict, data: bytes) -> bytes:
    p = row["params"]
    with Image.open(io.BytesIO(data)) as original:
        image = original.convert("RGB")
    if list(image.size) != list(p["size"]):
        raise ValueError(f"{row['out']}: source size {image.size} differs from {p['size']}")
    x, y = p["x"], p["y"]
    draw = ImageDraw.Draw(image)
    for radius, width, colour in p["rings"]:          # outermost first: white outline, coloured band, white outline
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=colour, width=width)
    buf = io.BytesIO()
    image.save(buf, format=p["format"], compress_level=p["compress_level"])
    return buf.getvalue()


KINDS = {
    "s1_site_copy": _site_copy,
    "s1_ring": _ring,
    "s1_alt": _ring,
}


def render(row: dict, dataset_root: Path, repo_root: Path) -> bytes:
    """The exact file bytes of one manifest row."""
    try:
        fn = KINDS[row["kind"]]
    except KeyError:
        raise ValueError(f"not a Stage 1 kind: {row.get('kind')!r}") from None
    return fn(row, _input(row, dataset_root, repo_root))
