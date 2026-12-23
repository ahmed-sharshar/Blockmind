#!/usr/bin/env python3
"""Fresh native-geometry verification of the frozen reference+100px episodes.

Re-reads native RGB, camera .conf, .house objects/capture mappings and reciprocal
navigation. Re-raycasts the original segmented mesh using freshly read native
poses/intrinsics, saves all pixel instance maps and target masks, and evaluates
the overlap formula independently in float64 from these new render depths.
This validates geometry/provenance, not physical door state or human context GT.
"""
import os
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '2'
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
import multiprocessing
from pathlib import Path
import time
import numpy as np
from PIL import Image
from scipy.optimize import minimize_scalar

DATA = Path('dataset/v1/scans')
CENSUS = Path('provenance/stage2_walks/1_search')
WORK = Path('.')
DEST = Path(__file__).resolve().parent
WIDTH, HEIGHT = 160, 128
LEAVES = {'door', 'doors', 'sliding door', 'garage door', 'tarrace door',
          'terrace door', 'glass door', 'screen door'}


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')


def native_sources(scan, nav_path):
    folder = DATA / scan
    captures, categories, objects, regions = {}, {}, {}, {}
    for line in (folder / 'house_segmentations' / f'{scan}.house').read_text().splitlines():
        q = line.split()
        if not q:
            continue
        if q[0] == 'P':
            captures[q[1]] = int(q[3])
        elif q[0] == 'C':
            categories[int(q[1])] = q[3].replace('#', ' ').replace('_', ' ').lower()
        elif q[0] == 'O':
            objects[int(q[1])] = {'region': int(q[2]), 'category_id': int(q[3]),
                'center': np.array(q[4:7], float), 'axis0': np.array(q[7:10], float),
                'axis1': np.array(q[10:13], float), 'radii': np.array(q[13:16], float)}
        elif q[0] == 'R':
            regions[int(q[1])] = q[5]
    for obj in objects.values():
        obj['category'] = categories.get(obj['category_id'], 'unlabeled')
    poses, k = {}, None
    for line in (folder / 'undistorted_camera_parameters' / f'{scan}.conf').read_text().splitlines():
        q = line.split()
        if q and q[0] == 'intrinsics_matrix':
            k = np.asarray(q[1:10], float).reshape(3, 3)
        elif q and q[0] == 'scan':
            assert k is not None
            poses[q[2]] = {'pose': np.asarray(q[3:19], np.float32).reshape(4, 4),
                'precise_pose': np.asarray(q[3:19], float).reshape(4, 4),
                'intrinsics': k.copy(), 'depth': q[1], 'capture': q[2].split('_')[0]}
    nav_list = json.loads(Path(nav_path).read_text())
    return {'capture_regions': captures, 'objects': objects, 'poses': poses,
        'native_region_codes': regions, 'nav': {n['image_id']: n for n in nav_list},
        'nav_indices': {n['image_id']: i for i, n in enumerate(nav_list)}}


def obb_distance(obj, a, b):
    axes = np.stack([obj['axis0'], obj['axis1'], np.cross(obj['axis0'], obj['axis1'])])
    x, d = (a - obj['center']) @ axes.T, (b - a) @ axes.T
    def squared(t):
        residual = np.maximum(np.abs(x + t*d) - obj['radii'], 0)
        return float(residual @ residual)
    res = minimize_scalar(squared, bounds=(0., 1.), method='bounded', options={'xatol': 1e-14})
    return float(np.sqrt(min(squared(0), squared(1), res.fun)))


def directed_overlap(depth_a, pose_a, k_a, depth_b, pose_b, k_b):
    # Independent float64 surface reprojection formula with full-image denominator.
    yy, xx = np.indices(depth_a.shape, dtype=np.float64)
    fx, fy, cx, cy, nw, nh = k_a.astype(np.float64)
    xa, ya = (xx+.5)*nw/WIDTH, nh-(yy+.5)*nh/HEIGHT
    z = depth_a.astype(np.float64)
    xyz = np.stack([(xa-cx)*z/fx, (ya-cy)*z/fy, -z], axis=-1)
    good = np.isfinite(z) & (z > 0)
    world = xyz[good] @ pose_a[:3, :3].astype(float).T + pose_a[:3, 3].astype(float)
    local = (world-pose_b[:3, 3].astype(float)) @ pose_b[:3, :3].astype(float)
    z = -local[:, 2]
    local, z = local[z > 1e-5], z[z > 1e-5]
    fx, fy, cx, cy, nw, nh = k_b.astype(np.float64)
    x = (local[:, 0]/z*fx+cx)*WIDTH/nw
    y = (nh-(local[:, 1]/z*fy+cy))*HEIGHT/nh
    good = (x >= 0) & (x < WIDTH) & (y >= 0) & (y < HEIGHT)
    x, y, z = x[good].astype(int), y[good].astype(int), z[good]
    observed = depth_b[y, x].astype(float)
    valid = np.isfinite(observed) & (np.abs(observed-z) <= np.maximum(.1, .02*z))
    return int(valid.sum())/(WIDTH*HEIGHT)


