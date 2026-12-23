#!/usr/bin/env python3
"""Append a diverse mirror/blinds expansion to an existing object-task build.

The original tasks are treated as an immutable parent build: their task rows
remain first and unchanged, and their asset bytes are hard-linked into a staged
replacement. New candidates come from unused projected cache frames and from
targeted raw Matterport projections.

Raw discovery is resumable under .rare-expansion-cache. It restricts camera
positions by distance to a rare-object AABB, chooses the best of Matterport's
18 views geometrically, filters with a small ray cast, and performs one full
resolution semantic ray cast only for promising views. The projected
label_index remains the packed segment id for compatibility with the existing
500 tasks.

The live website is not changed until all quotas can be met and the complete
staged build passes its internal integrity checks.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Mapping, MutableMapping, Sequence

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[1]
BLOCKMIND_ROOT = PROJECT_ROOT
if str(BLOCKMIND_ROOT) not in sys.path:
    sys.path.insert(0, str(BLOCKMIND_ROOT))

from blockmind import label_projector as projector_module  # noqa: E402
from blockmind.label_projector import LabelProjector  # noqa: E402
from blockmind.scene_loader import (  # noqa: E402
    INVALID_LABEL,
    PinholeIntrinsics,
    SceneLoader,
)
from select_photos import (  # noqa: E402
    CATALOGUE_SCHEMA,
    PREANNOTATION_SCHEMA,
    TASK_SCHEMA,
    _public_object,
    _write_target_mask,
    capture_id,
    extract_objects,
    load_target_classes,
    scan_candidates,
    sha256_file,
)


EXPANSION_SCHEMA = "blockmind_rare_class_expansion_v1"
ALGORITHM_VERSION = "rare_projection_aabb_lowres_v1"
RARE_CLASSES = (32, 21)  # blinds first
DEFAULT_DISTANCE = {32: 8.0, 21: 5.0}


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def atomic_write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    os.replace(temporary, path)


def load_json(path: Path) -> dict:
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def task_rows_hash(rows: Sequence[dict]) -> str:
    return canonical_hash(list(rows))


def tree_digest(root: Path, task_ids: Sequence[str]) -> str:
    """Hash paths and bytes for exactly the retained task asset tree."""
    h = hashlib.sha256()
    for task_id in task_ids:
        folder = root / task_id
        for name in ("image.jpg", "seg.png", "meta.json"):
            path = folder / name
            if not path.is_file():
                raise FileNotFoundError(f"missing retained asset: {path}")
            h.update(f"{task_id}/{name}\0".encode())
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
    return h.hexdigest()


def validate_parent(site: Path) -> tuple[dict, dict, dict, dict[str, str]]:
    tasks = load_json(site / "tasks.json")
    catalogue = load_json(site / "catalogue.json")
    preannotations = load_json(site / "preannotations.json")
    if tasks.get("schema") != TASK_SCHEMA:
        raise ValueError("parent tasks schema is not supported")
    if catalogue.get("schema") != CATALOGUE_SCHEMA:
        raise ValueError("parent catalogue schema is not supported")
    if preannotations.get("schema") != PREANNOTATION_SCHEMA:
        raise ValueError("parent preannotations schema is not supported")
    build_id = tasks.get("build_id")
    if (
        not isinstance(build_id, str)
        or catalogue.get("build_id") != build_id
        or preannotations.get("build_id") != build_id
    ):
        raise ValueError("parent manifests do not share one build_id")
    rows = tasks.get("tasks")
    if not isinstance(rows, list) or len(rows) != tasks.get("n_tasks"):
        raise ValueError("parent task inventory is invalid")
    task_ids = [str(row.get("task_id")) for row in rows]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("parent has duplicate task ids")
    captures = [
        (str(row.get("scene_id")), str(row.get("capture_id"))) for row in rows
    ]
    if len(captures) != len(set(captures)):
        raise ValueError("parent has duplicate capture positions")
    manifest_bytes = {
        name: sha256_file(site / name)
        for name in ("tasks.json", "catalogue.json", "preannotations.json")
    }
    return tasks, catalogue, preannotations, manifest_bytes


def candidate_from_cached(row: dict) -> dict:
    return {
        **row,
        "source_type": "projected_cache",
        "rare_classes": sorted(set(row["classes"]) & set(RARE_CLASSES)),
        "rare_pixels": {
            str(class_id): sum(
                int(obj["n_px"])
                for obj in row["objects"]
                if int(obj["mpcat40"]) == class_id
            )
            for class_id in RARE_CLASSES
        },
        "rare_labels": {
            str(class_id): sorted(
                int(obj["segment_id"])
                for obj in row["objects"]
                if int(obj["mpcat40"]) == class_id
            )
            for class_id in RARE_CLASSES
        },
    }


def cached_rare_candidates(
    source_site: Path,
    targets: Mapping[int, str],
    min_pixels: int,
    excluded_captures: set[tuple[str, str]],
) -> list[dict]:
    rows = scan_candidates(source_site, targets, min_pixels)
    output = []
    for row in rows:
        if not set(row["classes"]) & set(RARE_CLASSES):
            continue
        key = (str(row["scene_id"]), str(row["capture_id"]))
        if key in excluded_captures:
            continue
        output.append(candidate_from_cached(row))
    return sorted(output, key=lambda row: (row["scene_id"], row["image_id"]))


def label_to_mpcat_map(label_map: np.ndarray, mapping: Mapping[int, int]) -> np.ndarray:
    if not mapping:
        raise ValueError("empty label_index to mpcat40 mapping")
    valid_labels = label_map[label_map >= 0]
    max_seen = int(valid_labels.max()) if valid_labels.size else 0
    max_key = max(max_seen, max(int(x) for x in mapping))
    lut = np.full(max_key + 1, INVALID_LABEL, dtype=np.int32)
    for label, class_id in mapping.items():
        label = int(label)
        if 0 <= label <= max_key:
            lut[label] = int(class_id)
    output = np.full(label_map.shape, INVALID_LABEL, dtype=np.int32)
    valid = (label_map >= 0) & (label_map <= max_key)
    output[valid] = lut[label_map[valid]]
    return output


def pack_target_mask(
    labels: np.ndarray,
    classes: np.ndarray,
    objects: Sequence[dict],
) -> np.ndarray:
    packed = np.zeros((*labels.shape, 3), dtype=np.uint8)
    for obj in objects:
        segment_id = int(obj["segment_id"])
        class_id = int(obj["mpcat40"])
        if segment_id < 0 or segment_id > 65535:
            raise ValueError(f"label_index {segment_id} cannot be packed into 16 bits")
        mask = (labels == segment_id) & (classes == class_id)
        if int(mask.sum()) != int(obj["n_px"]):
            raise ValueError(f"object pixel mismatch while packing {obj['object_id']}")
        packed[:, :, 2][mask] = class_id
        packed[:, :, 1][mask] = segment_id & 0xFF
        packed[:, :, 0][mask] = (segment_id >> 8) & 0xFF
    return packed


def _scaled_label_projection(
    projector: LabelProjector,
    scan_id: str,
    image_id: str,
    width: int,
    height: int,
) -> np.ndarray:
    scene, triangles, face_labels, vertex_labels = projector._build_scene(scan_id)
    frame = projector.loader.load_camera_poses(scan_id).frame_by_image_id(image_id)
    source = projector.loader.get_color_image(scan_id, image_id, mode="RGB")
    source_width, source_height = source.size
    scale_x, scale_y = width / source_width, height / source_height
    intr = PinholeIntrinsics(
        fx=frame.intrinsics.fx * scale_x,
        fy=frame.intrinsics.fy * scale_y,
        cx=frame.intrinsics.cx * scale_x,
        cy=frame.intrinsics.cy * scale_y,
    )
    rows, cols = np.meshgrid(
        np.arange(height, dtype=np.float32),
        np.arange(width, dtype=np.float32),
        indexing="ij",
    )
    rays = projector._build_rays(
        rows.reshape(-1), cols.reshape(-1), intr, frame, height
    )
    rays_tensor = projector_module.o3d.core.Tensor(
        rays, dtype=projector_module._float32_dtype()
    )
    primitive_ids = scene.cast_rays(rays_tensor)["primitive_ids"].numpy().reshape(-1)
    hit = projector_module._primitive_id_hit_mask(
        primitive_ids, int(triangles.shape[0])
    )
    output = np.full(width * height, INVALID_LABEL, dtype=np.int32)
    if np.any(hit):
        triangle_ids = primitive_ids[hit].astype(np.int64, copy=False)
        if projector.use_face_labels:
            assert face_labels is not None
            output[np.flatnonzero(hit)] = face_labels[triangle_ids]
        else:
            assert vertex_labels is not None
            triangle_vertices = triangles[triangle_ids]
            output[np.flatnonzero(hit)] = projector_module._majority_vote_ignore_invalid(
                vertex_labels[triangle_vertices[:, 0]],
                vertex_labels[triangle_vertices[:, 1]],
                vertex_labels[triangle_vertices[:, 2]],
            )
    return output.reshape(height, width)


def _box_corners(lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    return np.asarray(
        [
            [x, y, z]
            for x in (lower[0], upper[0])
            for y in (lower[1], upper[1])
            for z in (lower[2], upper[2])
        ],
        dtype=np.float32,
    )


def point_box_distance(point: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> float:
    delta = np.maximum(np.maximum(lower - point, point - upper), 0.0)
    return float(np.linalg.norm(delta))


def orientation_score(
    frame: Any,
    lower: np.ndarray,
    upper: np.ndarray,
    width: int,
    height: int,
) -> float:
    """Approximate visible size and centering of a 3D box in a camera view."""
    corners = _box_corners(lower, upper)
    center = (lower + upper) * 0.5
    world = np.concatenate([corners, center.reshape(1, 3)], axis=0)
    rotation = frame.c2w[:3, :3].astype(np.float32)
    translation = frame.c2w[:3, 3].astype(np.float32)
    camera = (world - translation.reshape(1, 3)) @ rotation
    depth = -camera[:, 2]
    valid = depth > 0.05
    if not np.any(valid):
        direction = center - translation
        norm = float(np.linalg.norm(direction))
        if norm <= 1e-8:
            return -1e9
        forward = -rotation[:, 2]
        return -1000.0 + float(np.dot(direction / norm, forward))
    x = frame.intrinsics.fx * camera[valid, 0] / depth[valid] + frame.intrinsics.cx
    bottom_y = (
        frame.intrinsics.fy * camera[valid, 1] / depth[valid]
        + frame.intrinsics.cy
    )
    y = height - bottom_y
    x0, x1 = max(0.0, float(x.min())), min(float(width), float(x.max()))
    y0, y1 = max(0.0, float(y.min())), min(float(height), float(y.max()))
    area = max(0.0, x1 - x0) * max(0.0, y1 - y0) / float(width * height)
    center_camera = camera[-1]
    center_depth = -float(center_camera[2])
    if center_depth <= 0.05:
        centered = -2.0
    else:
        center_x = (
            frame.intrinsics.fx * float(center_camera[0]) / center_depth
            + frame.intrinsics.cx
        )
        center_bottom_y = (
            frame.intrinsics.fy * float(center_camera[1]) / center_depth
            + frame.intrinsics.cy
        )
        center_y = height - center_bottom_y
        centered = -math.hypot(
            (center_x - width / 2) / width,
            (center_y - height / 2) / height,
        )
    return 100.0 * area + centered


def actual_rare_labels(
    scans_root: Path, scan_id: str
) -> dict[int, list[int]]:
    """Return rare label_index values used by this scene's semantic groups."""
    loader = SceneLoader(scans_root)
    mapping = loader.load_label_to_mpcat40(scan_id)
    paths = loader.scene_paths(scan_id)
    semseg = load_json(paths.house_semseg_path)
    rows = semseg.get("segGroups", [])
    actual: MutableMapping[int, set[int]] = defaultdict(set)
    for row in rows:
        try:
            label = int(row.get("label_index", row.get("label", INVALID_LABEL)))
        except (TypeError, ValueError):
            continue
        class_id = mapping.get(label)
        if class_id in RARE_CLASSES:
            actual[int(class_id)].add(label)
    return {class_id: sorted(labels) for class_id, labels in actual.items()}


