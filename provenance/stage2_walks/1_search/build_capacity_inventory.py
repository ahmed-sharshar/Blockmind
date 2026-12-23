#!/usr/bin/env python3
"""All-house capacity inventory with multi-region routes and object-instance units.

Reads native data without modification. Geometry diagnostics are not certified GT.
"""
from pathlib import Path
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
import importlib.util,json,sys,time,math
import numpy as np

ROOT=Path('.')
EVIDENCE=Path('provenance/stage2_walks/1_search/census/evidence')

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod;spec.loader.exec_module(mod);return mod

old=module('capacity_prior_inventory','build_candidate_inventory.py')
trial,boundary,Poly=old.trial,old.boundary,old.prior.Poly

CORRECTIONS={
    ('JmbYfDe2QKZ',6):('indoor','prior RGB review: false native exterior region'),
    ('EU6Fwq7SyZv',12):('unknown','prior RGB uncertain enclosed gallery/vestibule'),
    ('82sE5b5pLXE',13):('unknown','prior RGB mixed indoor/outdoor assigned captures'),
    ('D7N2EKCX4Sj',1):('outdoor','prior RGB open-sided outdoor dining pavilion'),
    ('Uxmj2M2itWa',4):('outdoor','prior RGB exterior stairs/circulation'),
    ('Uxmj2M2itWa',18):('outdoor','prior RGB open-air colonnade'),
    ('SN83YJsR3w2',20):('outdoor','prior RGB outdoor brick stairs'),
    ('XcA2TqTSSAj',16):('outdoor','prior RGB exterior pool stairs'),
    ('PX4nDJXEHrG',30):('outdoor','prior RGB exterior stairs/landing'),
    ('q9vSo1VnCiC',9):('outdoor','prior RGB outdoor pergola dining'),
    ('vyrNrziPKCB',32):('outdoor','prior RGB outdoor stairs'),
    ('vyrNrziPKCB',37):('outdoor','prior RGB exterior entrance arch'),
    ('vyrNrziPKCB',47):('semi_outdoor','current RGB review: same garage as native region24'),
    ('PX4nDJXEHrG',3):('semi_outdoor','current RGB opener and overhead roller tracks: garage origin'),
}

def save(path,data):path.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')

def taxonomy(scan,regs,reviewed):
    result={}
    for rid,r in regs.items():
        code=r['code']
        native='outdoor' if code in {'p','x','y'} else 'semi_outdoor' if code=='g' else 'unknown' if code=='Z' else 'indoor'
        value={'context_class':native,'evidence':'native_room_code_not_individually_RGB_certified','native_code':code}
        if (scan,rid) in reviewed:
            row=reviewed[(scan,rid)]
            value.update(context_class=row['boundary_class'],evidence=row.get('note','reviewed region taxonomy'))
        if (scan,rid) in CORRECTIONS:
            value.update(zip(('context_class','evidence'),CORRECTIONS[(scan,rid)]))
        result[rid]=value
    return result

def reach(start,graph,limit,max_hops=5):
    found={start:0};todo=[start]
    for depth in range(max_hops):
        nxt=[]
        for key in todo:
            for other,dist in graph[key]:
                if dist<=limit and other not in found:found[other]=depth+1;nxt.append(other)
        todo=nxt
        if not todo:break
    return found

def point_obb(obj,point):return boundary.segment_obb(obj,point,point)[0]

