"""Raycast labels for Level 2 exposure (A) cells: the geometric cross-check of final-runs protocol 1.6.

Never a reference for any decision. For a marked surface point p (on the Matterport mesh) and a
stated direction, one ray is traced from p back toward the source (d1: straight up; d2: against
the frozen horizontal travel direction; optionally an inclined ray) and the cell is labelled:

  hit            the ray leaves the scene without being stopped
  not_hit        stopped by geometry, by the sealed closure, or the surface faces away
  indeterminate  the answer depends on something the mesh cannot tell (see below)

Scenario handling (as in the prompt's scenario definitions):
  - the boundary closure's mesh faces are removed in both conditions (OPEN: fully open; SEALED: the
    closure is moved to the closed position, which is the inserted polygon)
  - SEALED inserts an opaque polygon spanning the opening (the mid-plane of the boundary object's
    oriented box, perpendicular to its thin horizontal axis). If the annotator marked the closure
    as clear glazing, the polygon lets the direct sun beam through and stops rain; obscured or no
    glazing stops both; unknown glazing makes crossing cells indeterminate
  - markers the annotator placed under slats or lattice: the first overhead element of a d1 ray is
    taken as those slats (sun passes it, rain from above is stopped)

Indeterminate when the ray, before it is decided:
  - crosses a non-boundary window or door (glass or open state not annotated): sun only; rain is
    stopped by either glass or frame, so rain is not_hit
  - first meets a thin element (railing, blinds, curtain, plant, lighting, clothes, beam, shelving)
  - escapes through a mesh hole: a closed boundary-edge loop of hole size whose interior the ray
    crosses (glass missing from the scan, gaps), or, for an indoor marker, an escape that does not
    pass the opening or any window or door (the mesh must be missing a wall or ceiling there)
  - first meets geometry that Matterport's raw labels mark "remove" (spurious scan geometry)
  - the marker lies on the boundary closure itself, or has no 3D point
Holes only matter for escaping rays: a ray that is stopped stays stopped whatever the hole held
(missing glass or an open gap both lead on to the same blocker), so blocked rays keep their label
and record the crossing.

Flags (not labels): grazing incidence, a blocker closer than 10 cm, and edge ambiguity (jittered
origins within 5 cm on the surface give a different label), used to sort disagreements.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

import numpy as np

SCANS = Path("dataset/v1/scans")
THIN = frozenset({"railing", "blinds", "curtain", "plant", "lighting", "clothes", "beam", "shelving"})
GLAZING_UNKNOWN = frozenset({"window", "door"})
CLEAR_GLASS = frozenset({"glass_clear_float", "glass_tempered", "glass_tinted", "glass_curtain_wall"})
FURNITURE = frozenset({"chair", "table", "sofa", "bed", "cabinet", "chest_of_drawers", "stool", "seating",
                       "furniture", "cushion", "counter", "appliances", "tv_monitor", "gym_equipment", "objects",
                       "misc", "towel", "sink", "toilet", "bathtub", "shower", "fireplace", "picture"})
OFFSET = 0.03            # metres along the visible-side normal before casting
GRAZING_OFFSET = 0.10    # larger start offset for grazing rays (e.g. a floor point under a horizontal ray),
                         # so thresholds, rugs and mesh noise right at the surface do not decide the cell
BACKFACE = -0.10         # cos(normal, source direction) below this: the surface faces away
GRAZING = 0.10
NEAR_BLOCKER = 0.10      # metres
OPENING_MARGIN = 0.15    # metres around the opening rectangle for the "left through the opening" test
JITTER_RADIUS = 0.05
HOLE_DIAMETER = (0.10, 8.0)
HOLE_PLANARITY = 0.15    # rms distance to the loop's plane / loop diameter


# ── mesh ──────────────────────────────────────────────────────────────────────
def read_house_mesh(scan, scans=SCANS):
    """MP3D house_segmentations mesh -> vertices (V,3) float32, triangles (F,3) uint32, face object id (F,).

    Object id = semseg group id (= .house object index), reached through fsegs.json's per-face segment."""
    path = Path(scans) / scan / "house_segmentations" / f"{scan}.ply"
    with open(path, "rb") as stream:
        header = []
        while True:
            line = stream.readline().decode("ascii").strip()
            header.append(line)
            if line == "end_header":
                break
        counts = {l.split()[1]: int(l.split()[2]) for l in header if l.startswith("element")}
        vertex = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("nx", "<f4"), ("ny", "<f4"), ("nz", "<f4"),
                           ("tx", "<f4"), ("ty", "<f4"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
        face = np.dtype([("n", "u1"), ("v", "<i4", 3), ("material_id", "<i4"), ("segment_id", "<i4"),
                         ("category_id", "<i4")])
        if "property float nx" not in header or "property int segment_id" not in header:
            raise ValueError(f"Unexpected PLY layout in {path}")
        vertices = np.frombuffer(stream.read(vertex.itemsize * counts["vertex"]), dtype=vertex)
        faces = np.frombuffer(stream.read(face.itemsize * counts["face"]), dtype=face)
    if not (faces["n"] == 3).all():
        raise ValueError("Non-triangle faces")
    xyz = np.stack([vertices["x"], vertices["y"], vertices["z"]], axis=1).astype(np.float32)
    seg_to_obj = {}
    semseg = json.loads((Path(scans) / scan / "house_segmentations" / f"{scan}.semseg.json").read_text())
    for group in semseg["segGroups"]:
        for s in group["segments"]:
            seg_to_obj[int(s)] = int(group["id"])
    # Face -> segment comes from fsegs.json, not the PLY's own segment_id property (they agree on <1%
    # of faces; the semseg groups index the fsegs segments, as the annotation site does).
    fsegs = json.loads((Path(scans) / scan / "house_segmentations" / f"{scan}.fsegs.json").read_text())
    segments = np.asarray(fsegs["segIndices"], dtype=np.int64)
    if len(segments) != len(faces):
        raise ValueError(f"{scan}: fsegs has {len(segments)} entries for {len(faces)} faces")
    unique, inverse = np.unique(segments, return_inverse=True)
    lookup = np.array([seg_to_obj.get(int(s), -1) for s in unique], dtype=np.int64)
    return xyz, faces["v"].astype(np.uint32), lookup[inverse]


@dataclass
class Box:
    """Oriented box: centre, unit axes (rows), half extents."""
    center: np.ndarray
    axes: np.ndarray
    radii: np.ndarray

    def ray_overlap(self, origin, u, t_max, margin=0.0):
        o = self.axes @ (origin - self.center)
        d = self.axes @ u
        r = self.radii + margin
        t0, t1 = 0.0, t_max
        for i in range(3):
            if abs(d[i]) < 1e-12:
                if abs(o[i]) > r[i]:
                    return False
                continue
            a, b = (-r[i] - o[i]) / d[i], (r[i] - o[i]) / d[i]
            t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
            if t0 > t1:
                return False
        return True

    def contains(self, point, margin=0.0):
        return bool(np.all(np.abs(self.axes @ (point - self.center)) <= self.radii + margin))


@dataclass
class Rect:
    """Planar rectangle: centre, unit normal, two in-plane unit axes and their half extents."""
    center: np.ndarray
    normal: np.ndarray
    axes: np.ndarray        # (2, 3)
    radii: np.ndarray       # (2,)

    def ray_t(self, origin, u, margin=0.0):
        denom = float(self.normal @ u)
        if abs(denom) < 1e-9:
            return None
        t = float(self.normal @ (self.center - origin)) / denom
        if t <= 1e-6:
            return None
        local = self.axes @ (origin + t * u - self.center)
        return t if np.all(np.abs(local) <= self.radii + margin) else None


def opening_rect(obb):
    """Opening rectangle from the boundary object's oriented box: the mid-plane perpendicular to the
    thinner horizontal axis, spanning the wider horizontal axis and the vertical axis."""
    axes = np.asarray(obb["axes_world"], dtype=float)
    radii = np.asarray(obb["radii_m"], dtype=float)
    vertical = int(np.argmax(np.abs(axes[:, 2])))
    horizontal = sorted((i for i in range(3) if i != vertical), key=lambda i: radii[i])
    thin, wide = horizontal
    return Rect(center=np.asarray(obb["center_m"], dtype=float), normal=axes[thin],
                axes=np.stack([axes[wide], axes[vertical]]), radii=np.array([radii[wide], radii[vertical]])), \
        float(radii[thin] / radii[wide]) if radii[wide] > 0 else None


# ── holes: closed boundary-edge loops of hole size ────────────────────────────
@dataclass
class Holes:
    centers: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    normals: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    bases: np.ndarray = field(default_factory=lambda: np.zeros((0, 2, 3)))
    radii: np.ndarray = field(default_factory=lambda: np.zeros(0))
    edges2d: list = field(default_factory=list)      # per loop (E, 2, 2) in the loop's plane
    objects: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))   # object owning each loop

    def without(self, box, margin=0.3):
        """The loops whose centre lies outside `box` (drop the episode's own opening)."""
        keep = np.array([not box.contains(c, margin) for c in self.centers], dtype=bool)
        idx = np.flatnonzero(keep)
        return Holes(self.centers[idx], self.normals[idx], self.bases[idx], self.radii[idx],
                     [self.edges2d[i] for i in idx], self.objects[idx])

    def crossing(self, origin, u, t_max, ignore=()):
        """Index of the first hole loop whose interior the ray crosses before t_max, else None.

        Loops owned by objects in `ignore` are skipped: those are elements the ray was allowed to
        pass (the removed closure, annotated slats), whose own outline is not a hole."""
        if not len(self.centers):
            return None
        denom = self.normals @ u
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.einsum("ij,ij->i", self.centers - origin, self.normals) / denom
        ok = (np.abs(denom) > 0.05) & (t > 1e-3) & (t < t_max)
        if ignore:
            ok &= ~np.isin(self.objects, list(ignore))
        if not ok.any():
            return None
        q = origin + np.nan_to_num(t, nan=0.0, posinf=0.0, neginf=0.0)[:, None] * u
        ok &= np.linalg.norm(q - self.centers, axis=1) <= self.radii + 0.05
        best = None
        for i in np.flatnonzero(ok):
            p2 = self.bases[i] @ (q[i] - self.centers[i])
            if _inside(p2, self.edges2d[i]) and (best is None or t[i] < t[best]):
                best = i
        return best