def rare_scene_ids(scans_root: Path) -> list[str]:
    output = []
    for folder in sorted(path for path in scans_root.iterdir() if path.is_dir()):
        try:
            if actual_rare_labels(scans_root, folder.name):
                output.append(folder.name)
        except (FileNotFoundError, ValueError):
            continue
    return output


def _rare_boxes(
    loader: SceneLoader,
    scan_id: str,
    rare_labels: Mapping[int, Sequence[int]],
) -> dict[int, dict[int, tuple[np.ndarray, np.ndarray]]]:
    mesh = loader.load_mesh(scan_id)
    triangles = np.asarray(mesh.triangles, dtype=np.int64)
    vertices = np.asarray(mesh.vertices, dtype=np.float32)
    _, _, face_labels = loader.load_annotations(
        scan_id, return_face_segments=True, return_face_labels=True
    )
    output: dict[int, dict[int, tuple[np.ndarray, np.ndarray]]] = {}
    for class_id, labels in rare_labels.items():
        class_boxes = {}
        for label in labels:
            face_indices = np.flatnonzero(face_labels == int(label))
            if not face_indices.size:
                continue
            points = vertices[triangles[face_indices].reshape(-1)]
            class_boxes[int(label)] = (
                points.min(axis=0).astype(np.float32),
                points.max(axis=0).astype(np.float32),
            )
        if class_boxes:
            output[int(class_id)] = class_boxes
    return output


