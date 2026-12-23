"""Deterministic native-resolution target overlays for human point coordinates."""
from __future__ import annotations

import hashlib
from pathlib import Path
from PIL import Image, ImageDraw

RENDER_CONFIG = {"version": "point_v1", "radius": 5, "outline_radius": 7,
                 "fill": "#ff0000", "outline": "#ffffff", "format": "PNG",
                 "resize": False, "origin": "top_left", "edge_policy": "clip_without_moving"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def render_point(source: Path, destination: Path, x: int, y: int,
                 expected_size: tuple[int, int] | None = None) -> dict:
    if type(x) is not int or type(y) is not int:
        raise ValueError("coordinates must be integer source-asset pixels")
    with Image.open(source) as original:
        image = original.convert("RGB")
    width, height = image.size
    if expected_size and (width, height) != tuple(expected_size):
        raise ValueError("image dimensions disagree with exported coordinates")
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("target coordinates out of bounds")
    draw = ImageDraw.Draw(image)
    for radius, fill in ((7, "#ffffff"), (5, "#ff0000")):
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=fill)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", compress_level=6)
    return {"image_path": str(destination.resolve()), "image_sha256": sha256_file(destination),
            "width": width, "height": height}