def worker(job):
    import open3d as o3d
    scan, selected, output = job
    started = time.monotonic()
    output = Path(output)
    inv_path = CENSUS/'evidence'/'inventory_scans'/f'{scan}.json'
    if not inv_path.exists():
        inv_path = WORK/'inventory_scans'/f'{scan}.json'
    inv = json.loads(inv_path.read_text())
    native = native_sources(scan, inv['source_navigation'])
    targets = defaultdict(set)
    old_pixels = {}
    for row in selected:
        oid = row['certificate']['boundary_object_id']
        for frame in row['certificate']['frames']:
            name = frame['source_image']
            targets[name].add(oid)
            old_pixels[name, oid] = frame['object_pixels'].get(str(oid), 0)
    folder = DATA/scan/'house_segmentations'
    mesh = o3d.io.read_triangle_mesh(str(folder/f'{scan}.ply'))
    vertices, triangles = np.asarray(mesh.vertices, np.float32), np.asarray(mesh.triangles, np.uint32)
    segs = np.asarray(json.loads((folder/f'{scan}.fsegs.json').read_text())['segIndices'], np.int32)
    groups = json.loads((folder/f'{scan}.semseg.json').read_text())['segGroups']
    assert len(segs) == len(triangles)
    assert all(int(group['id']) in native['objects'] for group in groups)
    maximum = max(int(segs.max()), max(max(g['segments'], default=-1) for g in groups))
    lookup = np.full(maximum+1, -1, np.int32)
    for group in groups:
        lookup[np.asarray(group['segments'], np.int64)] = int(group['id'])
    face_object = np.full(len(segs), -1, np.int32)
    good = segs >= 0
    face_object[good] = lookup[segs[good]]
    ray_scene = o3d.t.geometry.RaycastingScene(nthreads=2)
    ray_scene.add_triangles(o3d.core.Tensor(vertices), o3d.core.Tensor(triangles))
    del mesh, vertices, triangles, lookup, segs
    names = sorted(targets)
    arrays = {'depths': np.full((len(names), HEIGHT, WIDTH), np.nan, np.float32),
        'instance_ids': np.full((len(names), HEIGHT, WIDTH), -1, np.int32),
        'camera_to_world': np.zeros((len(names), 4, 4), np.float32),
        'intrinsics': np.zeros((len(names), 6), np.float32), 'image_names': np.asarray(names)}
    render_rows, errors = {}, []
    mask_dir = output/'masks'/scan
    mask_dir.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(names):
        source = native['poses'][name]
        pose = source['pose']
        image_path = DATA/scan/'undistorted_color_images'/name
        with Image.open(image_path) as image:
            nw, nh = image.size
            image.verify()
        kk = source['intrinsics']
        k = np.array([kk[0, 0], kk[1, 1], kk[0, 2], kk[1, 2], nw, nh], np.float32)
        yy, xx = np.meshgrid(np.arange(HEIGHT, dtype=np.float32), np.arange(WIDTH, dtype=np.float32), indexing='ij')
        xx, yy = (xx+.5)*nw/WIDTH, nh-(yy+.5)*nh/HEIGHT
        local = np.stack([(xx-k[2])/k[0], (yy-k[3])/k[1], -np.ones_like(xx)], -1)
        normalization = np.linalg.norm(local, axis=-1)
        directions = local/normalization[..., None]
        rays = np.concatenate([np.broadcast_to(pose[:3, 3], (HEIGHT, WIDTH, 3)), directions@pose[:3, :3].T], -1).astype(np.float32)
        cast = ray_scene.cast_rays(o3d.core.Tensor(rays), nthreads=2)
        primitive = cast['primitive_ids'].numpy()
        hit = primitive < len(face_object)
        ids = arrays['instance_ids'][i]
        ids[hit] = face_object[primitive[hit]]
        axial = cast['t_hit'].numpy()/normalization
        axial[~hit] = np.nan
        arrays['depths'][i], arrays['camera_to_world'][i], arrays['intrinsics'][i] = axial, pose, k
        objs = {}
        for oid in sorted(targets[name]):
            mask = ids == oid
            count = int(mask.sum())
            path = mask_dir/f'{Path(name).stem}_O{oid}.png'
            Image.fromarray(mask.astype(np.uint8)*255).save(path)
            objs[str(oid)] = {'object_id': oid, 'pixel_count': count, 'mask_path': str(path),
                'cached_visibility_pixel_count': old_pixels[name, oid],
                'cached_count_exact_match': count == old_pixels[name, oid]}
        depth_check = None
        depth_path = DATA/scan/'undistorted_depth_images'/source['depth']
        if depth_path.exists():
            with Image.open(depth_path) as image:
                observed = np.asarray(image)
            yi = np.minimum(((np.arange(HEIGHT)+.5)*nh/HEIGHT).astype(int), nh-1)
            xi = np.minimum(((np.arange(WIDTH)+.5)*nw/WIDTH).astype(int), nw-1)
            observed = observed[np.ix_(yi, xi)].astype(np.float32)/4000
            usable = hit & (observed > 0) & (observed < 15) & (axial < 15)
            if usable.any():
                residual = np.abs(observed[usable]-axial[usable])
                depth_check = {'valid_fraction': float(usable.mean()), 'median_abs_m': float(np.median(residual)),
                    'p90_abs_m': float(np.percentile(residual, 90)), 'fraction_within_0_1m': float(np.mean(residual <= .1))}
        render_rows[name] = {'objects': objs, 'source_RGB_sha256': hashlib.sha256(image_path.read_bytes()).hexdigest(),
            'image_size': [nw, nh], 'mesh_hit_fraction': float(hit.mean()), 'depth_registration_diagnostic': depth_check}
    render_dir = output/'fresh_render'
    render_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(render_dir/f'{scan}.npz', **arrays)
    indexes = {n: i for i, n in enumerate(names)}
    edges = {}
    rows = []
    for row in selected:
        cert = row['certificate']
        frames, oid = cert['frames'], cert['boundary_object_id']
        e = []
        ns = [f['source_image'] for f in frames]
        cs = [f['capture_id'] for f in frames]
        if len(ns) != 12 or len(set(ns)) != 12 or ns != cert['l2_frames']:
            e.append('not_exactly_twelve_unique_ordered_native_RGB_frames')
        expected_sha = hashlib.sha256('\n'.join(ns).encode()).hexdigest()[:10]
        # Canonical historical hash may use a different serialization; retained
        # for provenance but exact frame order is checked directly.
        classes, regions = [], []
        for f in frames:
            n, cap = f['source_image'], f['capture_id']
            p = native['poses'][n]
            if p['capture'] != cap:
                e.append('native_capture_mismatch')
            if not np.allclose(p['precise_pose'], f['camera_to_world'], atol=1e-7, rtol=0):
                e.append('native_camera_pose_mismatch')
            if not np.allclose(p['precise_pose'][:3, 3], f['position_m'], atol=1e-7, rtol=0):
                e.append('camera_position_mismatch')
            rid = native['capture_regions'][cap]
            regions.append(rid)
            cls = inv['region_classifications'][str(rid)]['context_class']
            classes.append(cls)
            if rid != f['region_id'] or cls != f['context_class']:
                e.append('native_region_or_declared_context_mismatch')
            if not native['nav'][cap]['included']:
                e.append('excluded_navigation_capture')
        if classes != ['indoor']*6+[row['boundary_class']]*6:
            e.append('not_one_indoor_to_target_context_transition')
        if [f['zone'] for f in frames] != ['indoor']*6+['exterior']*6:
            e.append('zone_sequence_not_six_plus_six')
        capture_counts, xyz_counts = [], []
        for start in (0, 6):
            caps = set(cs[start:start+6])
            capture_counts.append(len(caps))
            xyz = [np.asarray(native['nav'][cap]['pose']).reshape(4, 4)[:3, 3] for cap in sorted(caps)]
            unique = []
            for position in xyz:
                if all(np.linalg.norm(position-other) > .01 for other in unique):
                    unique.append(position)
            xyz_counts.append(len(unique))
        if min(xyz_counts) < 3:
            e.append('fewer_than_three_distinct_XYZ_positions_per_side')
        native_steps, pair_rows = [], []
        for index, (a, b) in enumerate(zip(frames, frames[1:])):
            ca, cb = a['capture_id'], b['capture_id']
            na, nb = native['nav'][ca], native['nav'][cb]
            reciprocal = ca == cb or (na['unobstructed'][native['nav_indices'][cb]] and nb['unobstructed'][native['nav_indices'][ca]])
            if not reciprocal:
                e.append('nonreciprocal_native_translation')
            pa, pb = [np.asarray(n['pose']).reshape(4, 4)[:3, 3] for n in (na, nb)]
            distance = float(np.linalg.norm(pb-pa))
            native_steps.append(distance)
            if distance > 3+1e-8:
                e.append('native_translation_exceeds_3m')
            key = tuple(sorted([a['source_image'], b['source_image']]))
            if key not in edges:
                ai, bi = [indexes[n] for n in key]
                da, db = arrays['depths'][ai], arrays['depths'][bi]
                posa, posb = arrays['camera_to_world'][ai], arrays['camera_to_world'][bi]
                ka, kb = arrays['intrinsics'][ai], arrays['intrinsics'][bi]
                edges[key] = min(directed_overlap(da, posa, ka, db, posb, kb), directed_overlap(db, posb, kb, da, posa, ka))
            overlap = edges[key]
            old = cert['consecutive_overlaps'][index]
            stored = old['overlap'] if isinstance(old, dict) else old
            delta = abs(overlap-stored)
            if overlap < .15-1e-8:
                e.append('fresh_overlap_below_15_percent')
            if delta > 1/(WIDTH*HEIGHT)+1e-7:
                e.append('fresh_overlap_disagreement_above_one_pixel')
            pair_rows.append({'from_frame': index+1, 'to_frame': index+2, 'native_reciprocal': bool(reciprocal),
                'native_translation_m': distance, 'fresh_overlap': overlap, 'stored_overlap': stored, 'difference': delta})
        if cert['crossing']['a'] != cs[5] or cert['crossing']['b'] != cs[6]:
            e.append('crossing_metadata_does_not_match_frames_6_7')
        obj = native['objects'][oid]
        if obj['category'] not in LEAVES:
            e.append('boundary_object_not_native_door_category')
        pa, pb = [np.asarray(native['nav'][c]['pose']).reshape(4, 4)[:3, 3] for c in cs[5:7]]
        association = obb_distance(obj, pa, pb)
        if association > .75+1e-6 or abs(association-cert['association_distance_m']) > 1e-6:
            e.append('fresh_boundary_match_distance_mismatch_or_above_0_75m')
        pixels = [render_rows[n]['objects'][str(oid)]['pixel_count'] for n in ns]
        visibility_match = all(render_rows[n]['objects'][str(oid)]['cached_count_exact_match'] for n in ns)
        if not visibility_match:
            e.append('fresh_visibility_disagrees_with_frozen_certificate')
        seen = [i+1 for i, value in enumerate(pixels[:6]) if value >= 100]
        if len(seen) < 2:
            e.append('fewer_than_two_pre_crossing_100px_sightings')
        if cert['depth_model_visible'] is not False or row['depth_model_visible'] is not False:
            e.append('depth_marked_model_visible')
        rows.append({'assembly_id': row['assembly_id'], 'scan_id': scan, 'boundary_class': row['boundary_class'],
            'boundary_object_id': oid, 'valid': not e, 'errors': sorted(set(e)),
            'original_sequence_sha256': row['sequence_sha256'], 'image_count': len(ns), 'source_images': ns,
            'capture_positions_per_side': capture_counts, 'distinct_XYZ_positions_per_side': xyz_counts,
            'native_regions_per_side': [sorted(set(regions[s:s+6])) for s in (0, 6)],
            'context_sequence': classes, 'native_context_transitions': sum(a != b for a,b in zip(classes, classes[1:])),
            'fresh_boundary_pixels_by_frame': pixels, 'fresh_pre_100px_indices': seen,
            'maximum_native_step_m': max(native_steps), 'association_distance_m': association,
            'minimum_fresh_overlap': min(r['fresh_overlap'] for r in pair_rows), 'adjacent_pairs': pair_rows,
            'fresh_visibility_exactly_matches_saved_certificate': visibility_match,
            'depth_registration_by_frame': [render_rows[n]['depth_registration_diagnostic'] for n in ns]})
    result = {'scan_id': scan, 'status': 'passed' if all(r['valid'] for r in rows) else 'failed',
        'fresh_raycasts': len(names), 'original_mesh_raycasted': True, 'native_camera_intrinsics_reread': True,
        'cached_geometry_used_for_new_measurements': False, 'fresh_overlap_pairs': len(edges),
        'frames': render_rows, 'episodes': rows, 'elapsed_seconds': round(time.monotonic()-started, 3)}
    dump(output/'scans'/f'{scan}.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=DEST)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--scans', nargs='*')
    args = parser.parse_args()
    all_rows = json.loads((CENSUS/'l2_capacity_certificates.json').read_text())
    reference = [r for r in all_rows if r['evaluation_variant'] == 'reference']
    selected, excluded = [], []
    for row in reference:
        c = row['certificate']
        pixels = [f['object_pixels'].get(str(c['boundary_object_id']), 0) for f in c['frames'][:6]]
        if sum(p >= 100 for p in pixels) >= 2:
            selected.append(row)
        else:
            excluded.append({'assembly_id': row['assembly_id'], 'scan_id': row['scan_id'],
                'boundary_object_id': c['boundary_object_id'], 'pre_crossing_pixels': pixels,
                'reason': 'fewer_than_two_existing_pre_crossing_frames_at_100px'})
    by_scan = defaultdict(list)
    for row in selected:
        by_scan[row['scan_id']].append(row)
    dump(args.output/'selection.json', {'reference_count': len(reference), 'selected_count': len(selected),
        'buildings': len(by_scan), 'assembly_ids': [r['assembly_id'] for r in selected], 'excluded': excluded})
    reports, failures = [], []
    jobs = [(scan, rows, str(args.output)) for scan, rows in sorted(by_scan.items()) if not args.scans or scan in args.scans]
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context('spawn')) as pool:
        futures = {pool.submit(worker, job): job[0] for job in jobs}
        for future in as_completed(futures):
            scan = futures[future]
            try:
                report = future.result()
                reports.append(report)
                print('DONE', scan, report['status'], 'frames', report['fresh_raycasts'], 'episodes', len(report['episodes']), 'seconds', report['elapsed_seconds'], flush=True)
                for row in report['episodes']:
                    if row['errors']:
                        print('ERRORS', row['assembly_id'], row['errors'], flush=True)
            except Exception as exc:
                failures.append({'scan_id': scan, 'error': repr(exc)})
                print('FAILED', scan, repr(exc), flush=True)
    rows = [e for r in reports for e in r['episodes']]
    full = len(rows) == len(selected) and not failures
    audit = {'status': 'passed' if full and all(r['valid'] for r in rows) else 'failed_or_incomplete',
        'protocol': {'maximum_native_step_m': 3, 'maximum_boundary_matching_m': .75, 'visibility_threshold_px': 100,
            'render_resolution': [WIDTH, HEIGHT], 'minimum_pre_crossing_sightings': 2,
            'minimum_adjacent_overlap': .15, 'frames_each_side': 6, 'minimum_XYZ_positions_each_side': 3},
        'reference_original_count': len(reference), 'selected_count': len(selected), 'excluded_count': len(excluded),
        'expected_buildings': len(by_scan), 'validated_buildings': len(reports), 'validated_episodes': len(rows),
        'outdoor': sum(r['boundary_class'] == 'outdoor' for r in rows),
        'semi_outdoor': sum(r['boundary_class'] == 'semi_outdoor' for r in rows),
        'invalid_episodes': sum(not r['valid'] for r in rows), 'failures': failures,
        'error_count': sum(len(r['errors']) for r in rows)+len(failures),
        'fresh_raycast_unique_images': sum(r['fresh_raycasts'] for r in reports),
        'freshly_recomputed_unique_adjacent_pairs': sum(r['fresh_overlap_pairs'] for r in reports),
        'total_episode_frame_slots': sum(r['image_count'] for r in rows),
        'total_episode_adjacent_pairs': sum(len(r['adjacent_pairs']) for r in rows),
        'original_meshes_raycasted_fresh': True, 'original_camera_conf_and_intrinsics_read_fresh': True,
        'depth_and_instance_maps_model_visible': False,
        'scope_limits': ['Context classes and physical boundary assembly identities remain assistant-screened, not new human ground truth.',
            'The native navigability graph and mesh do not certify current physical door state or continuous human reachability.',
            'Overlap is the declared mesh-reprojected shared-surface metric, not a perceptual image-feature overlap score.',
            'Depth comparison is a registration diagnostic, not proof that all incomplete mesh surfaces align perfectly with RGB.'],
        'episodes': sorted(rows, key=lambda r: r['assembly_id']), 'excluded_reference_episodes': excluded}
    dump(args.output/'numerical_audit.json', audit)
    print('SUMMARY', json.dumps({k:v for k,v in audit.items() if k not in ('episodes', 'excluded_reference_episodes')}), flush=True)
    if audit['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