def _capture_shortlist(
    loader: SceneLoader,
    scan_id: str,
    boxes: Mapping[int, Mapping[int, tuple[np.ndarray, np.ndarray]]],
    excluded_capture_ids: set[str],
    distances: Mapping[int, float],
    orientations_per_capture: int,
) -> dict[int, list[dict]]:
    poses = loader.load_camera_poses(scan_id)
    groups: MutableMapping[str, list[Any]] = defaultdict(list)
    for frame in poses.frames:
        groups[capture_id(frame.color_filename)].append(frame)
    source = loader.get_color_image(scan_id, poses.frames[0].color_filename, mode="RGB")
    width, height = source.size
    by_class: dict[int, list[dict]] = {class_id: [] for class_id in boxes}
    for capture, frames in sorted(groups.items()):
        if capture in excluded_capture_ids:
            continue
        position = np.mean(
            [frame.c2w[:3, 3].astype(np.float32) for frame in frames], axis=0
        )
        for class_id, class_boxes in boxes.items():
            close = []
            for label, (lower, upper) in class_boxes.items():
                distance = point_box_distance(position, lower, upper)
                if distance <= float(distances[class_id]):
                    close.append((label, lower, upper, distance))
            if not close:
                continue
            frame_scores = []
            for frame in frames:
                object_scores = [
                    (
                        orientation_score(frame, lower, upper, width, height),
                        int(label),
                        float(distance),
                    )
                    for label, lower, upper, distance in close
                ]
                score, label, distance = max(
                    object_scores, key=lambda item: (item[0], -item[2], -item[1])
                )
                frame_scores.append(
                    {
                        "image_id": Path(frame.color_filename).name,
                        "score": float(score),
                        "label": label,
                        "distance": distance,
                    }
                )
            frame_scores.sort(
                key=lambda row: (-row["score"], row["distance"], row["image_id"])
            )
            by_class[class_id].append(
                {
                    "capture_id": capture,
                    "position": [float(x) for x in position],
                    "intended_label": int(frame_scores[0]["label"]),
                    "distance": float(frame_scores[0]["distance"]),
                    "views": frame_scores[:orientations_per_capture],
                }
            )
    return by_class


def _diverse_shortlist(rows: Sequence[dict]) -> list[dict]:
    """Round-robin physical labels, then favor separated camera centers."""
    remaining = [dict(row) for row in rows]
    selected: list[dict] = []
    used_labels: Counter[int] = Counter()
    while remaining:
        if not selected:
            index = min(
                range(len(remaining)),
                key=lambda i: (
                    remaining[i]["distance"],
                    -remaining[i]["views"][0]["score"],
                    remaining[i]["capture_id"],
                ),
            )
        else:
            selected_positions = np.asarray(
                [row["position"] for row in selected], dtype=np.float32
            )
            scored = []
            for i, row in enumerate(remaining):
                position = np.asarray(row["position"], dtype=np.float32)
                separation = float(
                    np.linalg.norm(selected_positions - position, axis=1).min()
                )
                scored.append(
                    (
                        -used_labels[int(row["intended_label"])],
                        min(separation, 3.0),
                        -row["distance"],
                        row["views"][0]["score"],
                        row["capture_id"],
                        i,
                    )
                )
            index = max(scored)[-1]
        row = remaining.pop(index)
        selected.append(row)
        used_labels[int(row["intended_label"])] += 1
    return selected


def _candidate_public(
    scan_id: str,
    image_id: str,
    image_path: Path,
    mask_path: Path,
    objects: Sequence[dict],
    width: int,
    height: int,
    source_type: str,
) -> dict:
    classes = sorted({int(obj["mpcat40"]) for obj in objects})
    rare = sorted(set(classes) & set(RARE_CLASSES))
    return {
        "task_id": f"{scan_id}__{Path(image_id).stem}",
        "scene_id": scan_id,
        "image_id": image_id,
        "capture_id": capture_id(image_id),
        "display_size": [width, height],
        "original_size": [width, height],
        "scale": 1.0,
        "classes": classes,
        "n_objects": len(objects),
        "target_pixels": int(sum(int(obj["n_px"]) for obj in objects)),
        "objects": [_public_object(obj) for obj in objects],
        "source_image": str(image_path),
        "source_mask": str(mask_path),
        "source_type": source_type,
        "rare_classes": rare,
        "rare_pixels": {
            str(class_id): sum(
                int(obj["n_px"])
                for obj in objects
                if int(obj["mpcat40"]) == class_id
            )
            for class_id in RARE_CLASSES
        },
        "rare_labels": {
            str(class_id): sorted(
                int(obj["segment_id"])
                for obj in objects
                if int(obj["mpcat40"]) == class_id
            )
            for class_id in RARE_CLASSES
        },
    }