def crossing_diagnostic(a,b,ra,rb,regs,polys,classes):
    pa,pb=np.asarray(a),np.asarray(b)
    distance=float(np.linalg.norm(pb-pa))
    polygon_gap=trial.polygon_distance(regs[ra]['polygon'],regs[rb]['polygon'])
    result={'same_native_level':regs[ra]['level']==regs[rb]['level'],
        'camera_height_change_m':abs(float(pb[2]-pa[2])),
        'polygon_gap_m':float(polygon_gap) if math.isfinite(polygon_gap) else None,
        'endpoint_inside_assigned_polygon':[bool(polys[ra].inside([pa],.12)[0]),bool(polys[rb].inside([pb],.12)[0])],
        'threshold_point_m':None,'threshold_status':'unavailable',
        'intervening_context_classes':[],'intervening_region_ids':[],'context_trace_status':'not_certified'}
    if polys[ra].good and polys[rb].good:
        tt=np.linspace(0,1,2001);points=pa+tt[:,None]*(pb-pa)
        ia=polys[ra].path.contains_points(points[:,:2]);ib=polys[rb].path.contains_points(points[:,:2])
        exits=np.flatnonzero(ia[:-1]&~ia[1:]);entries=np.flatnonzero(~ib[:-1]&ib[1:])
        result.update(native_indoor_exit_count=len(exits),native_exterior_entry_count=len(entries))
        if len(exits)==1 and len(entries)==1:
            ti=(tt[exits[0]]+tt[exits[0]+1])/2;to=(tt[entries[0]]+tt[entries[0]+1])/2
            t=float((ti+to)/2);point=pa+t*(pb-pa)
            gap=float(abs(ti-to)*distance)
            result.update(threshold_point_m=point.tolist(),threshold_fraction=t,
                polygon_boundary_gap_along_link_m=gap,
                threshold_status='native_endpoint_polygon_transition' if result['same_native_level'] and all(result['endpoint_inside_assigned_polygon'])
                    and gap<=.5 else 'native_polygon_transition_flagged_geometry')
    # Diagnostic third-region support; no old floor/gap gate is imposed.
    if result['same_native_level']:
        pp=np.linspace(pa,pb,41);own=polys[ra].inside(pp,.02)|polys[rb].inside(pp,.02)
        lo,hi=pp[:,:2].min(0),pp[:,:2].max(0)
        for rid,r in regs.items():
            poly=polys[rid]
            if rid in (ra,rb) or r['level']!=regs[ra]['level'] or not poly.good:continue
            if np.any(poly.lo>hi+.01) or np.any(poly.hi<lo-.01):continue
            if (poly.inside(pp,.01)&~own).any():
                result['intervening_region_ids'].append(rid)
                result['intervening_context_classes'].append(classes[rid]['context_class'])
        result['intervening_context_classes']=sorted(set(result['intervening_context_classes']))
        result['context_trace_status']='intervening_regions_require_review' if result['intervening_region_ids'] else 'no_intervening_region_detected_at_41_samples'
    return result

