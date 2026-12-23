#!/usr/bin/env python3
"""Rebuild the Stage 2 images of the BLOCKMIND benchmark from the raw Matterport3D photographs.

Standalone: Python standard library + Pillow only.

One manifest row (data/images_manifest_stage2.jsonl) describes one output file:
    {"out": <repo-relative output path>, "kind": <one of KINDS>,
     "src": "<scan>/undistorted_color_images/<file>.jpg" (relative to <dataset_root>/v1/scans) or null,
     "src_sha256": <sha256 of that raw file> or null,
     "from": <repo-relative path of an earlier row's output> or null,
     "params": {...}, "sha256": <expected output bytes>, "pixels_sha256": <sha256 of the decoded RGB bytes>}

The input of a row is the earlier row's output when "from" is set (read from <repo_root>/<from>), otherwise the raw
photograph <dataset_root>/v1/scans/<src> (its sha256 is checked). "src" is also kept on rows that read "from", as the
raw photograph the chain starts at. Rows are processed in file order, so a "from" output exists before it is read.

Every walk frame is one 1280 x 1024 Matterport3D undistorted colour photograph, never cropped or resized. Normalised
coordinates become pixels as round(norm * (size - 1)).

Kinds (dependency order)
  s2_site_copy  the Stage 2 annotation-site photograph (data/annotation_tasks/stage2/data/images/<scan>/<file>.jpg): the raw file
                byte for byte
  s2_ring       a walk frame of data/stage2_walks: numbered hollow red rings (params.style "ring") and the yellow
                OPENING box / callout
  s2_final      a walk frame of data/benchmark/stage2_frames: a byte copy of the s2_ring frame (params.op "copy",
                "from" set), or, where the annotator marked the OPENING box wrong, the ring frame without box / callout
  q_image       a Q-RS question image (data/benchmark/questions/images): the final walk frame without its numbered
                markers (params.base) with one ring (params.circles) at params.ring_xy, JPEG-encoded a second time
  s2_alt        a walk frame of data/benchmark/robustness/alt_marker/stage2: the final frame's plan drawn with the
                alternative marker (blue, inner radius 17 px)

Frame params (s2_ring, s2_final, s2_alt and q_image's "base"):
  style "dot" | "ring"; markers [[number, x_norm, y_norm], ...] (drawn in this order); box [x0, y0, x1, y1] normalised
  or null; anchor [x, y] normalised (the OPENING arrow tip) or null; font (repo-relative TrueType file);
  label_font_size / number_font_size; colours {marker, opening, white, black} as RGB lists; dot {radius,
  label_offset_px} or ring {inner_radius, ring_width, outline_width, label_offset_px}; jpeg {quality, subsampling,
  optimize}.

Byte-identical output needs the same JPEG encoder and font rasteriser as the release build (Pillow 12.1.1 with
libjpeg-turbo 3.1.3, FreeType 2.14.1, raqm 0.10.3) and the same font file; with other versions compare
"pixels_sha256" (pixels_sha256() below), and expect small differences where text is drawn.
"""
from __future__ import annotations

import hashlib
import io
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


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


# ── drawing (a line-for-line copy of blockmind/level2/render.py and scripts/l2_make_ring_dataset.py) ──────────────
_FONTS = {}


def _font(repo_root: Path, rel: str, size: int):
    key = (str(Path(repo_root) / rel), size)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(key[0], size)
    return _FONTS[key]


def _to_pixel(norm: float, size: int) -> int:
    if not 0.0 <= norm <= 1.0:
        raise ValueError(f"Normalised coordinate out of range: {norm}")
    return int(round(norm * (size - 1)))


def _label_box(draw, text, font, pad):
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left + 2 * pad, bottom - top + 2 * pad, left, top


def _place(anchor_x, anchor_y, width, height, img_w, img_h, offset):
    """Up-right of the anchor by default; flip to stay fully inside the image."""
    x = anchor_x + offset
    y = anchor_y - offset - height
    if x + width > img_w - 1:
        x = anchor_x - offset - width
    if y < 0:
        y = anchor_y + offset
    x = min(max(x, 0), img_w - 1 - width)
    y = min(max(y, 0), img_h - 1 - height)
    return int(x), int(y)


def _draw_label(draw, x, y, text, font, pad, fill, outline, black):
    width, height, left, top = _label_box(draw, text, font, pad)
    draw.rectangle([x, y, x + width, y + height], fill=fill, outline=outline, width=2)
    draw.text((x + pad - left, y + pad - top), text, font=font, fill=black)
    return width, height


