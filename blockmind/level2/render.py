"""Deterministic model-input frames: numbered surface markers and the OPENING callout.

The point of a marker (centre of the red dot) is the exact annotated coordinate,
converted with the site's convention: pixel = round(normalised * (size - 1)).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = Path("data/fonts/DejaVuSans-Bold.ttf")
JPEG_QUALITY = 92
RED = (230, 0, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (255, 215, 0)
DOT_RADIUS = 7


def to_pixel(norm: float, size: int) -> int:
    if not 0.0 <= norm <= 1.0:
        raise ValueError(f"Normalised coordinate out of range: {norm}")
    return int(round(norm * (size - 1)))


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _font(size):
    return ImageFont.truetype(str(FONT_PATH), size)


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


def _draw_label(draw, x, y, text, font, pad, fill, outline):
    width, height, left, top = _label_box(draw, text, font, pad)
    draw.rectangle([x, y, x + width, y + height], fill=fill, outline=outline, width=2)
    draw.text((x + pad - left, y + pad - top), text, font=font, fill=BLACK)
    return width, height


def render_frame(source, target, *, markers=(), box=None, anchor=None) -> str:
    """Draw the frame's annotations and save a deterministic JPEG; return its sha256.

    markers: iterable of (number, x_norm, y_norm)
    box:     (x0, y0, x1, y1) normalised OPENING outline, or None
    anchor:  (x_norm, y_norm) OPENING callout point, or None
    """
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    width, height = image.size
    draw = ImageDraw.Draw(image)
    label_font = _font(24)
    number_font = _font(26)

    if box is not None:
        x0, y0, x1, y1 = (to_pixel(box[0], width), to_pixel(box[1], height),
                          to_pixel(box[2], width), to_pixel(box[3], height))
        if not (x0 < x1 and y0 < y1):
            raise ValueError("Degenerate OPENING box")
        draw.rectangle([x0, y0, x1, y1], outline=YELLOW, width=4)
        lw, lh, _, _ = _label_box(draw, "OPENING", label_font, 5)
        lx = min(max(x0, 0), width - 1 - lw)
        ly = y0 - lh - 4 if y0 - lh - 4 >= 0 else min(y0 + 4, height - 1 - lh)
        _draw_label(draw, lx, ly, "OPENING", label_font, 5, YELLOW, BLACK)

    if anchor is not None:
        ax, ay = to_pixel(anchor[0], width), to_pixel(anchor[1], height)
        # Arrow tail sits toward the image centre so the callout stays visible.
        tx = ax + (110 if ax < width / 2 else -110)
        ty = ay + (110 if ay < height / 2 else -110)
        tx, ty = min(max(tx, 0), width - 1), min(max(ty, 0), height - 1)
        draw.line([tx, ty, ax, ay], fill=YELLOW, width=5)
        # Arrowhead: two short strokes back from the tip.
        import math
        angle = math.atan2(ay - ty, ax - tx)
        for delta in (2.6, -2.6):
            hx = ax + 22 * math.cos(angle + delta)
            hy = ay + 22 * math.sin(angle + delta)
            draw.line([ax, ay, hx, hy], fill=YELLOW, width=5)
        lw, lh, _, _ = _label_box(draw, "OPENING", label_font, 5)
        lx = min(max(int(tx - lw / 2), 0), width - 1 - lw)
        ly = min(max(int(ty + (8 if ty >= ay else -lh - 8)), 0), height - 1 - lh)
        _draw_label(draw, lx, ly, "OPENING", label_font, 5, YELLOW, BLACK)

    for number, x_norm, y_norm in markers:
        px, py = to_pixel(x_norm, width), to_pixel(y_norm, height)
        text = str(number)
        lw, lh, _, _ = _label_box(draw, text, number_font, 5)
        lx, ly = _place(px, py, lw, lh, width, height, 16)
        corner_x = lx if lx > px else lx + lw
        corner_y = ly + lh if ly < py else ly
        draw.line([px, py, corner_x, corner_y], fill=RED, width=3)
        _draw_label(draw, lx, ly, text, number_font, 5, WHITE, RED)
        draw.ellipse([px - DOT_RADIUS, py - DOT_RADIUS, px + DOT_RADIUS, py + DOT_RADIUS],
                     fill=RED, outline=WHITE, width=2)

    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "JPEG", quality=JPEG_QUALITY, subsampling=0, optimize=False)
    return sha256_file(target)