def _materialize_raw_candidate(
    loader: SceneLoader,
    projector: LabelProjector,
    scan_id: str,
    image_id: str,
    targets: Mapping[int, str],
    min_pixels: int,
    candidate_root: Path,
) -> dict | None:
    label_map = projector.project_labels_to_image(scan_id, image_id, chunk_rows=64)
    class_map = label_to_mpcat_map(
        label_map, loader.load_label_to_mpcat40(scan_id)
    )
    objects = extract_objects(class_map, label_map, targets, min_pixels)
    if not any(
        int(obj["mpcat40"]) in RARE_CLASSES and int(obj["n_px"]) >= min_pixels
        for obj in objects
    ):
        return None
    poses = loader.load_camera_poses(scan_id)
    frame = poses.frame_by_image_id(image_id)
    source = loader.scene_paths(scan_id).scan_dir / poses.color_directory / Path(
        frame.color_filename
    ).name
    image = cv2.imread(str(source), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"unreadable source image: {source}")
    height, width = image.shape[:2]
    if label_map.shape != (height, width):
        raise ValueError(f"projection/image size mismatch for {scan_id}/{image_id}")
    task_id = f"{scan_id}__{Path(image_id).stem}"
    final_dir = candidate_root / task_id
    if final_dir.is_dir():
        cached = final_dir / "candidate.json"
        if cached.is_file():
            return load_json(cached)
        raise ValueError(f"incomplete cached candidate: {final_dir}")
    stage = Path(
        tempfile.mkdtemp(prefix=f".{task_id}-", dir=candidate_root)
    )
    try:
        shutil.copy2(source, stage / "image.jpg")
        packed = pack_target_mask(label_map, class_map, objects)
        if not cv2.imwrite(str(stage / "seg.png"), packed):
            raise RuntimeError(f"could not write packed mask for {task_id}")
        candidate = _candidate_public(
            scan_id,
            Path(image_id).name,
            stage / "image.jpg",
            stage / "seg.png",
            objects,
            width,
            height,
            "raw_projection",
        )
        candidate["source_image"] = str(final_dir / "image.jpg")
        candidate["source_mask"] = str(final_dir / "seg.png")
        atomic_write_json(stage / "candidate.json", candidate)
        os.replace(stage, final_dir)
        return candidate
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def discover_scene(job: dict) -> dict:
    """Process one scene. Suitable for ProcessPoolExecutor."""
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    scan_id = str(job["scan_id"])
    scene_manifest = Path(job["scene_manifest"])
    expected_key = str(job["cache_key"])
    if scene_manifest.is_file():
        cached = load_json(scene_manifest)
        if cached.get("cache_key") == expected_key and cached.get("status") == "complete":
            return cached
    started = time.monotonic()
    try:
        scans_root = Path(job["scans_root"])
        loader = SceneLoader(scans_root)
        rare_labels = actual_rare_labels(scans_root, scan_id)
        boxes = _rare_boxes(loader, scan_id, rare_labels)
        shortlist = _capture_shortlist(
            loader,
            scan_id,
            boxes,
            set(job["excluded_capture_ids"]),
            {int(k): float(v) for k, v in job["distances"].items()},
            int(job["orientations_per_capture"]),
        )
        projector = LabelProjector(loader)
        mapping = loader.load_label_to_mpcat40(scan_id)
        accepted: list[dict] = []
        used_captures: set[str] = set()
        attempts: Counter[int] = Counter()
        low_width, low_height = map(int, job["low_resolution"])
        min_pixels = int(job["min_pixels"])
        source = loader.get_color_image(
            scan_id,
            loader.load_camera_poses(scan_id).frames[0].color_filename,
            mode="RGB",
        )
        source_width, source_height = source.size
        low_threshold = max(
            1,
            int(
                math.floor(
                    min_pixels
                    * (low_width * low_height)
                    / (source_width * source_height)
                    * float(job["low_threshold_fraction"])
                )
            ),
        )
        per_class_pool = {
            int(k): int(v) for k, v in job["per_class_pool"].items()
        }
        for class_id in RARE_CLASSES:
            if class_id not in shortlist:
                continue
            for row in _diverse_shortlist(shortlist[class_id]):
                if (
                    sum(class_id in c["rare_classes"] for c in accepted)
                    >= per_class_pool[class_id]
                ):
                    break
                capture = str(row["capture_id"])
                if capture in used_captures:
                    continue
                best_view = None
                for view in row["views"]:
                    attempts[class_id] += 1
                    low_labels = _scaled_label_projection(
                        projector,
                        scan_id,
                        str(view["image_id"]),
                        low_width,
                        low_height,
                    )
                    low_classes = label_to_mpcat_map(low_labels, mapping)
                    count = int(np.count_nonzero(low_classes == class_id))
                    if count >= low_threshold:
                        score = (
                            count,
                            float(view["score"]),
                            -float(view["distance"]),
                            str(view["image_id"]),
                        )
                        if best_view is None or score > best_view[0]:
                            best_view = (score, view)
                if best_view is None:
                    continue
                candidate = _materialize_raw_candidate(
                    loader,
                    projector,
                    scan_id,
                    str(best_view[1]["image_id"]),
                    {int(k): str(v) for k, v in job["targets"].items()},
                    min_pixels,
                    Path(job["candidate_root"]),
                )
                if candidate is None or class_id not in candidate["rare_classes"]:
                    continue
                candidate["discovery"] = {
                    "intended_class": class_id,
                    "intended_label": int(row["intended_label"]),
                    "aabb_distance_m": float(row["distance"]),
                    "camera_position": row["position"],
                    "low_resolution": [low_width, low_height],
                    "low_rare_pixels": int(best_view[0][0]),
                }
                atomic_write_json(
                    Path(candidate["source_image"]).parent / "candidate.json",
                    candidate,
                )
                accepted.append(candidate)
                used_captures.add(capture)
        result = {
            "cache_key": expected_key,
            "status": "complete",
            "scene_id": scan_id,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "shortlisted_captures": {
                str(class_id): len(shortlist.get(class_id, []))
                for class_id in RARE_CLASSES
            },
            "lowres_attempts": {str(k): attempts[k] for k in RARE_CLASSES},
            "candidates": accepted,
        }
        atomic_write_json(scene_manifest, result)
        return result
    except Exception as exc:  # noqa: BLE001
        return {
            "cache_key": expected_key,
            "status": "error",
            "scene_id": scan_id,
            "error": f"{type(exc).__name__}: {exc}",
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "candidates": [],
        }


