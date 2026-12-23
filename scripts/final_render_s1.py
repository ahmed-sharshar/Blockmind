"""The Stage 1 ring marker (white, red, white circles) drawn on a photograph; the images the models see."""
from __future__ import annotations
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw
RING = {"version": "ring_v1", "inner_radius": 11, "ring_width": 3, "outline_width": 2, "fill": None,
        "ring": "#ff0000", "outline": "#ffffff", "format": "PNG", "resize": False, "origin": "top_left"}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def render_ring(source, destination, x, y, expected_size):
    with Image.open(source) as original:
        image = original.convert("RGB")
    if image.size != tuple(expected_size):
        raise ValueError(f"{source}: size {image.size} differs from the recorded {expected_size}")
    draw = ImageDraw.Draw(image)
    r0, w, ow = RING["inner_radius"], RING["ring_width"], RING["outline_width"]
    # white outline outside and inside the red ring; the disc inside r0 stays untouched
    for radius, width, colour in ((r0 + w + ow, ow, RING["outline"]), (r0 + w, w, RING["ring"]), (r0, ow, RING["outline"])):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=colour, width=width)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", compress_level=6)
    return sha256_file(destination)