def analyze(scan,reviewed):
    t0=time.time();regs,mapping,objects=trial.parse_house(scan)
    nav,navpath=old.prior.nav_load(scan)
    classes=taxonomy(scan,regs,reviewed)
    polys={rid:Poly(r['polygon']) for rid,r in regs.items()}
    nodes={n['image_id']:n for n in nav if n['included'] and mapping.get(n['image_id']) in regs}
    indices={n['image_id']:i for i,n in enumerate(nav)}
    positions={key:trial.position(n) for key,n in nodes.items()}
    captures={k:{'region_id':mapping[k],'source_region':mapping[k],
        'context_class':classes[mapping[k]]['context_class'],'context_evidence':classes[mapping[k]]['evidence'],
        'native_region_code':regs[mapping[k]]['code'],'native_level':regs[mapping[k]]['level'],
        'position_m':positions[k].tolist(),'frames':[]} for k in nodes}
    within=[];raw_cross=[];unknown_links=[];auxiliary=[];long_cross=[]
    graph={k:[] for k in nodes}
    for key,node in nodes.items():
        i=indices[key]
        for j,flag in enumerate(node['unobstructed']):
            if not flag or j<=i or not nav[j]['included'] or not nav[j]['unobstructed'][i]:continue
            other=nav[j]['image_id']
            if other not in nodes:continue
            a,b=key,other;ca,cb=captures[a]['context_class'],captures[b]['context_class']
            distance=float(np.linalg.norm(positions[b]-positions[a]))
            base={'a':a,'b':b,'distance_m':distance,'reciprocal_unobstructed':True,
                'region_a':mapping[a],'region_b':mapping[b],'class_a':ca,'class_b':cb,
                'same_native_level':regs[mapping[a]]['level']==regs[mapping[b]]['level']}
            if ca!=cb and distance>3.5:long_cross.append(base)
            if distance>3.5:continue
            if ca=='unknown' or cb=='unknown':unknown_links.append(base);continue
            if ca==cb:
                within.append(base);graph[a].append((b,distance));graph[b].append((a,distance));continue
            if ca=='indoor' and cb in {'outdoor','semi_outdoor'}:
                pass
            elif cb=='indoor' and ca in {'outdoor','semi_outdoor'}:
                a,b=b,a;ca,cb=cb,ca;base.update(a=a,b=b,class_a=ca,class_b=cb,region_a=mapping[a],region_b=mapping[b])
            else:
                auxiliary.append(base);continue
            raw_cross.append(base)
    leaves=[o for o in objects if boundary.kind(o['raw'])=='door_leaf_candidate']
    pairs={};unresolved=[];retained_cross=[];needed=set();reach_cache={}
    def cached_reach(key,step):
        ident=(key,step)
        if ident not in reach_cache:reach_cache[ident]=reach(key,graph,step)
        return reach_cache[ident]
    for cross in raw_cross:
        a,b=cross['a'],cross['b'];ra,rb=mapping[a],mapping[b]
        diag=crossing_diagnostic(positions[a],positions[b],ra,rb,regs,polys,classes)
        available={str(step):[len(cached_reach(a,step)),len(cached_reach(b,step))] for step in (3.0,3.5)}
        trace={**cross,**diag,'five_hop_position_counts_by_step':available}
        all_associations=[];possible_folded=[]
        for obj in leaves:
            d,t=boundary.segment_obb(obj,positions[a],positions[b])
            pd=point_obb(obj,np.asarray(diag['threshold_point_m'])) if diag['threshold_point_m'] is not None else None
            if d>1.0:
                if (pd is not None and pd<=2.0) or d<=2.0:
                    possible_folded.append({'object_id':obj['id'],'segment_distance_m':d,'threshold_point_distance_m':pd,
                        'status':'outside_requested_1m_association_bound_possible_opened_leaf_or_unrelated_object'})
                continue
            flags=[]
            if pd is None:flags.append('threshold_point_unavailable')
            elif pd>1.0:flags.append('threshold_point_distance_above_1m_opened_leaf_or_wrong_door_unresolved')
            if diag['threshold_status']=='native_polygon_transition_flagged_geometry':flags.append('threshold_geometry_uncertain')
            if diag['intervening_region_ids']:flags.append('cross_link_intervening_regions_need_context_review')
            if not diag['same_native_level']:flags.append('cross_level_boundary_requires_review')
            if not all(diag['endpoint_inside_assigned_polygon']):flags.append('capture_outside_native_floor_polygon')
            knownwrong=scan=='5LpN3gDmAk7' and obj['id']==2 and (ra,rb)==(0,2)
            if knownwrong:flags.append('known_RGB_wrong_interior_leaf_for_this_transition')
            oid=f'{scan}:object:{obj["id"]}';cid=oid+':'+cross['class_b']
            leaf={'object_id':obj['id'],'canonical_object_id':oid,'raw_category':obj['raw'],'mpcat40':obj['mpcat40'],
                'region_id':obj['region'],'center':obj['center'],'axis0':obj['axis0'],'axis1':obj['axis1'],'radii':obj['radii'],
                'distance_to_link_m':d,'nearest_link_fraction':t,'threshold_point_distance_m':pd}
            all_associations.append({**leaf,'association_flags':flags,'candidate_id':cid})
            if min(available['3.5'])<3 or knownwrong:continue
            if cid not in pairs:
                pairs[cid]={'id':cid,'scan_id':scan,'boundary_object_id':obj['id'],'canonical_object_id':oid,
                    'context_class':cross['class_b'],'target_context_class':cross['class_b'],
                    'object_metadata':leaf,'crossings':[],'indoor_regions':set(),'exterior_regions':set(),
                    'physical_portal_assembly_certified':False}
            rec={**trace,'association_distance_m':d,'association_method':'all_strict_native_door_instances_within_1m_of_whole_native_navigation_segment',
                'association_flags':flags,'nearest_leaf':leaf,'candidate_leaf':leaf,'boundary_object_id':obj['id'],
                'canonical_object_id':oid,'component_indoor_by_step':{str(step):sorted(cached_reach(a,step)) for step in (3.0,3.5)},
                'component_exterior_by_step':{str(step):sorted(cached_reach(b,step)) for step in (3.0,3.5)},
                'position_upper_bound_eligible_by_step':{str(step):cross['distance_m']<=step and min(available[str(step)])>=3 for step in (3.0,3.5)}}
            pairs[cid]['crossings'].append(rec);pairs[cid]['indoor_regions'].add(ra);pairs[cid]['exterior_regions'].add(rb)
            needed.update(cached_reach(a,3.5));needed.update(cached_reach(b,3.5))
        trace['candidate_associations_within_1m']=all_associations
        trace['possible_opened_or_folded_leaf_candidates_outside_1m']=possible_folded
        if not all_associations or min(available['3.5'])<3 or all('known_RGB_wrong_interior_leaf_for_this_transition' in x['association_flags'] for x in all_associations):
            trace['unresolved_reasons']=[]
            if not all_associations:trace['unresolved_reasons'].append('no_strict_native_door_instance_within_1m_segment')
            if min(available['3.5'])<3:trace['unresolved_reasons'].append('fewer_than_three_positions_on_a_side_within_five_moves')
            if all_associations and all('known_RGB_wrong_interior_leaf_for_this_transition' in x['association_flags'] for x in all_associations):trace['unresolved_reasons'].append('all_nearby_door_associations_known_wrong')
            unresolved.append(trace)
        else:retained_cross.append(trace)
    rows=[]
    for p in pairs.values():
        p['indoor_regions']=sorted(p['indoor_regions']);p['exterior_regions']=sorted(p['exterior_regions'])
        # Compatibility fields only; paths may use any same-class region.
        p['indoor_region']=p['indoor_regions'][0];p['exterior_region']=p['exterior_regions'][0]
        p['visual_context_review']='mixed_prior_review_and_native_taxonomy_new_crossings_require_RGB_review'
        rows.append(p)
    cameras=trial.camera_frames(scan) if needed else {}
    captures={k:v for k,v in captures.items() if k in needed}
    frames=[];missing=[]
    for k,cap in captures.items():
        for f in cameras[k]:
            if abs(f['pitch_deg'])>60:continue
            path=trial.DATA/scan/'undistorted_color_images'/f['source_image']
            if not path.exists():missing.append(f['source_image']);continue
            frames.append({**f,'capture_id':k,'region_id':cap['region_id'],'source_region':cap['region_id'],
                'context_class':cap['context_class'],'near_horizontal':abs(f['pitch_deg'])<=10})
            cap['frames'].append(f['source_image'])
        cap['near_horizontal_frames']=[f['source_image'] for f in cameras[k] if abs(f['pitch_deg'])<=10 and f['source_image'] in cap['frames']]
    within=[e for e in within if e['a'] in captures and e['b'] in captures]
    return {'scan_id':scan,'source_navigation':navpath,'all_native_included_capture_count':len(nodes),
        'region_classifications':{str(k):v for k,v in classes.items()},'frames':frames,'captures':captures,'within_edges':within,'pairs':rows,
        'all_crossclass_links_at_3_5m':len(raw_cross),'retained_crossings':retained_cross,'unresolved_crossings':unresolved,
        'unknown_context_links':unknown_links,'auxiliary_semi_outdoor_outdoor_links':auxiliary,'crossclass_links_above_3_5m':long_cross,
        'native_strict_leaf_count':len(leaves),'missing_source_images':missing,'elapsed_seconds':time.time()-t0}