def discover_raw_candidates(
    site: Path,
    scans_root: Path,
    targets: Mapping[int, str],
    parent_build_id: str,
    excluded_captures: set[tuple[str, str]],
    min_pixels: int,
    distances: Mapping[int, float],
    low_resolution: tuple[int, int],
    low_threshold_fraction: float,
    orientations_per_capture: int,
    per_class_pool: Mapping[int, int],
    workers: int,
    cache_parent: Path,
    only_scenes: set[str] | None = None,
) -> tuple[list[dict], dict]:
    settings = {
        "algorithm_version": ALGORITHM_VERSION,
        "parent_build_id": parent_build_id,
        "scans_root": str(scans_root.resolve()),
        "targets": {str(k): v for k, v in targets.items()},
        "min_pixels": min_pixels,
        "distances": {str(k): float(distances[k]) for k in RARE_CLASSES},
        "low_resolution": list(low_resolution),
        "low_threshold_fraction": low_threshold_fraction,
        "orientations_per_capture": orientations_per_capture,
        "per_class_pool": {str(k): int(per_class_pool[k]) for k in RARE_CLASSES},
        "excluded_captures_sha256": canonical_hash(sorted(excluded_captures)),
    }
    cache_key = canonical_hash(settings)[:20]
    cache_root = cache_parent / cache_key
    candidate_root = cache_root / "candidates"
    scene_root = cache_root / "scenes"
    candidate_root.mkdir(parents=True, exist_ok=True)
    scene_root.mkdir(parents=True, exist_ok=True)
    atomic_write_json(cache_root / "settings.json", settings)

    scenes = rare_scene_ids(scans_root)
    if only_scenes is not None:
        scenes = [scene for scene in scenes if scene in only_scenes]
        unknown = sorted(only_scenes - set(scenes))
        if unknown:
            raise ValueError(f"requested scenes have no raw rare annotations: {unknown}")
    excluded_by_scene: MutableMapping[str, set[str]] = defaultdict(set)
    for scene_id, capture in excluded_captures:
        excluded_by_scene[scene_id].add(capture)
    jobs = []
    for scene_id in scenes:
        jobs.append(
            {
                "scan_id": scene_id,
                "scans_root": str(scans_root),
                "targets": {str(k): v for k, v in targets.items()},
                "excluded_capture_ids": sorted(excluded_by_scene[scene_id]),
                "distances": {str(k): distances[k] for k in RARE_CLASSES},
                "low_resolution": list(low_resolution),
                "low_threshold_fraction": low_threshold_fraction,
                "orientations_per_capture": orientations_per_capture,
                "per_class_pool": {
                    str(k): int(per_class_pool[k]) for k in RARE_CLASSES
                },
                "min_pixels": min_pixels,
                "candidate_root": str(candidate_root),
                "scene_manifest": str(scene_root / f"{scene_id}.json"),
                "cache_key": cache_key,
            }
        )

    print(
        f"raw discovery: {len(jobs)} rare scenes, {workers} workers, "
        f"cache {cache_root}",
        flush=True,
    )
    results = []
    if workers == 1:
        for index, job in enumerate(jobs, 1):
            result = discover_scene(job)
            results.append(result)
            print(
                f"  [{index}/{len(jobs)}] {result['scene_id']}: "
                f"{result['status']}, {len(result['candidates'])} candidates, "
                f"{result['elapsed_seconds']:.1f}s",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            future_to_scene = {
                executor.submit(discover_scene, job): job["scan_id"] for job in jobs
            }
            for index, future in enumerate(as_completed(future_to_scene), 1):
                scene_id = future_to_scene[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    result = {
                        "status": "error",
                        "scene_id": scene_id,
                        "error": f"worker failure: {type(exc).__name__}: {exc}",
                        "elapsed_seconds": 0.0,
                        "candidates": [],
                    }
                results.append(result)
                print(
                    f"  [{index}/{len(jobs)}] {scene_id}: "
                    f"{result['status']}, {len(result['candidates'])} candidates, "
                    f"{result['elapsed_seconds']:.1f}s",
                    flush=True,
                )

    errors = {
        result["scene_id"]: result.get("error", "unknown error")
        for result in results
        if result.get("status") != "complete"
    }
    for scene_id, error in sorted(errors.items()):
        print(f"  warning: {scene_id}: {error}", flush=True)
    candidates = [
        candidate
        for result in results
        if result.get("status") == "complete"
        for candidate in result["candidates"]
    ]
    diagnostics = {
        "cache_key": cache_key,
        "cache_root": str(cache_root),
        "n_scenes": len(scenes),
        "n_complete_scenes": len(results) - len(errors),
        "errors": errors,
        "raw_candidates": len(candidates),
    }
    return candidates, diagnostics


def deduplicate_candidates(
    rows: Sequence[dict],
    excluded_captures: set[tuple[str, str]],
) -> list[dict]:
    """Prefer the existing packed cache when two sources contain one capture."""
    ordered = sorted(
        rows,
        key=lambda row: (
            0 if row.get("source_type") == "projected_cache" else 1,
            row["scene_id"],
            row["capture_id"],
            row["image_id"],
        ),
    )
    output = []
    seen_tasks = set()
    seen_captures = set(excluded_captures)
    for row in ordered:
        task_id = str(row["task_id"])
        key = (str(row["scene_id"]), str(row["capture_id"]))
        if task_id in seen_tasks or key in seen_captures:
            continue
        if not set(map(int, row["rare_classes"])) & set(RARE_CLASSES):
            continue
        output.append(row)
        seen_tasks.add(task_id)
        seen_captures.add(key)
    return output


def select_additions(
    candidates: Sequence[dict],
    n_additions: int,
    minimum_by_class: Mapping[int, int],
    max_added_per_scene: int,
) -> list[dict]:
    if n_additions <= 0 or max_added_per_scene <= 0:
        raise ValueError("n_additions and max_added_per_scene must be positive")
    if any(value < 0 for value in minimum_by_class.values()):
        raise ValueError("rare-class minima cannot be negative")
    selected: list[dict] = []
    selected_ids: set[str] = set()
    scene_counts: Counter[str] = Counter()
    class_counts: Counter[int] = Counter()
    class_scenes: MutableMapping[int, set[str]] = defaultdict(set)
    physical_labels: set[tuple[str, int, int]] = set()
    positions_by_scene: MutableMapping[str, list[np.ndarray]] = defaultdict(list)

    def eligible(row: dict) -> bool:
        return (
            row["task_id"] not in selected_ids
            and scene_counts[str(row["scene_id"])] < max_added_per_scene
        )

    def position_separation(row: dict) -> float:
        discovery = row.get("discovery")
        position = discovery.get("camera_position") if isinstance(discovery, dict) else None
        if not isinstance(position, list) or len(position) != 3:
            return 0.0
        previous = positions_by_scene[str(row["scene_id"])]
        if not previous:
            return 3.0
        point = np.asarray(position, dtype=np.float32)
        return min(
            3.0,
            float(min(np.linalg.norm(point - other) for other in previous)),
        )

    def score(row: dict, wanted: int | None) -> tuple:
        scene = str(row["scene_id"])
        labels = [
            (scene, class_id, int(label))
            for class_id in RARE_CLASSES
            for label in row["rare_labels"].get(str(class_id), [])
        ]
        wanted_pixels = (
            int(row["rare_pixels"].get(str(wanted), 0)) if wanted is not None else 0
        )
        blinds_pixels = int(row["rare_pixels"].get("32", 0))
        new_wanted_scene = (
            1 if wanted is not None and scene not in class_scenes[wanted] else 0
        )
        return (
            new_wanted_scene,
            sum(label not in physical_labels for label in labels),
            -scene_counts[scene],
            position_separation(row),
            len(row["rare_classes"]),
            math.log1p(wanted_pixels),
            math.log1p(blinds_pixels),
            int(row["n_objects"]),
            int(row["target_pixels"]),
            str(row["scene_id"]),
            str(row["image_id"]),
        )

    def add(row: dict) -> None:
        selected.append(row)
        selected_ids.add(str(row["task_id"]))
        scene = str(row["scene_id"])
        scene_counts[scene] += 1
        for class_id in set(map(int, row["rare_classes"])):
            class_counts[class_id] += 1
            class_scenes[class_id].add(scene)
            for label in row["rare_labels"].get(str(class_id), []):
                physical_labels.add((scene, class_id, int(label)))
        discovery = row.get("discovery")
        position = discovery.get("camera_position") if isinstance(discovery, dict) else None
        if isinstance(position, list) and len(position) == 3:
            positions_by_scene[scene].append(np.asarray(position, dtype=np.float32))

    for class_id in RARE_CLASSES:
        required = int(minimum_by_class.get(class_id, 0))
        while class_counts[class_id] < required:
            pool = [
                row
                for row in candidates
                if eligible(row) and class_id in set(map(int, row["rare_classes"]))
            ]
            if not pool:
                available = sum(
                    class_id in set(map(int, row["rare_classes"]))
                    for row in candidates
                )
                raise ValueError(
                    f"cannot meet minimum {required} for class {class_id}; "
                    f"selected {class_counts[class_id]}, candidate pool {available}"
                )
            add(max(pool, key=lambda row: score(row, class_id)))
            if len(selected) > n_additions:
                raise ValueError(
                    "rare-class minima require more than the requested additions"
                )

    while len(selected) < n_additions:
        pool = [row for row in candidates if eligible(row)]
        if not pool:
            raise ValueError(
                f"only {len(selected)} candidates fit the scene/capture constraints; "
                f"requested {n_additions}"
            )
        # Once hard minima are met, continue favoring blinds because it is much
        # rarer in the parent build.
        add(max(pool, key=lambda row: score(row, 32)))

    if len(selected) != n_additions:
        raise AssertionError("selector did not produce the requested exact size")
    for class_id, minimum in minimum_by_class.items():
        if class_counts[class_id] < minimum:
            raise AssertionError(f"class {class_id} minimum was lost")
    return selected


def public_task(candidate: Mapping[str, Any]) -> dict:
    return {
        "task_id": candidate["task_id"],
        "scene_id": candidate["scene_id"],
        "image_id": candidate["image_id"],
        "capture_id": candidate["capture_id"],
        "display_size": candidate["display_size"],
        "original_size": candidate["original_size"],
        "scale": candidate["scale"],
        "n_objects": candidate["n_objects"],
        "classes": candidate["classes"],
        "objects": [_public_object(obj) for obj in candidate["objects"]],
    }


def coverage_for(tasks: Sequence[dict], targets: Mapping[int, str]) -> dict:
    image_counts: Counter[int] = Counter()
    object_counts: Counter[int] = Counter()
    scene_counts: Counter[str] = Counter()
    for task in tasks:
        scene_counts[str(task["scene_id"])] += 1
        image_counts.update(set(map(int, task["classes"])))
        object_counts.update(int(obj["mpcat40"]) for obj in task["objects"])
    return {
        "images_by_class": {str(k): image_counts[k] for k in targets},
        "objects_by_class": {str(k): object_counts[k] for k in targets},
        "images_by_scene": dict(sorted(scene_counts.items())),
    }


def added_coverage(selected: Sequence[dict]) -> dict:
    image_counts: Counter[int] = Counter()
    object_counts: Counter[int] = Counter()
    scene_counts: Counter[str] = Counter()
    physical: MutableMapping[int, set[tuple[str, int]]] = defaultdict(set)
    sources: Counter[str] = Counter()
    for row in selected:
        scene = str(row["scene_id"])
        scene_counts[scene] += 1
        image_counts.update(set(map(int, row["classes"])))
        object_counts.update(int(obj["mpcat40"]) for obj in row["objects"])
        sources[str(row["source_type"])] += 1
        for class_id in RARE_CLASSES:
            for label in row["rare_labels"].get(str(class_id), []):
                physical[class_id].add((scene, int(label)))
    return {
        "images_by_class": {str(k): image_counts[k] for k in RARE_CLASSES},
        "objects_by_class": {str(k): object_counts[k] for k in RARE_CLASSES},
        "scenes_by_class": {
            str(k): len(
                {
                    str(row["scene_id"])
                    for row in selected
                    if k in set(map(int, row["classes"]))
                }
            )
            for k in RARE_CLASSES
        },
        "physical_labels_by_class": {
            str(k): len(physical[k]) for k in RARE_CLASSES
        },
        "images_by_scene": dict(sorted(scene_counts.items())),
        "sources": dict(sorted(sources.items())),
    }


def build_payloads(
    parent_tasks: dict,
    parent_catalogue: dict,
    parent_preannotations: dict,
    selected: Sequence[dict],
    targets: Mapping[int, str],
    parent_assets_sha256: str,
    min_pixels: int,
    minimum_by_class: Mapping[int, int],
    max_added_per_scene: int,
    source_site: Path,
    scans_root: Path,
    workbook: Path,
    discovery: dict,
) -> tuple[dict, dict, dict]:
    parent_rows = parent_tasks["tasks"]
    parent_rows_sha256 = task_rows_hash(parent_rows)
    source_assets = [
        {
            "task_id": row["task_id"],
            "image_sha256": sha256_file(Path(row["source_image"])),
            "seg_sha256": sha256_file(Path(row["source_mask"])),
            "source_type": row["source_type"],
        }
        for row in selected
    ]
    identity = {
        "schema": EXPANSION_SCHEMA,
        "algorithm_version": ALGORITHM_VERSION,
        "parent_build_id": parent_tasks["build_id"],
        "parent_tasks_sha256": parent_rows_sha256,
        "parent_assets_sha256": parent_assets_sha256,
        "added_source_assets": source_assets,
        "min_object_pixels": min_pixels,
        "minimum_images_by_class": {
            str(k): int(minimum_by_class[k]) for k in RARE_CLASSES
        },
        "max_added_per_scene": max_added_per_scene,
        "workbook_sha256": sha256_file(workbook),
    }
    build_id = canonical_hash(identity)[:20]
    new_rows = [public_task(row) for row in selected]
    all_rows = copy.deepcopy(parent_rows) + new_rows
    addition_stats = added_coverage(selected)
    tasks_payload = copy.deepcopy(parent_tasks)
    tasks_payload.update(
        {
            "build_id": build_id,
            "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "n_tasks": len(all_rows),
            "n_scenes": len({str(row["scene_id"]) for row in all_rows}),
            "coverage": coverage_for(all_rows, targets),
            "lineage": {
                "parent_build_id": parent_tasks["build_id"],
                "parent_task_count": len(parent_rows),
                "parent_tasks_sha256": parent_rows_sha256,
                "parent_assets_sha256": parent_assets_sha256,
                "retained_task_rows_unchanged": True,
                "retained_assets_byte_identical": True,
            },
            "expansion": {
                "schema": EXPANSION_SCHEMA,
                "algorithm_version": ALGORITHM_VERSION,
                "n_added": len(new_rows),
                "rare_classes": [
                    {"mpcat40": 32, "name": targets[32]},
                    {"mpcat40": 21, "name": targets[21]},
                ],
                "min_object_pixels": min_pixels,
                "minimum_images_by_class": {
                    str(k): int(minimum_by_class[k]) for k in RARE_CLASSES
                },
                "max_added_per_scene": max_added_per_scene,
                "unique_capture_positions": True,
                "source_site": str(source_site),
                "scans_root": str(scans_root),
                "workbook": str(workbook),
                "workbook_sha256": identity["workbook_sha256"],
                "source_assets_sha256": canonical_hash(source_assets),
                "coverage": addition_stats,
                "discovery": discovery,
            },
            "tasks": all_rows,
        }
    )
    catalogue = copy.deepcopy(parent_catalogue)
    catalogue["build_id"] = build_id
    preannotations = copy.deepcopy(parent_preannotations)
    preannotations["build_id"] = build_id
    return tasks_payload, catalogue, preannotations


def write_new_task(
    data_root: Path,
    candidate: Mapping[str, Any],
    build_id: str,
) -> None:
    task = public_task(candidate)
    task_dir = data_root / str(task["task_id"])
    if task_dir.exists():
        raise FileExistsError(f"new task collides with retained task: {task['task_id']}")
    task_dir.mkdir()
    shutil.copy2(candidate["source_image"], task_dir / "image.jpg")
    _write_target_mask(
        Path(candidate["source_mask"]), task_dir / "seg.png", task["objects"]
    )
    meta = {
        "schema": TASK_SCHEMA,
        "build_id": build_id,
        "task_id": task["task_id"],
        "scene_id": task["scene_id"],
        "image_id": task["image_id"],
        "capture_id": task["capture_id"],
        "display_size": task["display_size"],
        "original_size": task["original_size"],
        "scale": task["scale"],
        "objects": task["objects"],
    }
    atomic_write_json(task_dir / "meta.json", meta)


def snapshot_still_matches(
    site: Path,
    expected_manifest_hashes: Mapping[str, str],
    expected_assets_hash: str,
    task_ids: Sequence[str],
) -> None:
    current = {
        name: sha256_file(site / name) for name in expected_manifest_hashes
    }
    if current != dict(expected_manifest_hashes):
        raise RuntimeError("live parent manifests changed during discovery; refusing install")
    if tree_digest(site / "data", task_ids) != expected_assets_hash:
        raise RuntimeError("live parent assets changed during discovery; refusing install")


def stage_build(
    site: Path,
    parent_tasks: dict,
    selected: Sequence[dict],
    tasks_payload: dict,
    catalogue: dict,
    preannotations: dict,
    parent_assets_sha256: str,
) -> Path:
    stage = Path(
        tempfile.mkdtemp(prefix=".rare-expansion-build-", dir=site.parent)
    )
    try:
        shutil.copytree(
            site / "data",
            stage / "data",
            copy_function=os.link,
        )
        parent_ids = [str(row["task_id"]) for row in parent_tasks["tasks"]]
        if tree_digest(stage / "data", parent_ids) != parent_assets_sha256:
            raise RuntimeError("retained assets changed while staging")
        for index, candidate in enumerate(selected, 1):
            write_new_task(stage / "data", candidate, tasks_payload["build_id"])
            if index % 25 == 0:
                print(f"  staged {index}/{len(selected)} additions", flush=True)
        for name, payload in (
            ("tasks.json", tasks_payload),
            ("catalogue.json", catalogue),
            ("preannotations.json", preannotations),
        ):
            atomic_write_json(stage / name, payload)
        if tasks_payload["tasks"][: len(parent_tasks["tasks"])] != parent_tasks["tasks"]:
            raise AssertionError("staged build changed a retained task row")
        if tree_digest(stage / "data", parent_ids) != parent_assets_sha256:
            raise AssertionError("staged build changed a retained asset")
        return stage
    except Exception:
        shutil.rmtree(stage)
        raise


def install_stage(
    site: Path,
    stage: Path,
    parent_tasks: dict,
    expected_manifest_hashes: Mapping[str, str],
    parent_assets_sha256: str,
) -> None:
    managed = ("data", "tasks.json", "catalogue.json", "preannotations.json")
    parent_ids = [str(row["task_id"]) for row in parent_tasks["tasks"]]
    snapshot_still_matches(
        site, expected_manifest_hashes, parent_assets_sha256, parent_ids
    )
    backup = Path(
        tempfile.mkdtemp(prefix=".rare-expansion-backup-", dir=site)
    )
    moved: list[str] = []
    installed: list[str] = []
    try:
        for name in managed:
            os.replace(site / name, backup / name)
            moved.append(name)
        for name in managed:
            os.replace(stage / name, site / name)
            installed.append(name)
        live_tasks = load_json(site / "tasks.json")
        if live_tasks["tasks"][: len(parent_ids)] != parent_tasks["tasks"]:
            raise AssertionError("installed build changed a retained task row")
        if tree_digest(site / "data", parent_ids) != parent_assets_sha256:
            raise AssertionError("installed build changed retained asset bytes")
    except Exception as exc:
        rollback_errors = []
        for name in reversed(installed):
            path = site / name
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.exists():
                    path.unlink()
            except Exception as rollback_exc:  # noqa: BLE001
                rollback_errors.append(f"remove {name}: {rollback_exc}")
        for name in moved:
            try:
                os.replace(backup / name, site / name)
            except Exception as rollback_exc:  # noqa: BLE001
                rollback_errors.append(f"restore {name}: {rollback_exc}")
        if rollback_errors:
            raise RuntimeError(
                f"install failed ({exc}); rollback also failed: "
                + "; ".join(rollback_errors)
                + f"; backup retained at {backup}"
            ) from exc
        shutil.rmtree(backup)
        raise
    else:
        shutil.rmtree(backup)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="append diverse mirror/blinds images to an object-task build"
    )
    parser.add_argument("--site", type=Path, default=HERE.parent)
    parser.add_argument(
        "--source-site", type=Path, default=PROJECT_ROOT / "new" / "annotation"
    )
    parser.add_argument(
        "--scans-root",
        type=Path,
        default=PROJECT_ROOT / "matterport3d" / "dataset" / "v1" / "scans",
    )
    parser.add_argument("--workbook", type=Path, default=PROJECT_ROOT / "material.xlsx")
    parser.add_argument("--n-additions", type=int, default=120)
    parser.add_argument("--min-blinds", type=int, default=72)
    parser.add_argument("--min-mirrors", type=int, default=48)
    parser.add_argument("--min-object-px", type=int, default=1500)
    parser.add_argument("--max-added-per-scene", type=int, default=8)
    parser.add_argument("--blinds-distance-m", type=float, default=8.0)
    parser.add_argument("--mirror-distance-m", type=float, default=5.0)
    parser.add_argument("--low-width", type=int, default=160)
    parser.add_argument("--low-height", type=int, default=128)
    parser.add_argument("--low-threshold-fraction", type=float, default=0.0)
    parser.add_argument("--orientations-per-capture", type=int, default=18)
    parser.add_argument("--pool-blinds-per-scene", type=int, default=12)
    parser.add_argument("--pool-mirrors-per-scene", type=int, default=3)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--expected-parent-tasks", type=int, default=500)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="default: SITE/.rare-expansion-cache",
    )
    parser.add_argument(
        "--scenes",
        default="",
        help="optional comma-separated raw scene ids for a bounded diagnostic run",
    )
    parser.add_argument("--skip-raw", action="store_true")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="install the fully staged expansion; otherwise live files are untouched",
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    positive = {
        "n-additions": args.n_additions,
        "min-object-px": args.min_object_px,
        "max-added-per-scene": args.max_added_per_scene,
        "workers": args.workers,
        "low-width": args.low_width,
        "low-height": args.low_height,
        "orientations-per-capture": args.orientations_per_capture,
        "pool-blinds-per-scene": args.pool_blinds_per_scene,
        "pool-mirrors-per-scene": args.pool_mirrors_per_scene,
    }
    invalid = [name for name, value in positive.items() if value <= 0]
    if invalid:
        raise ValueError("positive values required for: " + ", ".join(invalid))
    if args.min_blinds < 0 or args.min_mirrors < 0:
        raise ValueError("rare-class minima cannot be negative")
    if args.min_blinds > args.n_additions or args.min_mirrors > args.n_additions:
        raise ValueError("a per-class minimum cannot exceed n-additions")
    if args.blinds_distance_m <= 0 or args.mirror_distance_m <= 0:
        raise ValueError("distance limits must be positive")
    if not 0.0 <= args.low_threshold_fraction <= 1.0:
        raise ValueError("low-threshold-fraction must be in [0,1]")
    if args.orientations_per_capture > 18:
        raise ValueError("Matterport has only 18 orientations per capture")


