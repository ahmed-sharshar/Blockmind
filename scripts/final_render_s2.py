"""The Stage 2 walk frame renderer: numbered ring markers, the OPENING box and callout."""
from __future__ import annotations
import math
from pathlib import Path
from PIL import Image, ImageDraw
REPO = Path(__file__).resolve().parents[1]
import sys  # noqa: E402
sys.path[:0] = [str(REPO), str(REPO / "scripts")]
from blockmind.level2 import dataset as dataset_mod, render  # noqa: E402
RING = {"version": "ring_v1", "inner_radius": 11, "ring_width": 3, "outline_width": 2, "label_offset_px": 28,
        "leader_from": "ring outer edge", "fill": None}


def ring_render_frame(source, target, *, markers=(), box=None, anchor=None) -> str:
    """render.render_frame with hollow-ring markers; the OPENING box and callout are drawn exactly as before."""
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    width, height = image.size
    draw = ImageDraw.Draw(image)
    label_font, number_font = render._font(24), render._font(26)
    if box is not None:
        x0, y0, x1, y1 = (render.to_pixel(box[0], width), render.to_pixel(box[1], height),
                          render.to_pixel(box[2], width), render.to_pixel(box[3], height))
        if not (x0 < x1 and y0 < y1):
            raise ValueError("Degenerate OPENING box")
        draw.rectangle([x0, y0, x1, y1], outline=render.YELLOW, width=4)
        lw, lh, _, _ = render._label_box(draw, "OPENING", label_font, 5)
        lx = min(max(x0, 0), width - 1 - lw)
        ly = y0 - lh - 4 if y0 - lh - 4 >= 0 else min(y0 + 4, height - 1 - lh)
        render._draw_label(draw, lx, ly, "OPENING", label_font, 5, render.YELLOW, render.BLACK)
    if anchor is not None:
        ax, ay = render.to_pixel(anchor[0], width), render.to_pixel(anchor[1], height)
        tx = ax + (110 if ax < width / 2 else -110)
        ty = ay + (110 if ay < height / 2 else -110)
        tx, ty = min(max(tx, 0), width - 1), min(max(ty, 0), height - 1)
        draw.line([tx, ty, ax, ay], fill=render.YELLOW, width=5)
        angle = math.atan2(ay - ty, ax - tx)
        for delta in (2.6, -2.6):
            draw.line([ax, ay, ax + 22 * math.cos(angle + delta), ay + 22 * math.sin(angle + delta)], fill=render.YELLOW, width=5)
        lw, lh, _, _ = render._label_box(draw, "OPENING", label_font, 5)
        lx = min(max(int(tx - lw / 2), 0), width - 1 - lw)
        ly = min(max(int(ty + (8 if ty >= ay else -lh - 8)), 0), height - 1 - lh)
        render._draw_label(draw, lx, ly, "OPENING", label_font, 5, render.YELLOW, render.BLACK)
    r0, w, ow = RING["inner_radius"], RING["ring_width"], RING["outline_width"]
    outer = r0 + w + ow
    for number, x_norm, y_norm in markers:
        px, py = render.to_pixel(x_norm, width), render.to_pixel(y_norm, height)
        text = str(number)
        lw, lh, _, _ = render._label_box(draw, text, number_font, 5)
        lx, ly = render._place(px, py, lw, lh, width, height, RING["label_offset_px"])
        corner_x = lx if lx > px else lx + lw
        corner_y = ly + lh if ly < py else ly
        d = math.hypot(corner_x - px, corner_y - py) or 1.0
        sx, sy = px + outer * (corner_x - px) / d, py + outer * (corner_y - py) / d   # leader starts outside the ring
        draw.line([sx, sy, corner_x, corner_y], fill=render.RED, width=3)
        render._draw_label(draw, lx, ly, text, number_font, 5, render.WHITE, render.RED)
        for radius, width_, colour in ((outer, ow, render.WHITE), (r0 + w, w, render.RED), (r0, ow, render.WHITE)):
            draw.ellipse([px - radius, py - radius, px + radius, py + radius], outline=colour, width=width_)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "JPEG", quality=render.JPEG_QUALITY, subsampling=0, optimize=False)
    return render.sha256_file(target)