def summary(scans):
    result={'completed_scans':len(scans),'candidate_native_object_class_units':sum(len(s['pairs']) for s in scans.values()),
      'captures':sum(len(s['captures']) for s in scans.values()),'frames':sum(len(s['frames']) for s in scans.values()),
      'all_indoor_to_exterior_crosslinks_at_3_5m':sum(s['all_crossclass_links_at_3_5m'] for s in scans.values()),
      'unresolved_crosslinks':sum(len(s['unresolved_crossings']) for s in scans.values()),
      'unknown_context_links':sum(len(s['unknown_context_links']) for s in scans.values()),
      'auxiliary_semi_outdoor_outdoor_links':sum(len(s['auxiliary_semi_outdoor_outdoor_links']) for s in scans.values()),'tiers':{}}
    rows=[p for s in scans.values() for p in s['pairs']]
    for step,dist in ((3.0,.75),(3.0,1.0),(3.5,.75),(3.5,1.0)):
        pp=[];clean=[]
        for p in rows:
            crosses=[c for c in p['crossings'] if c['position_upper_bound_eligible_by_step'][str(step)] and c['association_distance_m']<=dist]
            if not crosses:continue
            pp.append(p)
            if any(not c['association_flags'] for c in crosses):clean.append(p)
        result['tiers'][f's{step:.1f}_association{dist:.2f}']={'candidate_object_class_units':len(pp),
            'unique_native_object_ids':len({p['canonical_object_id'] for p in pp}),'houses':len({p['scan_id'] for p in pp}),
            'target_classes':dict(Counter(p['target_context_class'] for p in pp)),
            'units_with_some_unflagged_threshold_association':len(clean)}
    return result