def _inside(p, edges):
    """Crossing-number point-in-polygon test on an unordered set of closed-loop edges."""
    a, b = edges[:, 0], edges[:, 1]
    straddle = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return bool(np.count_nonzero(straddle & (x > p[0])) % 2)


def find_holes(xyz, tris, exclude=(), diameter=HOLE_DIAMETER, planarity=HOLE_PLANARITY, face_object=None):
    """Closed boundary-edge loops (edges used by exactly one triangle) of hole size and roughly planar.

    Each connected set of boundary edges is a candidate. Loops whose centre lies in one of the
    `exclude` boxes (the boundary opening itself) are dropped. The outer border of a whole scan is
    larger or far from planar and is dropped by the size and planarity limits.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n_vertices = len(xyz)
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]).astype(np.int64)
    e.sort(axis=1)
    key, first, counts = np.unique(e[:, 0] * n_vertices + e[:, 1], return_index=True, return_counts=True)
    boundary = key[counts == 1]
    edge_face = first[counts == 1] % len(tris)          # the one triangle owning each boundary edge
    if not len(boundary):
        return Holes()
    a, b = boundary // n_vertices, boundary % n_vertices
    nodes, inverse = np.unique(np.concatenate([a, b]), return_inverse=True)
    ia, ib = inverse[: len(a)], inverse[len(a):]
    graph = coo_matrix((np.ones(len(ia)), (ia, ib)), shape=(len(nodes), len(nodes)))
    _, label = connected_components(graph, directed=False)
    edge_label = label[ia]
    order = np.argsort(edge_label, kind="stable")
    starts = np.flatnonzero(np.r_[True, np.diff(edge_label[order]) != 0])
    groups = np.split(order, starts[1:])
    centers, normals, bases, radii, edges2d, owners = [], [], [], [], [], []
    for g in groups:
        if len(g) < 3:
            continue
        pa, pb = xyz[a[g]].astype(float), xyz[b[g]].astype(float)
        pts = np.concatenate([pa, pb])
        span = float(np.linalg.norm(pts.max(0) - pts.min(0)))
        if not (diameter[0] <= span <= diameter[1]):
            continue
        c = pts.mean(0)
        if any(box.contains(c, margin=0.3) for box in exclude):
            continue
        _, s, vt = np.linalg.svd(pts - c, full_matrices=False)
        rms = float(s[2] / np.sqrt(len(pts)))
        if rms > planarity * span:
            continue
        basis = vt[:2]
        centers.append(c)
        normals.append(vt[2])
        bases.append(basis)
        radii.append(float(np.max(np.linalg.norm(pts - c, axis=1))))
        edges2d.append(np.stack([(pa - c) @ basis.T, (pb - c) @ basis.T], axis=1))
        if face_object is not None:
            owner, n = np.unique(face_object[edge_face[g]], return_counts=True)
            owners.append(int(owner[np.argmax(n)]))
        else:
            owners.append(-1)
    if not centers:
        return Holes()
    return Holes(np.array(centers), np.array(normals), np.array(bases), np.array(radii), edges2d,
                 np.array(owners, dtype=np.int64))


# ── scene and tracing ─────────────────────────────────────────────────────────
@dataclass
class Scene:
    xyz: np.ndarray
    tris: np.ndarray
    face_object: np.ndarray
    category: dict                      # object id -> mpcat40 name
    holes: Holes
    openings: list                      # Box of every non-boundary window / door (for the escape test)
    rc: object = None                   # open3d RaycastingScene
    artifacts: frozenset = frozenset()  # objects Matterport's own labels mark "remove" (scan clutter / spurious geometry)

    def __post_init__(self):
        import open3d as o3d
        self.rc = o3d.t.geometry.RaycastingScene()
        self.rc.add_triangles(o3d.core.Tensor(self.xyz), o3d.core.Tensor(self.tris))
        n = np.cross(self.xyz[self.tris[:, 1]] - self.xyz[self.tris[:, 0]], self.xyz[self.tris[:, 2]] - self.xyz[self.tris[:, 0]])
        self.face_normal = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)

    def hits(self, origin, u):
        """All intersections along the ray, nearest first: [(t, face index)]."""
        import open3d as o3d
        out = self.rc.list_intersections(o3d.core.Tensor(np.concatenate([origin, u])[None].astype(np.float32)))
        t = out["t_hit"].numpy()
        prim = out["primitive_ids"].numpy()
        order = np.argsort(t)
        return [(float(t[i]), int(prim[i])) for i in order]

    def name(self, face):
        oid = int(self.face_object[face])
        return self.category.get(oid, "unlabeled") if oid >= 0 else "unlabeled"


@dataclass
class Episode:
    boundary_object: int
    opening: Rect                       # the opening rectangle (also the SEALED polygon)
    closure_sun: str                    # SEALED polygon for sun: "pass" (clear glazing), "block", "unknown"
    opening_reliable: bool = True       # False when the box may include a swung leaf (not clearly thin)


@dataclass
class Outcome:
    label: str
    reason: str
    t: float | None = None
    blocker: str | None = None
    crossed: list = field(default_factory=list)     # notable elements passed on the way
    hole_before_blocker: bool = False


def trace(scene, ep, origin, u, *, condition, channel, side, slats_overhead=False, max_t=200.0):
    """Label one ray from origin toward the source direction u (unit)."""
    crossed = []
    events = [(t, "mesh", f) for t, f in scene.hits(origin, u) if t <= max_t]
    if condition == "sealed":
        tp = ep.opening.ray_t(origin, u)
        if tp is not None:
            events.append((tp, "polygon", None))
    events.sort(key=lambda e: e[0])
    passed_slats = set()
    passed = {ep.boundary_object}                       # objects the ray may pass; their outlines are not holes
    for t, kind, face in events:
        if kind == "polygon":
            if not ep.opening_reliable:
                return Outcome("indeterminate", "sealed closure position uncertain (opening box not clearly thin)", t,
                               crossed=crossed)
            if channel == "rain":
                return Outcome("not_hit", "stopped by the sealed closure", t, "sealed closure", crossed)
            if ep.closure_sun == "pass":
                crossed.append("sealed clear glazing")
                continue
            if ep.closure_sun == "block":
                return Outcome("not_hit", "stopped by the sealed closure (opaque or obscured)", t, "sealed closure", crossed)
            return Outcome("indeterminate", "sealed closure glazing not annotated", t, crossed=crossed)
        oid = int(scene.face_object[face])
        if oid == ep.boundary_object:
            continue                                        # closure faces removed (open, or moved to the polygon)
        if oid in passed_slats:
            continue
        name = scene.name(face)
        if slats_overhead and u[2] > 0.9:
            # annotated slats or lattice above the point: the first overhead element is taken as them
            if channel == "rain":
                return Outcome("not_hit", "annotated slats/lattice stop rain from above", t, name, crossed)
            crossed.append(f"annotated slats ({name})")
            passed_slats.add(oid)
            passed.add(oid)
            slats_overhead = False
            continue
        if name in GLAZING_UNKNOWN:
            if channel == "rain":
                return Outcome("not_hit", f"stopped by a {name} (glass or frame stops rain)", t, name, crossed)
            return Outcome("indeterminate", f"crosses an unannotated {name} (glazing unknown)", t, name, crossed)
        if name in THIN:
            return Outcome("indeterminate", f"thin element: {name}", t, name, crossed)
        if oid in scene.artifacts:
            return Outcome("indeterminate", "Matterport 'remove' geometry (scan artifact)", t, name, crossed)
        hole = scene.holes.crossing(origin, u, t, ignore=passed)
        return Outcome("not_hit", f"blocked by {name}", t, name, crossed, hole_before_blocker=hole is not None)
    # escaped
    if scene.holes.crossing(origin, u, max_t, ignore=passed) is not None:
        return Outcome("indeterminate", "escapes through a mesh hole", None, crossed=crossed)
    if side == "indoor":
        through_opening = ep.opening.ray_t(origin, u, margin=OPENING_MARGIN) is not None
        if not through_opening:
            if any(box.ray_overlap(origin, u, max_t, margin=0.05) for box in scene.openings):
                return Outcome("indeterminate", "leaves through an unannotated window/door opening", None, crossed=crossed)
            return Outcome("indeterminate", "indoor ray escapes without passing an opening (missing geometry)",
                           None, crossed=crossed)
    return Outcome("hit", "escapes" + (" through the opening" if ep.opening.ray_t(origin, u, OPENING_MARGIN) else ""),
                   None, crossed=crossed)


def tangent_basis(normal):
    helper = np.array([0.0, 0.0, 1.0]) if abs(normal[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    a = np.cross(normal, helper)
    a /= np.linalg.norm(a)
    return a, np.cross(normal, a)


def label_cell(scene, ep, point, normal, u, *, condition, channel, side, slats_overhead=False,
               clear_glass=False, jitter=JITTER_RADIUS, n_jitter=8):
    """Label for one marker point, direction, condition and channel, with flags.

    clear_glass: the annotator's material for the marked surface is clear glass. A clear pane seen
    from the side away from the source is reached by the direct sun beam through the glass (trace
    from the pane's far side), never by rain (the glass keeps it on the other side)."""
    cos = float(normal @ u)
    flags = []
    if abs(cos) <= GRAZING:
        flags.append("grazing")
    if cos < BACKFACE:
        if not clear_glass:
            return Outcome("not_hit", "surface faces away from the incoming direction"), flags + ["back-facing"]
        if channel == "rain":
            return Outcome("not_hit", "clear glass keeps rain on its other face"), flags + ["back-facing glass"]
        normal = -normal                                 # trace from the pane's far side,
        side = "exterior"                                # which is outside the room the pane closes
        flags.append("back-facing glass: sun traced through the pane")
    offset = GRAZING_OFFSET if abs(cos) <= GRAZING else OFFSET
    out = trace(scene, ep, point + offset * normal, u, condition=condition, channel=channel, side=side,
                slats_overhead=slats_overhead)
    if out.t is not None and out.t < NEAR_BLOCKER:
        flags.append("near blocker")
    if out.hole_before_blocker:
        flags.append("crosses a mesh hole before the blocker")
    if jitter and n_jitter:
        a, b = tangent_basis(normal)
        labels = set()
        for k in range(n_jitter):
            ang = 2 * np.pi * k / n_jitter
            p = point + jitter * (np.cos(ang) * a + np.sin(ang) * b)
            labels.add(trace(scene, ep, p + offset * normal, u, condition=condition, channel=channel, side=side,
                             slats_overhead=slats_overhead).label)
        if labels - {out.label}:
            flags.append("edge ambiguous")
    return out, flags


def camera_ray(frame, x_norm, y_norm):
    """World ray through a normalized image point (MP3D: camera looks along -z, y up; image y from the top)."""
    c2w = np.asarray(frame["camera_to_world"], dtype=float)
    fx, fy, cx, cy, width, height = frame["intrinsics"]
    u = x_norm * width
    v = height - y_norm * height                       # bottom-origin native y, as in the site's projection
    d = c2w[:3, :3] @ np.array([(u - cx) / fx, (v - cy) / fy, -1.0])
    return c2w[:3, 3], d / np.linalg.norm(d)


def project(point, frame):
    """World point -> normalized image (x, y) or None behind the camera (inverse of camera_ray)."""
    c2w = np.asarray(frame["camera_to_world"], dtype=float)
    fx, fy, cx, cy, width, height = frame["intrinsics"]
    x, y, z = (np.linalg.inv(c2w) @ np.append(point, 1.0))[:3]
    if z > -0.05:
        return None
    return (fx * x / -z + cx) / width, (height - (fy * y / -z + cy)) / height