def main() -> int:
    args = parse_args()
    try:
        validate_args(args)
        site = args.site.resolve()
        source_site = args.source_site.resolve()
        scans_root = args.scans_root.resolve()
        workbook = args.workbook.resolve()
        parent_tasks, parent_catalogue, parent_preannotations, manifest_hashes = (
            validate_parent(site)
        )
        if parent_tasks.get("expansion"):
            raise ValueError(
                "this build already has an expansion; refusing an accidental second append"
            )
        if (
            args.expected_parent_tasks > 0
            and len(parent_tasks["tasks"]) != args.expected_parent_tasks
        ):
            raise ValueError(
                f"expected {args.expected_parent_tasks} parent tasks, "
                f"found {len(parent_tasks['tasks'])}"
            )
        targets = load_target_classes(workbook)
        for class_id in RARE_CLASSES:
            if class_id not in targets:
                raise ValueError(f"workbook does not contain rare class {class_id}")
        parent_ids = [str(row["task_id"]) for row in parent_tasks["tasks"]]
        parent_assets_sha256 = tree_digest(site / "data", parent_ids)
        excluded_captures = {
            (str(row["scene_id"]), str(row["capture_id"]))
            for row in parent_tasks["tasks"]
        }

        print(
            f"parent {parent_tasks['build_id']}: {len(parent_ids)} tasks; "
            f"retained asset digest {parent_assets_sha256[:16]}...",
            flush=True,
        )
        print(f"scanning projected cache {source_site} ...", flush=True)
        cached = cached_rare_candidates(
            source_site, targets, args.min_object_px, excluded_captures
        )
        print(
            f"cache contributes {len(cached)} unused rare captures "
            f"({sum(32 in row['rare_classes'] for row in cached)} blinds, "
            f"{sum(21 in row['rare_classes'] for row in cached)} mirror)",
            flush=True,
        )

        raw: list[dict] = []
        discovery: dict = {
            "skipped_raw": True,
            "raw_candidates": 0,
        }
        if not args.skip_raw:
            requested_scenes = {
                item.strip()
                for item in args.scenes.split(",")
                if item.strip()
            } or None
            cache_parent = (
                args.cache_dir.resolve()
                if args.cache_dir is not None
                else site / ".rare-expansion-cache"
            )
            raw, discovery = discover_raw_candidates(
                site=site,
                scans_root=scans_root,
                targets=targets,
                parent_build_id=parent_tasks["build_id"],
                excluded_captures=excluded_captures,
                min_pixels=args.min_object_px,
                distances={
                    32: args.blinds_distance_m,
                    21: args.mirror_distance_m,
                },
                low_resolution=(args.low_width, args.low_height),
                low_threshold_fraction=args.low_threshold_fraction,
                orientations_per_capture=args.orientations_per_capture,
                per_class_pool={
                    32: args.pool_blinds_per_scene,
                    21: args.pool_mirrors_per_scene,
                },
                workers=args.workers,
                cache_parent=cache_parent,
                only_scenes=requested_scenes,
            )
        candidates = deduplicate_candidates(
            [*cached, *raw], excluded_captures
        )
        print(
            f"eligible unique pool: {len(candidates)} captures, "
            f"{sum(32 in row['rare_classes'] for row in candidates)} blinds, "
            f"{sum(21 in row['rare_classes'] for row in candidates)} mirror",
            flush=True,
        )
        selected = select_additions(
            candidates,
            args.n_additions,
            {32: args.min_blinds, 21: args.min_mirrors},
            args.max_added_per_scene,
        )
        stats = added_coverage(selected)
        print(
            f"selected {len(selected)} additions across "
            f"{len(stats['images_by_scene'])} scenes",
            flush=True,
        )
        for class_id in RARE_CLASSES:
            print(
                f"  {targets[class_id]}: "
                f"{stats['images_by_class'][str(class_id)]} images, "
                f"{stats['objects_by_class'][str(class_id)]} objects, "
                f"{stats['scenes_by_class'][str(class_id)]} scenes, "
                f"{stats['physical_labels_by_class'][str(class_id)]} "
                "physical labels",
                flush=True,
            )
        tasks_payload, catalogue, preannotations = build_payloads(
            parent_tasks,
            parent_catalogue,
            parent_preannotations,
            selected,
            targets,
            parent_assets_sha256,
            args.min_object_px,
            {32: args.min_blinds, 21: args.min_mirrors},
            args.max_added_per_scene,
            source_site,
            scans_root,
            workbook,
            discovery,
        )
        print(
            f"new build {tasks_payload['build_id']}: "
            f"{tasks_payload['n_tasks']} total tasks",
            flush=True,
        )
        if not args.apply:
            print("preflight only: live website files were not changed", flush=True)
            return 0

        snapshot_still_matches(
            site, manifest_hashes, parent_assets_sha256, parent_ids
        )
        stage = stage_build(
            site,
            parent_tasks,
            selected,
            tasks_payload,
            catalogue,
            preannotations,
            parent_assets_sha256,
        )
        try:
            install_stage(
                site,
                stage,
                parent_tasks,
                manifest_hashes,
                parent_assets_sha256,
            )
        finally:
            if stage.exists():
                shutil.rmtree(stage)
        print(
            f"installed {tasks_payload['n_tasks']}-task website build at {site}",
            flush=True,
        )
        return 0
    except (FileNotFoundError, ValueError, RuntimeError, AssertionError) as exc:
        print(f"error: {exc}", file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