def main():
    (ROOT/'inventory_scans').mkdir(exist_ok=True)
    reviewed={(r['scan_id'],r['region_id']):r for r in json.loads((EVIDENCE/'reviewed_region_classifications.json').read_text())['rows']}
    scans=sorted(p.name for p in trial.DATA.iterdir() if (p/'house_segmentations'/f'{p.name}.house').exists())
    results={};errors=[]
    policy={'source_total_houses':len(scans),'native_navigation_commit':trial.COMMIT,'native_included_reciprocal_only':True,
      'step_limits_m':[3.0,3.5],'same_floor_hardgate':False,'polygon_gap_hardgate':False,'single_region_per_side_hardgate':False,
      'one_context_class_crossing':'indoor to outdoor OR indoor to semi_outdoor; same-class side edges may join multiple regions/levels',
      'minimum_distinct_positions_each_side':3,'frames_each_side':6,'revisit_capture_with_different_original_frames_allowed':True,
      'original_frame_reuse_allowed':False,'camera_pitch_abs_max_deg':60,'heading_error_hardgate':False,
      'bounded_render_reach':'five same-class native graph moves from each crossing endpoint; exact six-frame side has at most five translations',
      'boundary_candidates':'ALL strict native leaf instances in the house within1m whole native crossing segment, grouped by native object ID and target context class',
      'association_distance_variants_m':[.75,1.0],'threshold_point_distance':'separate diagnostic, not hidden exclusion gate; inconsistent or unknown requires RGB review',
      'opened_folded_leaf_candidates_between_1_and_2m':'recorded unresolved outside specified association variants, not silently counted',
      'unknown_mixed_regions':'withheld as capture labels pending manual/capture-level context split',
      'known_wrong_specific_association':'5LpN3gDmAk7 O2 crossing region0 to2 excluded based RGB review',
      'physical_assembly_deduplication':'not yet certified; multiple native leaves may be one physical portal',
      'source_taxonomy':str(EVIDENCE/'reviewed_region_classifications.json'),
      'explicit_context_corrections':[{'scan_id':s,'region_id':r,'class':v[0],'evidence':v[1]} for (s,r),v in CORRECTIONS.items()],
      'not_yet_checked':['measured image overlap','constructive exact twelve-frame walk','target visibility in two delivered preframes','RGB crossing identity and scene context','physical doorway assembly grouping']}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures={pool.submit(analyze,scan,reviewed):scan for scan in scans}
        for f in as_completed(futures):
            scan=futures[f]
            try:
                value=f.result();results[scan]=value;save(ROOT/'inventory_scans'/f'{scan}.json',value)
                print('DONE',len(results),'/',len(scans),scan,'objects',len(value['pairs']),'frames',len(value['frames']),flush=True)
            except Exception as exc:errors.append({'scan_id':scan,'error':repr(exc)});print('ERROR',scan,repr(exc),flush=True)
    report={'policy':policy,'scans':results,'errors':errors,'summary':summary(results)}
    save(ROOT/'candidate_inventory.json',report);save(ROOT/'inventory_summary.json',{'policy':policy,'summary':report['summary'],'errors':errors})
    print(json.dumps(report['summary'],indent=2),flush=True)
    if errors:raise RuntimeError(errors)

if __name__=='__main__':main()
