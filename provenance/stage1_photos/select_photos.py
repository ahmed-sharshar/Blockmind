#!/usr/bin/env python3
"""Build the target-object annotation set from projected Matterport frames.

The source site is a projection cache produced by BLOCKMIND's Matterport
projector.  Each ``seg.png`` packs the semantic information losslessly:

    R     = mpcat40 class id
    G + 256 * B = semantic object/segment id

This script reads the target components directly from ``material.xlsx``, keeps
only frames containing at least one target object, and selects an exact,
deterministic, scene-balanced subset.  Capture-position ids are unique, so two
near-duplicate camera directions from the same Matterport panorama cannot both
enter the set.

The generated site data contains only target objects.  Non-target pixels are
zeroed in the copied lookup masks, so a click on any other object selects nothing.

Example (the command used for the 500-image build):

    python provenance/stage1_photos/select_photos.py \
      --source-site annotation \
      --workbook material.xlsx \
      --out data/annotation_tasks/stage1 \
      --n-images 500 --max-per-scene 6 --replace

Lighting (mpcat40 28) is present in the workbook and is included by default.
Use ``--exclude lighting`` if the collection protocol decides that emitted
light is outside the material/reflectance task.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import posixpath
import shutil
import tempfile
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple
import xml.etree.ElementTree as ET

import cv2
import numpy as np


TASK_SCHEMA = "blockmind_object_tasks_v1"
CATALOGUE_SCHEMA = "blockmind_object_catalogue_v1"
PREANNOTATION_SCHEMA = "blockmind_material_preannotations_v1"
XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
OFFICE_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PACKAGE_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _xlsx_rows(path: Path) -> List[List[str]]:
    """Read the first XLSX worksheet using only the Python standard library."""
    with zipfile.ZipFile(path) as z:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [
                "".join((t.text or "") for t in item.iter(XLSX_NS + "t"))
                for item in root.findall(XLSX_NS + "si")
            ]
        workbook = ET.fromstring(z.read("xl/workbook.xml"))
        first_sheet = workbook.find(".//" + XLSX_NS + "sheet")
        if first_sheet is None:
            raise ValueError(f"XLSX workbook has no worksheets: {path}")
        rel_id = first_sheet.attrib.get(OFFICE_REL_NS + "id")
        if not rel_id:
            raise ValueError(f"first XLSX worksheet has no relationship id: {path}")
        relationships = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rel = next(
            (
                item
                for item in relationships.findall(PACKAGE_REL_NS + "Relationship")
                if item.attrib.get("Id") == rel_id
            ),
            None,
        )
        if rel is None or not rel.attrib.get("Target"):
            raise ValueError(f"could not resolve first XLSX worksheet: {path}")
        target = rel.attrib["Target"]
        sheet_part = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        sheet = ET.fromstring(z.read(posixpath.normpath(sheet_part)))

    rows: List[List[str]] = []
    for row in sheet.findall(".//" + XLSX_NS + "row"):
        values: Dict[int, str] = {}
        for cell in row.findall(XLSX_NS + "c"):
            ref = cell.attrib.get("r", "A1")
            letters = "".join(ch for ch in ref if ch.isalpha())
            col = 0
            for ch in letters:
                col = col * 26 + ord(ch.upper()) - ord("A") + 1
            cell_type = cell.attrib.get("t")
            value = cell.find(XLSX_NS + "v")
            raw = "" if value is None else (value.text or "")
            if cell_type == "s" and raw:
                shared_i = int(raw)
                if not 0 <= shared_i < len(shared):
                    raise ValueError(f"invalid shared-string index {shared_i} in {path}")
                raw = shared[shared_i]
            elif cell_type == "inlineStr":
                raw = "".join((t.text or "") for t in cell.iter(XLSX_NS + "t"))
            values[col - 1] = raw.strip()
        if values:
            width = max(values) + 1
            rows.append([values.get(i, "") for i in range(width)])
    return rows


def load_target_classes(path: Path) -> Dict[int, str]:
    rows = _xlsx_rows(path)
    header_i = next(
        (i for i, r in enumerate(rows) if r and r[0].strip().lower() == "scene component"),
        None,
    )
    if header_i is None:
        raise ValueError("material workbook has no 'Scene component' header")

    targets: Dict[int, str] = {}
    names_to_ids: Dict[str, int] = {}
    for row in rows[header_i + 1 :]:
        if len(row) < 2 or not row[0] or not row[1]:
            continue
        name = row[0].strip().lower().replace(" ", "_")
        try:
            numeric_id = float(row[1])
            if not math.isfinite(numeric_id) or not numeric_id.is_integer():
                raise ValueError
            class_id = int(numeric_id)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid mpcat40 id {row[1]!r} for {name}") from exc
        if class_id in targets and targets[class_id] != name:
            raise ValueError(f"mpcat40 {class_id} maps to two names")
        if name in names_to_ids and names_to_ids[name] != class_id:
            raise ValueError(f"component {name} maps to two ids")
        targets[class_id] = name
        names_to_ids[name] = class_id
    if not targets:
        raise ValueError("material workbook produced no target classes")
    return dict(sorted(targets.items()))


def capture_id(image_id: str) -> str:
    """Matterport has 18 views per capture position: UUID_i{camera}_{yaw}."""
    return Path(image_id).stem.split("_i", 1)[0]


def decode_lookup(path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    packed = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if packed is None or packed.ndim != 3 or packed.shape[2] != 3:
        raise ValueError(f"unreadable RGB lookup: {path}")
    classes = packed[:, :, 2].astype(np.int32)
    segment_ids = (
        packed[:, :, 1].astype(np.int32)
        | (packed[:, :, 0].astype(np.int32) << 8)
    )
    return packed, classes, segment_ids


def _interior_point(mask: np.ndarray, bbox: Sequence[int]) -> List[int]:
    x0, y0, x1, y1 = map(int, bbox)
    crop = mask[y0 : y1 + 1, x0 : x1 + 1].astype(np.uint8)
    distance = cv2.distanceTransform(crop, cv2.DIST_L2, 3)
    cy, cx = np.unravel_index(int(np.argmax(distance)), distance.shape)
    return [x0 + int(cx), y0 + int(cy)]


def extract_objects(
    classes: np.ndarray,
    segment_ids: np.ndarray,
    targets: Mapping[int, str],
    min_pixels: int,
) -> List[dict]:
    objects: List[dict] = []
    for class_id, class_name in targets.items():
        class_mask = classes == class_id
        if not np.any(class_mask):
            continue
        counts = np.bincount(segment_ids[class_mask].ravel(), minlength=1)
        for segment_id in np.flatnonzero(counts >= min_pixels):
            # Class 0 is the encoded background. A target-class pixel remains
            # distinguishable even if its source segment is legitimately 0.
            mask = class_mask & (segment_ids == int(segment_id))
            ys, xs = np.nonzero(mask)
            if len(xs) < min_pixels:
                continue
            bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
            objects.append(
                {
                    "object_id": f"c{class_id}_s{int(segment_id)}",
                    "segment_id": int(segment_id),
                    "mpcat40": int(class_id),
                    "class_name": class_name,
                    "n_px": int(len(xs)),
                    "point": _interior_point(mask, bbox),
                    "centroid": [int(round(float(xs.mean()))), int(round(float(ys.mean())))],
                    "bbox": bbox,
                }
            )
    return sorted(objects, key=lambda o: (o["mpcat40"], o["segment_id"]))


def scan_candidates(
    source_site: Path,
    targets: Mapping[int, str],
    min_pixels: int,
) -> List[dict]:
    if min_pixels <= 0:
        raise ValueError("min_pixels must be positive")
    manifest = json.loads((source_site / "tasks.json").read_text())
    rows = manifest.get("tasks")
    if not isinstance(rows, list):
        raise ValueError("source tasks.json has no tasks list")

    candidates: List[dict] = []
    seen_task_ids = set()
    for i, task in enumerate(rows, 1):
        task_id = str(task["task_id"])
        if task_id in seen_task_ids:
            raise ValueError(f"duplicate task_id in source tasks.json: {task_id}")
        seen_task_ids.add(task_id)
        folder = source_site / "data" / task_id
        image_path, mask_path, meta_path = (
            folder / "image.jpg",
            folder / "seg.png",
            folder / "meta.json",
        )
        if not image_path.exists() or not mask_path.exists():
            raise FileNotFoundError(f"incomplete source task: {task_id}")
        packed, classes, segments = decode_lookup(mask_path)
        objects = extract_objects(classes, segments, targets, min_pixels)
        if not objects:
            continue
        image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if image is None or image.shape[:2] != classes.shape:
            raise ValueError(f"image/mask size mismatch: {task_id}")
        source_meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        original_size = source_meta.get("original_size", [image.shape[1], image.shape[0]])
        try:
            if not isinstance(original_size, list) or len(original_size) != 2:
                raise ValueError
            original_size = [int(original_size[0]), int(original_size[1])]
            if any(x <= 0 for x in original_size):
                raise ValueError
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid original_size in source metadata: {task_id}") from exc
        try:
            scale = float(source_meta.get("scale", image.shape[1] / original_size[0]))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid scale in source metadata: {task_id}") from exc
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError(f"invalid scale in source metadata: {task_id}")
        class_ids = sorted({o["mpcat40"] for o in objects})
        candidates.append(
            {
                "task_id": task_id,
                "scene_id": str(task["scene_id"]),
                "image_id": str(task["image_id"]),
                "capture_id": capture_id(str(task["image_id"])),
                "display_size": [int(image.shape[1]), int(image.shape[0])],
                "original_size": original_size,
                "scale": scale,
                "classes": class_ids,
                "n_objects": len(objects),
                "target_pixels": int(sum(o["n_px"] for o in objects)),
                "objects": objects,
                "source_image": str(image_path),
                "source_mask": str(mask_path),
            }
        )
        if i % 100 == 0:
            print(f"  scanned {i}/{len(rows)} source frames", flush=True)
    return candidates


def resolve_scene_cap(candidates: Sequence[dict], n_images: int, requested: int) -> int:
    """Return a feasible per-scene cap using unique capture positions only."""
    captures_by_scene: MutableMapping[str, set] = defaultdict(set)
    for candidate in candidates:
        captures_by_scene[candidate["scene_id"]].add(candidate["capture_id"])
    if not captures_by_scene:
        raise ValueError("no candidate scenes")

    def capacity(cap: int) -> int:
        return sum(min(cap, len(captures)) for captures in captures_by_scene.values())

    if requested > 0:
        permitted = capacity(requested)
        if permitted < n_images:
            raise ValueError(
                f"max_per_scene={requested} permits only {permitted} "
                f"unique scene/capture frames; requested {n_images}"
            )
        return requested

    upper = max(len(captures) for captures in captures_by_scene.values())
    for cap in range(1, upper + 1):
        if capacity(cap) >= n_images:
            return cap
    raise ValueError(
        f"only {capacity(upper)} unique scene/capture frames; requested {n_images}"
    )


def select_candidates(
    candidates: Sequence[dict],
    targets: Mapping[int, str],
    n_images: int,
    max_per_scene: int,
    min_class_images: int,
) -> List[dict]:
    if n_images <= 0:
        raise ValueError("n_images must be positive")
    if min_class_images <= 0:
        raise ValueError("min_class_images must be positive")
    scenes = sorted({c["scene_id"] for c in candidates})
    if not scenes:
        raise ValueError("no candidate scenes")
    max_per_scene = resolve_scene_cap(candidates, n_images, max_per_scene)
    if n_images < len(scenes):
        raise ValueError(
            f"n_images={n_images} cannot represent all {len(scenes)} candidate scenes"
        )

    task_ids = [str(c["task_id"]) for c in candidates]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("candidate task_ids are not unique")

    # Quotas must count what the selector can actually choose. Multiple camera
    # directions at one Matterport capture position are one opportunity, not
    # several independent frames.
    available_keys: MutableMapping[int, set] = defaultdict(set)
    class_scene_keys: MutableMapping[int, MutableMapping[str, set]] = defaultdict(
        lambda: defaultdict(set)
    )
    for c in candidates:
        key = (c["scene_id"], c["capture_id"])
        for class_id in set(c["classes"]):
            available_keys[class_id].add(key)
            class_scene_keys[class_id][c["scene_id"]].add(c["capture_id"])
    available = Counter({class_id: len(keys) for class_id, keys in available_keys.items()})
    missing = sorted(set(targets) - set(available))
    if missing:
        raise ValueError(f"target classes absent from candidates: {missing}")

    selected: List[dict] = []
    selected_ids = set()
    used_captures = set()
    scene_counts: Counter = Counter()
    class_counts: Counter = Counter()

    def eligible(c: dict) -> bool:
        return (
            c["task_id"] not in selected_ids
            and (c["scene_id"], c["capture_id"]) not in used_captures
            and scene_counts[c["scene_id"]] < max_per_scene
        )

    def add(c: dict) -> None:
        if len(selected) >= n_images:
            raise ValueError(
                "scene and class coverage constraints require more than "
                f"the requested {n_images} images"
            )
        selected.append(c)
        selected_ids.add(c["task_id"])
        used_captures.add((c["scene_id"], c["capture_id"]))
        scene_counts[c["scene_id"]] += 1
        class_counts.update(set(c["classes"]))

    def best(pool: Iterable[dict], score_fn) -> dict | None:
        rows = [c for c in pool if eligible(c)]
        if not rows:
            return None
        return max(
            rows,
            key=lambda c: (
                float(score_fn(c)),
                c["n_objects"],
                c["target_pixels"],
                -len(c["image_id"]),
                c["scene_id"],
                c["image_id"],
            ),
        )

    # First represent every cached scene.  Rare objects win each scene's slot.
    for scene in scenes:
        pick = best(
            (c for c in candidates if c["scene_id"] == scene),
            lambda c: sum(1.0 / available[x] for x in set(c["classes"])),
        )
        if pick is not None:
            add(pick)

    # Then give every target a useful minimum, processing rare targets first.
    quotas = {
        class_id: min(
            min_class_images,
            sum(
                min(max_per_scene, len(captures))
                for captures in class_scene_keys[class_id].values()
            ),
        )
        for class_id in targets
    }
    for class_id in sorted(targets, key=lambda x: (available[x], x)):
        while class_counts[class_id] < quotas[class_id]:
            pick = best(
                (c for c in candidates if class_id in c["classes"]),
                lambda c: sum(
                    max(0, quotas[x] - class_counts[x]) / max(1, quotas[x])
                    for x in set(c["classes"])
                )
                + 2.0 / (1.0 + scene_counts[c["scene_id"]]),
            )
            if pick is None:
                raise ValueError(
                    f"cannot meet quota for {targets[class_id]} under scene/capture constraints"
                )
            add(pick)

    # Fill the remaining budget while balancing both classes and scenes.
    while len(selected) < n_images:
        pick = best(
            candidates,
            lambda c: sum(1.0 / (1.0 + class_counts[x]) for x in set(c["classes"]))
            + 2.0 / (1.0 + scene_counts[c["scene_id"]])
            + 0.1 * len(set(c["classes"]))
            + 0.01 * math.log1p(c["target_pixels"]),
        )
        if pick is None:
            raise ValueError(
                f"only {len(selected)} eligible unique frames; requested {n_images}"
            )
        add(pick)

    if len(selected) > n_images:
        raise AssertionError("mandatory selection stages exceeded n_images")
    covered = set().union(*(set(c["classes"]) for c in selected))
    if covered != set(targets):
        raise AssertionError(f"selected class union mismatch: {sorted(covered)}")
    return sorted(selected, key=lambda c: (c["scene_id"], c["image_id"]))


def _public_object(obj: Mapping[str, object]) -> dict:
    return {
        key: obj[key]
        for key in (
            "object_id",
            "segment_id",
            "mpcat40",
            "class_name",
            "n_px",
            "point",
            "centroid",
            "bbox",
        )
    }


def _write_target_mask(source: Path, destination: Path, objects: Sequence[dict]) -> None:
    packed, classes, segments = decode_lookup(source)
    clean = np.zeros_like(packed)
    for obj in objects:
        mask = (classes == obj["mpcat40"]) & (segments == obj["segment_id"])
        actual_pixels = int(mask.sum())
        if actual_pixels != int(obj["n_px"]):
            raise ValueError(
                f"source mask changed for {obj['object_id']}: "
                f"expected {obj['n_px']} pixels, found {actual_pixels}"
            )
        point_x, point_y = map(int, obj["point"])
        if not (0 <= point_y < mask.shape[0] and 0 <= point_x < mask.shape[1]):
            raise ValueError(f"representative point is outside mask: {obj['object_id']}")
        if not bool(mask[point_y, point_x]):
            raise ValueError(f"representative point misses object: {obj['object_id']}")
        clean[mask] = packed[mask]
    if not cv2.imwrite(str(destination), clean):
        raise RuntimeError(f"could not write {destination}")


def build_payloads(
    selected: Sequence[dict],
    targets: Mapping[int, str],
    workbook: Path,
    source_site: Path,
    min_pixels: int,
    max_per_scene: int,
    min_class_images: int,
) -> Tuple[dict, dict, dict]:
    source_assets = [
        {
            "task_id": c["task_id"],
            "image_sha256": sha256_file(Path(c["source_image"])),
            "seg_sha256": sha256_file(Path(c["source_mask"])),
        }
        for c in selected
    ]
    source_assets_sha256 = hashlib.sha256(
        json.dumps(source_assets, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    identity = {
        "schema": TASK_SCHEMA,
        "workbook_sha256": sha256_file(workbook),
        "source_tasks_sha256": sha256_file(source_site / "tasks.json"),
        "source_assets_sha256": source_assets_sha256,
        "task_ids": [c["task_id"] for c in selected],
        "targets": targets,
        "min_object_pixels": min_pixels,
        "max_per_scene": max_per_scene,
        "min_class_images": min_class_images,
    }
    build_id = hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:20]

    class_images = Counter()
    class_objects = Counter()
    scene_counts = Counter(c["scene_id"] for c in selected)
    tasks = []
    for c in selected:
        class_images.update(set(c["classes"]))
        class_objects.update(o["mpcat40"] for o in c["objects"])
        tasks.append(
            {
                "task_id": c["task_id"],
                "scene_id": c["scene_id"],
                "image_id": c["image_id"],
                "capture_id": c["capture_id"],
                "display_size": c["display_size"],
                "original_size": c["original_size"],
                "scale": c["scale"],
                "n_objects": c["n_objects"],
                "classes": c["classes"],
                "objects": [_public_object(o) for o in c["objects"]],
            }
        )

    tasks_payload = {
        "schema": TASK_SCHEMA,
        "build_id": build_id,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "n_tasks": len(tasks),
        "n_scenes": len(scene_counts),
        "target_classes": [
            {"mpcat40": class_id, "name": name} for class_id, name in targets.items()
        ],
        "selection": {
            "source_site": str(source_site),
            "workbook": str(workbook),
            "workbook_sha256": identity["workbook_sha256"],
            "source_tasks_sha256": identity["source_tasks_sha256"],
            "source_assets_sha256": identity["source_assets_sha256"],
            "min_object_pixels": min_pixels,
            "max_per_scene": max_per_scene,
            "min_class_images": min_class_images,
            "unique_capture_positions": True,
        },
        "coverage": {
            "images_by_class": {str(k): class_images[k] for k in targets},
            "objects_by_class": {str(k): class_objects[k] for k in targets},
            "images_by_scene": dict(sorted(scene_counts.items())),
        },
        "tasks": tasks,
    }
    catalogue = {
        "schema": CATALOGUE_SCHEMA,
        "build_id": build_id,
        "target_classes": {str(k): v for k, v in targets.items()},
        "material_options_by_class": {str(k): [] for k in targets},
        "reflectance_options": [
            {"value": "reflective", "label": "Reflective"},
            {"value": "non_reflective", "label": "Non-reflective"},
        ],
        "other_value": "__other__",
    }
    preannotations = {
        "schema": PREANNOTATION_SCHEMA,
        "build_id": build_id,
        "model": None,
        "prompt_version": None,
        "generated": None,
        "n_complete": 0,
        "tasks": {},
    }
    return tasks_payload, catalogue, preannotations


def write_build(
    out: Path,
    selected: Sequence[dict],
    tasks_payload: dict,
    catalogue: dict,
    preannotations: dict,
    replace: bool,
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    managed_names = ("data", "tasks.json", "catalogue.json", "preannotations.json")
    existing = [name for name in managed_names if (out / name).exists()]
    if existing and not replace:
        raise FileExistsError(
            f"generated outputs already exist ({', '.join(existing)}); "
            "pass --replace to rebuild them"
        )

    stage = Path(tempfile.mkdtemp(prefix=".object-annotation-build-", dir=out.parent))
    try:
        data_dir = stage / "data"
        data_dir.mkdir()
        for i, c in enumerate(selected, 1):
            task_dir = data_dir / c["task_id"]
            task_dir.mkdir()
            shutil.copy2(c["source_image"], task_dir / "image.jpg")
            _write_target_mask(Path(c["source_mask"]), task_dir / "seg.png", c["objects"])
            meta = {
                "schema": TASK_SCHEMA,
                "build_id": tasks_payload["build_id"],
                "task_id": c["task_id"],
                "scene_id": c["scene_id"],
                "image_id": c["image_id"],
                "capture_id": c["capture_id"],
                "display_size": c["display_size"],
                "original_size": c["original_size"],
                "scale": c["scale"],
                "objects": [_public_object(o) for o in c["objects"]],
            }
            (task_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
            if i % 50 == 0:
                print(f"  materialized {i}/{len(selected)} tasks", flush=True)

        for name, payload in (
            ("tasks.json", tasks_payload),
            ("catalogue.json", catalogue),
            ("preannotations.json", preannotations),
        ):
            (stage / name).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

        backup = Path(tempfile.mkdtemp(prefix=".object-annotation-backup-", dir=out))
        moved: List[str] = []
        installed: List[str] = []
        try:
            for name in managed_names:
                old = out / name
                if old.exists():
                    os.replace(old, backup / name)
                    moved.append(name)
            for name in managed_names:
                os.replace(stage / name, out / name)
                installed.append(name)
        except Exception as exc:
            rollback_errors = []
            for name in reversed(installed):
                path = out / name
                try:
                    if path.is_dir() and not path.is_symlink():
                        shutil.rmtree(path)
                    elif path.exists() or path.is_symlink():
                        path.unlink()
                except Exception as rollback_exc:  # noqa: BLE001
                    rollback_errors.append(f"remove {name}: {rollback_exc}")
            for name in moved:
                try:
                    os.replace(backup / name, out / name)
                except Exception as rollback_exc:  # noqa: BLE001
                    rollback_errors.append(f"restore {name}: {rollback_exc}")
            if rollback_errors:
                raise RuntimeError(
                    f"build replacement failed ({exc}); rollback also failed: "
                    f"{'; '.join(rollback_errors)}; backup retained at {backup}"
                ) from exc
            shutil.rmtree(backup)
            raise
        else:
            shutil.rmtree(backup)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def parse_args() -> argparse.Namespace:
    here = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="select target-object annotation images")
    p.add_argument("--source-site", type=Path, default=Path("annotation"))
    p.add_argument("--workbook", type=Path, default=Path("material.xlsx"))
    p.add_argument("--out", type=Path, default=here)
    p.add_argument("--n-images", type=int, default=500)
    p.add_argument("--min-object-px", type=int, default=1500)
    p.add_argument("--max-per-scene", type=int, default=6)
    p.add_argument("--min-class-images", type=int, default=10)
    p.add_argument(
        "--exclude",
        default="",
        help="comma-separated component names or mpcat40 ids to exclude",
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--replace", action="store_true")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if args.n_images <= 0 or args.min_object_px <= 0 or args.min_class_images <= 0:
        print("error: n-images, min-object-px, and min-class-images must be positive")
        return 2
    targets = load_target_classes(args.workbook)
    excludes = {x.strip().lower().replace(" ", "_") for x in args.exclude.split(",") if x.strip()}
    targets = {
        class_id: name
        for class_id, name in targets.items()
        if str(class_id) not in excludes and name not in excludes
    }
    if not targets:
        print("error: every workbook target was excluded")
        return 2

    print("target components:")
    for class_id, name in targets.items():
        print(f"  {class_id:>2}  {name}")
    print(f"\nscanning projected frames in {args.source_site} ...")
    candidates = scan_candidates(args.source_site, targets, args.min_object_px)
    print(f"eligible frames: {len(candidates)} across "
          f"{len({c['scene_id'] for c in candidates})} scenes")

    effective_max_per_scene = resolve_scene_cap(
        candidates, args.n_images, args.max_per_scene
    )
    selected = select_candidates(
        candidates,
        targets,
        args.n_images,
        effective_max_per_scene,
        args.min_class_images,
    )
    tasks_payload, catalogue, preannotations = build_payloads(
        selected,
        targets,
        args.workbook,
        args.source_site,
        args.min_object_px,
        effective_max_per_scene,
        args.min_class_images,
    )
    print(f"\nselected {len(selected)} unique images")
    print(f"scenes: {tasks_payload['n_scenes']}; build: {tasks_payload['build_id']}")
    for class_id, name in targets.items():
        print(
            f"  {name:<12} "
            f"{tasks_payload['coverage']['images_by_class'][str(class_id)]:>4} images, "
            f"{tasks_payload['coverage']['objects_by_class'][str(class_id)]:>4} objects"
        )

    if args.dry_run:
        print("\ndry run: no files written")
        return 0
    write_build(
        args.out,
        selected,
        tasks_payload,
        catalogue,
        preannotations,
        args.replace,
    )
    print(f"\nwebsite dataset written to {args.out}")
    print("next: run scripts/preannotate_materials.py --dry-run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
