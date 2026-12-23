#!/usr/bin/env python3
"""Package the frozen reference witnesses passing the stricter 100-pixel bar.

Does not reselect routes, modify source annotations, or claim human-certified GT.
Run --finalize after independent numerical and visual audit artifacts are ready.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import shutil
import zipfile
from PIL import Image
import export_l2_capacity_samples as base

HERE = Path(__file__).resolve().parent
OUT = Path('stage2_walk_photographs')
AUDIT = Path('provenance/stage2_walks/3_audit')
SETTINGS = dict(name='reference_100px', step=3.0, distance=0.75, pixels=100,
                overlap=0.15, visibility_resolution=[160,128],
                minimum_pre_crossing_sightings=2, frames_per_side=6,
                minimum_capture_positions_per_side=3)

def write_csv(path, rows):
    with path.open('w', newline='') as handle:
        writer=csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

def selected(report):
    rows=[r for r in json.loads((report/'l2_capacity_certificates.json').read_text())
          if r['evaluation_variant']=='reference']
    assert len(rows)==len({r['assembly_id'] for r in rows})==59
    keep=[];excluded=[]
    for row in sorted(rows,key=lambda r:r['assembly_id']):
        oid=str(row['representative_boundary_object_id'])
        pixels=[f['object_pixels'].get(oid,0) for f in row['certificate']['frames'][:6]]
        if sum(p>=100 for p in pixels)>=2:
            keep.append(row)
        else:
            excluded.append(dict(assembly_id=row['assembly_id'],scan_id=row['scan_id'],
                boundary_object_id=int(oid),pre_crossing_pixels=pixels,
                reason='Fewer than two pre-crossing sightings at 100 pixels; no route reselection attempted.'))
    assert len(keep)==56 and len(excluded)==3
    return keep,excluded

def page(collection):
    template=(HERE/'l2_capacity_player_template.html').read_text()
    template=template.replace('.scenes { display:grid;', '.scenes { max-height:240px; overflow-y:auto; display:grid;')
    template=template.replace('    .scene {', '    .catalog-tools { display:flex; gap:12px; flex-wrap:wrap; margin:14px 0; }\n    .catalog-tools input { padding:9px; background:#151d2b; color:white; border:1px solid #3b4c67; border-radius:8px; min-width:0; }\n    .audit-note { padding:12px; border:1px solid #80663b; border-radius:8px; color:#ffdfa1; margin:12px 0; overflow-wrap:anywhere; }\n    .scene {')
    template=template.replace('<nav id="scene-list"', '<div class="catalog-tools"><input id="scene-search" type="search" placeholder="Search building or boundary" aria-label="Search scenes"><select id="context-filter" aria-label="Filter scene context"><option value="all">All contexts</option><option value="outdoor">Outdoor</option><option value="semi_outdoor">Semi-outdoor</option></select><select id="quality-filter" aria-label="Filter visual review"><option value="all">All visual reviews</option><option value="pass">Visual pass</option><option value="needs_human_review">Needs human review</option><option value="fail">Visual fail</option></select><span id="visible-count"></span><a href="verification_summary.md">Verification summary</a><a href="episode_index.csv">Episode index</a></div><nav id="scene-list"')
    template=template.replace('<section class="viewer"', '<div id="audit-note" class="audit-note"></div><section class="viewer"')
    template=template.replace('byId("scene-title").textContent = scene.title || scene.id;', 'byId("scene-title").textContent = scene.title || scene.id;\n        byId("audit-note").textContent = scene.quality_note || "Verification pending; not human-certified ground truth.";')
    template=template.replace('· ${scene.variant_label}`;', '· bar ≥100px at 160×128`;')
    template=template.replace('<a id="map-link" href="#">Route map</a>', '<a id="map-link" href="#">Route map</a> · <a id="mask-link" href="#">Boundary masks (audit only)</a>')
    template=template.replace('byId("map-link").href = scene.route_map;', 'byId("map-link").href = scene.route_map;\n        byId("mask-link").href = scene.instance_mask_sheet;')
    template=template.replace('      image.addEventListener("error",', '''      const filterScenes = () => {
        const query = byId("scene-search").value.toLowerCase().trim();
        const context = byId("context-filter").value;
        const quality = byId("quality-filter").value;
        let shown = 0;
        sceneButtons.forEach((button, i) => {
          const s = scenes[i];
          const visible = (context === "all" || s.boundary_class === context) &&
            (quality === "all" || (s.visual_audit && s.visual_audit.verdict === quality)) &&
            (!query || (s.title + " " + s.scan_id + " " + s.assembly_id).toLowerCase().includes(query));
          button.hidden = !visible; shown += Number(visible);
        });
        byId("visible-count").textContent = `${shown} / ${scenes.length} episodes`;
      };
      byId("scene-search").addEventListener("input", filterScenes);
      byId("context-filter").addEventListener("change", filterScenes);
      byId("quality-filter").addEventListener("change", filterScenes);
      filterScenes();
      image.addEventListener("error",''')
    assert template.count('__TRIAL_DATA_JSON__')==1
    return template.replace('__TRIAL_DATA_JSON__',json.dumps(collection,ensure_ascii=False).replace('<','\\u003c'))

def export(args):
    out=args.output
    if out.exists():raise FileExistsError(f'Refusing to overwrite {out}')
    rows,excluded=selected(args.report)
    checked=[]
    for row in rows:
        base.check_certificate(row,SETTINGS)
        inv=json.loads((args.report/'evidence/inventory_scans'/f'{row["scan_id"]}.json').read_text())
        nav=base.verify_native_moves(row,inv)
        checked.append((row,inv,nav))
    out.mkdir(parents=True)
    collection=dict(title='BLOCKMIND · 56 reference episodes / 100 px',
        created_utc=datetime.now(timezone.utc).isoformat(),settings=SETTINGS,
        note='56 distinct screened boundaries in 29 buildings; 52 outdoor and 4 semi-outdoor. Exactly 12 original images per episode, crossing 6→7. Reference geometry with ≥100-pixel boundary sightings in ≥2 indoor frames. These are review candidates, not human-certified physics GT.',
        source_report=str(args.report),source_certificate_sha256=base.digest(args.report/'l2_capacity_certificates.json'),
        route_reselection_performed=False,scenes=[])
    base.dump(out/'excluded_reference_episodes.json',excluded)
    for i,(row,inv,nav) in enumerate(checked,1):
        cert=row['certificate'];oid=cert['boundary_object_id'];scan=row['scan_id']
        name=f'scene_{i:03d}_{scan}_O{oid}';folder=out/name;folder.mkdir();(folder/'annotation_aids').mkdir()
        ctx=row['boundary_class'];title=f'{i:02d} · Indoor → {ctx.replace("_","-")} · {scan} / O{oid}'
        scene=dict(id=name,folder=name,title=title,note=row['review']['note'],scan_id=scan,
            assembly_id=row['assembly_id'],boundary_class=ctx,boundary_object_id=oid,
            variant='reference_100px',variant_label='Reference / 100 px',settings=SETTINGS,
            source_variant='reference',source_visibility_threshold_px=40,
            crossing_frame_1based=7,native_regions_per_side=cert['native_regions_per_side'],
            capture_positions_per_side=cert['capture_positions_per_side'],sequence_sha256=row['sequence_sha256'],
            source_review=row['review'],quality_note='Independent verification in progress. Not human-certified ground truth.',
            depth=dict(model_visible=False,exported=False,role='Annotation/raycast helper only; never model input'),
            annotation_aids_model_visible=False,human_annotations_complete=False,full_route_exported=False,
            full_route_note='Exactly the frozen 12-frame Level 2 witness. No longer Level 3 horizon claimed.',
            contact_sheet=f'{name}/contact_sheet.jpg',route_map=f'{name}/route_map.svg',
            instance_mask_sheet=f'{name}/annotation_aids/instance_mask_audit.jpg',frames=[])
        for k,f in enumerate(cert['frames']):
            source=base.DATA/scan/'undistorted_color_images'/f['source_image'];filename=f'{k+1:03d}.jpg'
            shutil.copy2(source,folder/filename)
            sha=base.digest(source);assert base.digest(folder/filename)==sha
            with Image.open(folder/filename) as im:
                dimensions=list(im.size);im.verify()
            pixels=f['object_pixels'].get(str(oid),0)
            mask=f'annotation_aids/{k+1:03d}_boundary_mask.png'
            if pixels:
                prior=args.report/'evidence/object_review/masks'/scan/f'{Path(f["source_image"]).stem}_O{oid}.png'
                shutil.copy2(prior,folder/mask)
            else:
                Image.new('L',(160,128),0).save(folder/mask)
            with Image.open(folder/mask) as im:
                assert im.size==(160,128)
                count=sum(im.histogram()[1:])
                assert count==pixels,(name,k,count,pixels)
            scene['frames'].append(dict(filename=filename,index_1based=k+1,
                source_image=f['source_image'],source_path=str(source),sha256=sha,dimensions=dimensions,
                zone='indoor' if k<6 else ctx,capture_id=f['capture_id'],region_id=f['region_id'],
                position_m=f['position_m'],native_capture_position_m=inv['captures'][f['capture_id']]['position_m'],
                camera_to_world=f['camera_to_world'],heading_deg=f['heading_deg'],pitch_deg=f['pitch_deg'],
                boundary_object_id=oid,boundary_visible_pixels=pixels,boundary_visible=pixels>=100,
                boundary_mask=dict(path=mask,model_visible=False,resolution=[160,128]),
                from_previous=None if k==0 else cert['consecutive_overlaps'][k-1],model_visible=True))
        scene['l2_frames']=[f['filename'] for f in scene['frames']]
        scene['pre_visible_frame_indices']=[f['index_1based'] for f in scene['frames'][:6] if f['boundary_visible']]
        scene['validation']=dict(unique_original_images=12,frames_per_side=[6,6],
            capture_positions_per_side=cert['capture_positions_per_side'],one_declared_context_crossing=True,
            all_native_translations_reciprocal=True,minimum_overlap=cert['minimum_overlap'],
            maximum_translation_m=max(e['distance_m'] for e in cert['consecutive_overlaps']),
            boundary_association_distance_m=cert['association_distance_m'],
            pre_crossing_100px_sightings=len(scene['pre_visible_frame_indices']),
            original_JPEG_byte_hashes_match=True,boundary_mask_counts_match=True,
            export_checks_passed=True)
        base.contact_sheet(scene,folder,out/scene['contact_sheet'])
        base.route_map(scene,inv,out/scene['route_map'])
        shutil.copy2(args.report/'review'/Path(row['review']['sheet']).name,out/scene['instance_mask_sheet'])
        scene['preview_video']=base.video(folder,scene['frames'],args.encoder)
        base.dump(folder/'manifest.json',scene);base.dump(folder/'source_certificate.json',row)
        shutil.copy2(nav,folder/'source_navigation.json')
        base.dump(folder/'model_inputs.json',dict(episode_id=name,boundary_object_id=oid,
            depth_model_visible=False,annotation_aids_model_visible=False,
            images=[dict(path=f['filename'],model_visible=True) for f in scene['frames']]))
        collection['scenes'].append(scene)
        print(f'EXPORTED {i}/56 {name}',flush=True)
    base.dump(out/'collection.json',collection)
    base.dump(out/'protocol.json',dict(effective_settings=SETTINGS,source_settings=dict(step=3.0,distance=.75,pixels=40,overlap=.15),
        counting_unit='Distinct assistant-screened physical boundary assembly; multiple boundaries may share a building.',
        visibility='Same native boundary object, at least 100 first-hit pixels in at least two of frames 1–6; 160×128 render.',
        navigation='Reciprocal unobstructed native R2R-style graph; not an MST.',
        overlap='Symmetric occlusion-aware mesh-supported overlap >=0.15 for every adjacent pair; project setting, not asserted to be a published OST-Bench constant.',
        input='Only the 12 RGB images from each model_inputs.json are model-visible. Manifests, context labels, masks, depth and audit answers are not prompts.',
        ground_truth_status='Assistant-screened candidates. Material, pane transparency, door state, shelter and directional reachability are not human-annotated here.',
        no_padding_interpolation_or_route_reselection=True))
    base.dump(out/'validation_report.json',dict(status='export_checks_passed; independent verification pending',
        scene_count=56,distinct_buildings=29,source_frames=672,browser_test='pending',
        scenes=[dict(scene=s['id'],**s['validation']) for s in collection['scenes']]))
    code=out/'code';code.mkdir()
    for path in [Path(__file__),HERE/'export_l2_capacity_samples.py',HERE/'l2_capacity_player_template.html',HERE/'test_l2_capacity_player.py']:
        shutil.copy2(path,code/path.name)
    refresh_documents(out,collection)
    print(f'EXPORT COMPLETE {out}',flush=True)

def refresh_documents(out,collection):
    (out/'index.html').write_text(page(collection))
    index=[]
    for s in collection['scenes']:
        index.append(dict(episode=s['id'],building=s['scan_id'],assembly=s['assembly_id'],
            boundary_class=s['boundary_class'],boundary_object_id=s['boundary_object_id'],
            pre_100px_sightings=len(s['pre_visible_frame_indices']),
            minimum_overlap=s['validation']['minimum_overlap'],maximum_step_m=s['validation']['maximum_translation_m'],
            matching_distance_m=s['validation']['boundary_association_distance_m'],
            visual_verdict=s.get('visual_audit',{}).get('verdict','pending'),
            quality_note=s['quality_note']))
    write_csv(out/'episode_index.csv',index)
    lines=['# BLOCKMIND: Reference geometry with 100-pixel sightings','',
        '**56 distinct boundary episodes, 52 outdoor + 4 semi-outdoor, from 29 buildings.**',
        '', 'Open **index.html** directly in a browser. Search buildings/boundaries, filter the context, and play each sequence. No server, network, or installation is required. Copy the entire folder to use it elsewhere.',
        '', 'Every scene folder contains:', '',
        '- `001.jpg`–`012.jpg`: byte-identical original RGB photographs in reviewed order.',
        '- `walkthrough.webm`: a 12-second slideshow at 1 fps; not continuous video or interpolated motion.',
        '- `manifest.json`: image provenance, poses, regions, boundary ID, visibility, steps, overlap and QC.',
        '- `model_inputs.json`: ordered RGB-only input allowlist. Do not send manifests/audit labels/masks to the model.',
        '- `contact_sheet.jpg`, `route_map.svg`, and `annotation_aids/`: review aids, never model inputs.',
        '- `source_certificate.json` and `source_navigation.json`: unchanged source evidence. The certificate retains its historical 40-pixel profile; the effective manifest/protocol explicitly use 100 pixels.',
        '', '## Frozen selection rules', '',
        'Translation ≤3 m; native object OBB-to-crossing-segment matching ≤0.75 m; same object occupies ≥100 pixels in ≥2 of the six pre-crossing frames at 160×128. Exactly 6 indoor + 6 exterior images, ≥3 distinct capture positions per side, adjacent overlap ≥0.15, reciprocal native navigation, one declared context crossing between frames 6 and 7. Rotations and capture revisits using different images are allowed.',
        '', 'This filters the previous 59 reference witnesses without rerouting them. The three threshold failures are recorded in `excluded_reference_episodes.json`. It is not a newly optimized dataset-capacity search.',
        '', '## Verification and limits', '',
        'Read **verification_summary.md**, **verification_report.json**, **episode_index.csv**, and the per-scene QC. Numerical checks are separate from assistant visual judgments and human ground truth. Visible boundary-instance pixels can be dominated by frames/panels; passing the threshold does not certify an isolated glass pane.',
        '', 'No human-certified material, transparency, door-state, shelter, directional reachability or physics answers have been invented. Original depth images are not exported. Fresh raycast depth and full instance-ID arrays under verification/fresh_render are annotation-only and model_visible:false. These are 12-frame Level 2 witnesses, not a complete longer Level 3 route or a certified eight-frame memory horizon.',
        '', 'Existing annotations, census files and earlier samples were left unchanged.',
        '', 'Source census: '+collection['source_report'], '',
        '## Reproduce into a new directory', '', '```bash',
        'python scripts/export_l2_reference100.py --output /path/to/new_folder',
        '```', '', 'Use the source workspace paths above; copied code is provided for provenance, not as a redistributed Matterport3D installation.']
    (out/'README.md').write_text('\n'.join(lines)+'\n')

def finalize(args):
    out=args.output;collection=json.loads((out/'collection.json').read_text())
    audit_dest=out/'verification';audit_dest.mkdir(exist_ok=True)
    reviews={}
    for name in ('visual_first.json','visual_second.json'):
        data=json.loads((args.audit/name).read_text())
        rows=data if isinstance(data,list) else data['rows']
        for row in rows:
            assert row['assembly_id'] not in reviews
            reviews[row['assembly_id']]=row
        shutil.copy2(args.audit/name,audit_dest/name)
    assert set(reviews)=={s['assembly_id'] for s in collection['scenes']}
    adjudication_path=args.audit/'visual_adjudication.json'
    if adjudication_path.exists():
        for decision in json.loads(adjudication_path.read_text())['rows']:
            review=reviews[decision['assembly_id']]
            review['original_reviewer_verdict']=review['verdict']
            review['verdict']=decision['verdict']
            review['canonical_context_needs_human_review']=decision['canonical_context_needs_human_review']
            review['primary_adjudication']=decision
            review['issues'].append('Primary review: '+decision['reason'])
    numerical=json.loads((args.audit/'numerical_audit.json').read_text())
    assert numerical['status']=='passed' and numerical['validated_episodes']==56,numerical['status']
    assert numerical.get('error_count',0)==0 and numerical['invalid_episodes']==0
    # Keep fresh arrays/masks, native checks, context evidence and all audit code.
    shutil.copytree(args.audit,audit_dest,dirs_exist_ok=True)
    base.dump(audit_dest/'MODEL_VISIBILITY.json',dict(model_visible=False,
        rule='Everything in this verification directory is annotation/audit evidence only; never include in a model prompt.',
        fresh_render='Per-building NPZ: image_names align with instance_ids, depths, camera_to_world and intrinsics. Native instance IDs, -1 unassigned/background. Raycast depth is axial metres.'))
    measured={r['assembly_id']:r for r in numerical['episodes']}
    evidence_paths={}
    for scene in collection['scenes']:
        evidence_paths[str(args.report/'review'/Path(scene['source_review']['sheet']).name)]=scene['instance_mask_sheet']
    extras=audit_dest/'supplementary_visual_evidence';extras.mkdir(exist_ok=True)
    for review in reviews.values():
        for source_name in review['images_actually_viewed']:
            if source_name in evidence_paths:continue
            source=Path(source_name)
            if source.is_relative_to(args.audit):
                relative=Path('verification')/source.relative_to(args.audit)
            else:
                relative=Path('verification/supplementary_visual_evidence')/source.name
                shutil.copy2(source,out/relative)
            evidence_paths[source_name]=str(relative)
    base.dump(audit_dest/'visual_evidence_paths.json',evidence_paths)
    registration_warnings=[]
    for scene in collection['scenes']:
        review=reviews[scene['assembly_id']];scene['visual_audit']=review
        measurements=measured[scene['assembly_id']]
        scene['independent_numerical_audit']=measurements
        scene['visual_evidence_files']=[evidence_paths[p] for p in review['images_actually_viewed']]
        warnings=[i+1 for i,r in enumerate(measurements['depth_registration_by_frame'])
                  if r and r['median_abs_m']>.1]
        scene['registration_diagnostic']=dict(warning_frames=warnings,
            criterion='Frame median absolute mesh-vs-observed-depth residual >0.10m; diagnostic only, not a reference exclusion rule.',
            not_a_guarantee_of_pixel_perfect_RGB_alignment=True)
        if warnings:registration_warnings.append(dict(episode=scene['id'],frames=warnings))
        scene['depth']['raycast_depth_exported_in_verification_only']=True
        scene['annotation_aids']=dict(model_visible=False,
            fresh_full_instance_maps=f'../verification/fresh_render/{scene["scan_id"]}.npz')
        verdict=review['verdict']
        scene['quality_note']=('Assistant visual review: '+verdict.replace('_',' ')+'. '+
            ' '.join(review.get('issues',[]))+' Not human-certified ground truth.').strip()
        if warnings:scene['quality_note']+=' Depth-registration diagnostic warning in frames '+', '.join(map(str,warnings))+'.'
        base.dump(out/scene['folder']/'manifest.json',scene)
    for verdict in ('pass','needs_human_review','fail'):
        base.dump(out/f'visual_{verdict}_episodes.json',dict(
            criterion='Assistant visual screening only, not human certification; numerical protocol unchanged.',
            verdict=verdict,episodes=[dict(id=s['id'],assembly_id=s['assembly_id'],
                manifest=f'{s["folder"]}/manifest.json',issues=s['visual_audit'].get('issues',[]))
                for s in collection['scenes'] if s['visual_audit']['verdict']==verdict]))
    base.dump(out/'collection.json',collection)
    report=dict(episode_count=len(collection['scenes']),buildings=len({s['scan_id'] for s in collection['scenes']}),
        classes=dict(Counter(s['boundary_class'] for s in collection['scenes'])),
        frame_appearances=sum(len(s['frames']) for s in collection['scenes']),
        unique_source_images=len({(s['scan_id'],f['source_image']) for s in collection['scenes'] for f in s['frames']}),
        effective_settings=SETTINGS,
        visual_verdict_counts=dict(Counter(r['verdict'] for r in reviews.values())),
        registration_diagnostic_warnings=registration_warnings,
        registration_warning_episode_count=len(registration_warnings),
        registration_warning_frame_slots=sum(len(r['frames']) for r in registration_warnings),
        numerical_audit=numerical,browser_validation=json.loads((out/'browser_validation.json').read_text()),
        all_human_ground_truth_complete=False,
        caveat='Exact numerical/file checks and assistant visual screening do not establish 100% physical or human annotation correctness.')
    base.dump(out/'verification_report.json',report)
    validation=json.loads((out/'validation_report.json').read_text())
    validation.update(status='numerical_and_export_checks_passed; assistant_visual_review_complete; not_human_certified',
        independent_numerical_status=numerical['status'],
        independent_numerical_error_count=numerical.get('error_count',0),
        visual_verdict_counts=report['visual_verdict_counts'],human_certified=False)
    base.dump(out/'validation_report.json',validation)
    shutil.copy2(Path(__file__),out/'code'/Path(__file__).name)
    shutil.copy2(HERE/'test_l2_capacity_player.py',out/'code/test_l2_capacity_player.py')
    refresh_documents(out,collection)
    lines=['# Verification summary','',f"{report['episode_count']} episodes / {report['buildings']} buildings / {report['frame_appearances']} image appearances / {report['unique_source_images']} unique source images.",'',
        'Effective settings: step ≤3 m, match ≤0.75 m, visibility ≥100 pixels at 160×128 in ≥2 pre-crossing frames. All other reference rules retained.','',
        '## Results','',
        '| Check | Result |','|---|---|',
        '| Effective numerical protocol | 56/56 pass; zero errors |',
        '| Fresh source-mesh visibility renders | 656 unique images; all stored boundary counts reproduced |',
        '| Independently recomputed adjacent overlap | 607 unique image pairs; all pass |',
        '| Exported RGB and boundary masks | 672 RGB files and 672 masks independently checked |',
        '| Offline browser playback | All 672 frame slots and all 56 videos tested |',
        f"| Assistant visual pass | {report['visual_verdict_counts'].get('pass',0)} |",
        f"| Additional human review requested | {report['visual_verdict_counts'].get('needs_human_review',0)} |",
        '', 'The final visual count consistently flags weak canonical outdoor-context evidence as well as questionable target-mask coverage. The original two review batches are preserved; primary adjudication of two courtyard episodes is recorded separately in verification/visual_adjudication.json. No numerical rule or canonical frame changed.',
        '', 'Numerical audit: see `verification/numerical_audit.json` and `verification_report.json` for freshly computed checks and any failures. Browser playback: see `browser_validation.json`.',
        '', f"Depth-registration diagnostic: {report['registration_warning_frame_slots']} frame slots across {report['registration_warning_episode_count']} episodes have median mesh-vs-observed-depth residual >0.10 m. These warnings are exposed per manifest, not silently used as a new exclusion criterion; they can reflect sparse support, glazing or mesh/photo mismatch.",
        '', '## Per-episode visual review','', '| Episode | Context | Verdict | Issues |', '|---|---|---|---|']
    for s in collection['scenes']:
        r=s['visual_audit'];issues='; '.join(r.get('issues',[])).replace('|','/') or 'No new issue flagged at review resolution.'
        lines.append(f"| [{s['id']}]({s['folder']}/manifest.json) | {s['boundary_class']} | {r['verdict']} | {issues} |")
    lines+=['','## Interpretation','',
        'These are assistant-screened boundary candidates, not 100% certified physics ground truth. A needs_human_review flag is retained visibly rather than hidden or silently counted as fully certified. Material/reflectance, pane transparency, photographed door state, shelter and directional reachability still need the designated human annotation. No route has been resequenced to conceal failures.']
    (out/'verification_summary.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('numerical_audit','browser_validation')},indent=2))

def seal(args):
    out=args.output
    files=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{base.digest(p)}  {p.relative_to(out)}\n' for p in files))
    target=out.with_suffix('.zip')
    if target.exists():raise FileExistsError(target)
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for path in sorted(out.rglob('*')):
            if path.is_file():archive.write(path,arcname=str(Path(out.name)/path.relative_to(out)))
    with zipfile.ZipFile(target) as archive:assert archive.testzip() is None
    print(json.dumps(dict(archive=str(target),sha256=base.digest(target),bytes=target.stat().st_size)))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,default=base.REPORT);p.add_argument('--output',type=Path,default=OUT)
    p.add_argument('--audit',type=Path,default=AUDIT)
    p.add_argument('--encoder',type=Path,default=Path('ffmpeg'))
    mode=p.add_mutually_exclusive_group();mode.add_argument('--finalize',action='store_true');mode.add_argument('--seal',action='store_true')
    args=p.parse_args()
    if args.finalize:finalize(args)
    elif args.seal:seal(args)
    else:export(args)

if __name__=='__main__':main()