def _draw_frame(image: Image.Image, p: dict, repo_root: Path) -> Image.Image:
    """Draw one frame's OPENING box, OPENING callout and numbered markers on an RGB image (in place)."""
    width, height = image.size
    draw = ImageDraw.Draw(image)
    label_font = _font(repo_root, p["font"], p["label_font_size"])
    number_font = _font(repo_root, p["font"], p["number_font_size"])
    c = p["colours"]
    marker, opening, white, black = (tuple(c["marker"]), tuple(c["opening"]), tuple(c["white"]), tuple(c["black"]))

    box = p.get("box")
    if box is not None:
        x0, y0, x1, y1 = (_to_pixel(box[0], width), _to_pixel(box[1], height),
                          _to_pixel(box[2], width), _to_pixel(box[3], height))
        if not (x0 < x1 and y0 < y1):
            raise ValueError("Degenerate OPENING box")
        draw.rectangle([x0, y0, x1, y1], outline=opening, width=4)
        lw, lh, _, _ = _label_box(draw, "OPENING", label_font, 5)
        lx = min(max(x0, 0), width - 1 - lw)
        ly = y0 - lh - 4 if y0 - lh - 4 >= 0 else min(y0 + 4, height - 1 - lh)
        _draw_label(draw, lx, ly, "OPENING", label_font, 5, opening, black, black)

    anchor = p.get("anchor")
    if anchor is not None:
        ax, ay = _to_pixel(anchor[0], width), _to_pixel(anchor[1], height)
        # Arrow tail sits toward the image centre so the callout stays visible.
        tx = ax + (110 if ax < width / 2 else -110)
        ty = ay + (110 if ay < height / 2 else -110)
        tx, ty = min(max(tx, 0), width - 1), min(max(ty, 0), height - 1)
        draw.line([tx, ty, ax, ay], fill=opening, width=5)
        angle = math.atan2(ay - ty, ax - tx)
        for delta in (2.6, -2.6):                       # arrowhead: two short strokes back from the tip
            draw.line([ax, ay, ax + 22 * math.cos(angle + delta), ay + 22 * math.sin(angle + delta)],
                      fill=opening, width=5)
        lw, lh, _, _ = _label_box(draw, "OPENING", label_font, 5)
        lx = min(max(int(tx - lw / 2), 0), width - 1 - lw)
        ly = min(max(int(ty + (8 if ty >= ay else -lh - 8)), 0), height - 1 - lh)
        _draw_label(draw, lx, ly, "OPENING", label_font, 5, opening, black, black)

    style = p["style"]
    for number, x_norm, y_norm in p["markers"]:
        px, py = _to_pixel(x_norm, width), _to_pixel(y_norm, height)
        text = str(number)
        lw, lh, _, _ = _label_box(draw, text, number_font, 5)
        if style == "dot":                                # filled dot on the point, leader from the point
            d = p["dot"]
            lx, ly = _place(px, py, lw, lh, width, height, d["label_offset_px"])
            corner_x = lx if lx > px else lx + lw
            corner_y = ly + lh if ly < py else ly
            draw.line([px, py, corner_x, corner_y], fill=marker, width=3)
            _draw_label(draw, lx, ly, text, number_font, 5, white, marker, black)
            r = d["radius"]
            draw.ellipse([px - r, py - r, px + r, py + r], fill=marker, outline=white, width=2)
        elif style == "ring":                             # hollow ring, leader from the ring's outer edge
            g = p["ring"]
            r0, w, ow = g["inner_radius"], g["ring_width"], g["outline_width"]
            outer = r0 + w + ow
            lx, ly = _place(px, py, lw, lh, width, height, g["label_offset_px"])
            corner_x = lx if lx > px else lx + lw
            corner_y = ly + lh if ly < py else ly
            dist = math.hypot(corner_x - px, corner_y - py) or 1.0
            sx, sy = px + outer * (corner_x - px) / dist, py + outer * (corner_y - py) / dist
            draw.line([sx, sy, corner_x, corner_y], fill=marker, width=3)
            _draw_label(draw, lx, ly, text, number_font, 5, white, marker, black)
            for radius, width_, colour in ((outer, ow, white), (r0 + w, w, marker), (r0, ow, white)):
                draw.ellipse([px - radius, py - radius, px + radius, py + radius], outline=colour, width=width_)
        else:
            raise ValueError(f"unknown marker style {style!r}")
    return image


def _jpeg(image: Image.Image, j: dict) -> bytes:
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=j["quality"], subsampling=j["subsampling"], optimize=j["optimize"])
    return buf.getvalue()


def _frame_bytes(data: bytes, p: dict, repo_root: Path) -> bytes:
    with Image.open(io.BytesIO(data)) as opened:
        image = opened.convert("RGB")
    if "size" in p and list(image.size) != list(p["size"]):
        raise ValueError(f"source size {image.size} differs from {p['size']}")
    return _jpeg(_draw_frame(image, p, repo_root), p["jpeg"])


# ── kinds ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _site_copy(row, data, repo_root):
    return data


def _frame(row, data, repo_root):
    p = row["params"]
    if p.get("op") == "copy":
        return data
    return _frame_bytes(data, p, repo_root)


def _question(row, data, repo_root):
    """The final walk frame without numbered markers, re-opened, one ring drawn at ring_xy, saved again."""
    p = row["params"]
    base = _frame_bytes(data, p["base"], repo_root)
    with Image.open(io.BytesIO(base)) as opened:
        image = opened.convert("RGB")
    w, h = image.size
    x, y = int(round(p["ring_xy"][0] * (w - 1))), int(round(p["ring_xy"][1] * (h - 1)))
    draw = ImageDraw.Draw(image)
    for radius, width, colour in p["circles"]:            # outermost first
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=tuple(colour), width=width)
    return _jpeg(image, p["jpeg"])


KINDS = {
    "s2_site_copy": _site_copy,
    "s2_ring": _frame,
    "s2_final": _frame,
    "q_image": _question,
    "s2_alt": _frame,
}


def render(row: dict, dataset_root: Path, repo_root: Path) -> bytes:
    """The exact file bytes of one manifest row."""
    try:
        fn = KINDS[row["kind"]]
    except KeyError:
        raise ValueError(f"not a Stage 2 kind: {row.get('kind')!r}") from None
    return fn(row, _input(row, dataset_root, repo_root), repo_root)
