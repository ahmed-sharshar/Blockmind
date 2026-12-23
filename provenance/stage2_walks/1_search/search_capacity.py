#!/usr/bin/env python3
"""Exact 6+6 frame feasibility, multi-region sides, all boundary candidates."""
import argparse,json,time
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from exact_side_reference import find_side_path

ROOT=Path(__file__).resolve().parent
PROFILES=[dict(name='reference',step=3.,distance=.75,pixels=40,overlap=.15),
          dict(name='looser_boundary',step=3.,distance=1.,pixels=20,overlap=.15),
          dict(name='extended_3_5m',step=3.5,distance=1.,pixels=20,overlap=.15)]

def save(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,separators=(',',':'))+'\n');tmp.replace(path)

def analyze(scan):
    t0=time.monotonic()
    inv=json.loads((ROOT/'inventory_scans'/f'{scan}.json').read_text())
    graph=json.loads((ROOT/'overlap_graphs'/f'{scan}.json').read_text())
    frames=graph['frames'];names=sorted(frames);ix={n:i for i,n in enumerate(names)}
    fr=[frames[n] for n in names]
    caps={i:f['capture_id'] for i,f in enumerate(fr)}
    classes={i:f.get('context_class',inv['captures'][f['capture_id']]['context_class']) for i,f in enumerate(fr)}
    preferred={i for i,f in enumerate(fr) if abs(f['pitch_deg'])<=10}
    edge_lookup={tuple(sorted((ix[e['a']],ix[e['b']]))):e for e in graph['edges']}
    cross_view_edges=defaultdict(list)
    for (a,b),e in edge_lookup.items():
        if classes[a]=='indoor' and classes[b] in ('outdoor','semi_outdoor'):
            cross_view_edges[(caps[a],caps[b])].append((a,b,e))
        elif classes[b]=='indoor' and classes[a] in ('outdoor','semi_outdoor'):
            cross_view_edges[(caps[b],caps[a])].append((b,a,e))
    adjacency_cache={};path_cache={};stats=Counter();records=[]
    def adjacency(step):
        if step not in adjacency_cache:
            adj={i:[] for i in range(len(fr))}
            for (a,b),e in edge_lookup.items():
                if e['distance_m']<=step+1e-8 and e['overlap']>=.15-1e-8 and classes[a]==classes[b]:
                    adj[a].append(b);adj[b].append(a)
            adjacency_cache[step]=adj
        return adjacency_cache[step]
    def side(start,profile,oid=None):
        key=(start,profile['step'],oid,profile['pixels'] if oid is not None else None)
        if key in path_cache:return path_cache[key]
        adj=adjacency(profile['step'])
        # At most five frame edges from crossing; this restriction is exact.
        reached={start};front={start}
        for _ in range(5):
            front={j for i in front for j in adj[i]}-reached;reached.update(front)
            if not front:break
        visible={i for i in reached if oid is not None and fr[i]['object_pixels'].get(str(oid),0)>=profile['pixels']}
        max_h=min(6,len(preferred&reached))
        answers=[]
        for need_h in range(max_h,-1,-1):
            answer=find_side_path(start,adj,caps,allowed=reached,visible=visible,length=6,
                minimum_captures=3,minimum_visible=2 if oid is not None else 0,
                preferred=preferred,minimum_preferred=need_h)
            stats['exact_side_calls']+=1
            stats.update({'side_'+k:v for k,v in answer['stats'].items()})
            answers.append({'minimum_horizontal':need_h,'path_found':answer['path'] is not None,
                'negative_exhaustive':answer['failure_exhaustively_certified'],'stats':answer['stats']})
            if answer['path'] is not None:
                result={'path':answer['path'],'horizontal_frames':need_h,'tests':answers,
                    'capture_count':len({caps[i] for i in answer['path']})}
                path_cache[key]=result;return result
        path_cache[key]={'path':None,'tests':answers,'failure_exhaustively_certified':True}
        return path_cache[key]

    for profile in PROFILES:
        for pair in inv['pairs']:
            oid=pair.get('boundary_object_id',pair.get('object_id'))
            target=pair.get('target_context_class',pair.get('context_class'))
            best=None;reasons=Counter();cross_audits=[];feasible_crossings=[]
            for cross in pair['crossings']:
                association=cross.get('association_distance_m',cross.get('distance_to_link_m'))
                if association is None:association=cross['object_distance_m']
                if cross['distance_m']>profile['step']+1e-8:
                    reasons['crossing_step_bound']+=1;continue
                if association>profile['distance']+1e-8:
                    reasons['object_association_bound']+=1;continue
                candidates=[(a,b,e) for a,b,e in cross_view_edges.get((cross['a'],cross['b']),[])
                    if classes[b]==target and e['distance_m']<=profile['step']+1e-8]
                candidates.sort(key=lambda v:(-int(v[0] in preferred)-int(v[1] in preferred),-v[2]['overlap'],names[v[0]],names[v[1]]))
                if not candidates:reasons['no_crossing_frame_pair_at_15pct_overlap']+=1
                cross_audits.append({'a':cross['a'],'b':cross['b'],'qualified_frame_pairs':len(candidates)})
                crossing_feasible=False
                for a,b,e in candidates:
                    post=side(b,profile)
                    if post['path'] is None:
                        reasons['exhaustive_exterior_six_frame_failure']+=1;continue
                    pre=side(a,profile,oid)
                    if pre['path'] is None:
                        reasons['exhaustive_indoor_six_frame_two_sighting_failure']+=1;continue
                    crossing_feasible=True
                    ordered=list(reversed(pre['path']))+post['path']
                    overlaps=[edge_lookup[tuple(sorted((i,j)))] for i,j in zip(ordered,ordered[1:])]
                    minoverlap=min(x['overlap'] for x in overlaps)
                    target_pixels=sorted((fr[i]['object_pixels'].get(str(oid),0) for i in pre['path']),reverse=True)
                    flags=cross.get('association_flags',cross.get('flags',[]))
                    quality=(-int(bool(flags)),min(pre['horizontal_frames'],post['horizontal_frames']),
                        pre['horizontal_frames']+post['horizontal_frames'],
                        min(target_pixels[1],2000),minoverlap,-association)
                    if best is not None and quality<=tuple(best['selection_quality']):continue
                    ff=[{**fr[i],'zone':'indoor' if k<6 else 'exterior'} for k,i in enumerate(ordered)]
                    visible=[k+1 for k,f in enumerate(ff) if f['object_pixels'].get(str(oid),0)>=profile['pixels']]
                    best=dict(candidate_id=pair['id'],scan_id=scan,boundary_object_id=oid,
                        canonical_object_id=f'{scan}:object:{oid}',target_context_class=target,
                        profile=profile,crossing=cross,association_distance_m=association,
                        association_flags=flags,frames=ff,l2_frames=[f['source_image'] for f in ff],
                        consecutive_overlaps=overlaps,minimum_overlap=minoverlap,crossing_frame_1based=7,
                        capture_positions_per_side=[pre['capture_count'],post['capture_count']],
                        native_regions_per_side=[sorted({f['region_id'] for f in ff[:6]}),sorted({f['region_id'] for f in ff[6:]})],
                        horizontal_frames_per_side=[pre['horizontal_frames'],post['horizontal_frames']],
                        pre_visible_frame_indices=[i for i in visible if i<=6],boundary_visible_frame_indices=visible,
                        depth_model_visible=False,physical_portal_human_certified=False,
                        selection_quality=list(quality))
                if crossing_feasible:
                    feasible_crossings.append({k:v for k,v in cross.items()
                        if k not in ('component_indoor_by_step','component_exterior_by_step','nearest_leaf','candidate_leaf')})
            records.append(dict(candidate_id=pair['id'],scan_id=scan,boundary_object_id=oid,
                canonical_object_id=f'{scan}:object:{oid}',target_context_class=target,profile=profile,
                pass_exact_12=best is not None,selected=best,rejection_reasons=dict(reasons) if best is None else {},
                crossing_feasibility_audits=cross_audits,feasible_crossings=feasible_crossings))
    result=dict(scan_id=scan,records=records,exact_search=True,search_version=2,
        statistics=dict(stats),elapsed_seconds=round(time.monotonic()-t0,3))
    out=ROOT/'search_results';out.mkdir(exist_ok=True);save(out/f'{scan}.json',result)
    return scan,len(records),sum(r['pass_exact_12'] for r in records),result['elapsed_seconds']

def summarize():
    rows=[];scans=[]
    for path in sorted((ROOT/'search_results').glob('*.json')):
        d=json.loads(path.read_text());rows.extend(d['records']);scans.append(d['scan_id'])
    summaries=[]
    for p in PROFILES:
        rr=[r for r in rows if r['profile']['name']==p['name'] and r['pass_exact_12']]
        objects={r['canonical_object_id'] for r in rr}
        summaries.append(dict(profile=p,object_context_candidates=len(rr),unique_native_boundary_objects=len(objects),
            buildings=len({r['scan_id'] for r in rr}),contexts=dict(Counter(r['target_context_class'] for r in rr)),
            multi_region_approach=sum(len(r['selected']['native_regions_per_side'][0])>1 for r in rr),
            multi_region_departure=sum(len(r['selected']['native_regions_per_side'][1])>1 for r in rr),
            candidates=[r['candidate_id'] for r in rr]))
    result=dict(completed_scans=scans,summary=summaries)
    save(ROOT/'search_summary.json',result);return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--scans',nargs='*');p.add_argument('--workers',type=int,default=8)
    p.add_argument('--force',action='store_true');p.add_argument('--summary-only',action='store_true');a=p.parse_args()
    (ROOT/'search_results').mkdir(exist_ok=True)
    scans=a.scans or [p.stem for p in (ROOT/'overlap_graphs').glob('*.json')]
    if not a.summary_only:
        todo=[s for s in scans if a.force or not (ROOT/'search_results'/f'{s}.json').exists()]
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for result in pool.map(analyze,todo):print('DONE',result,flush=True)
    d=summarize();print(json.dumps(d,indent=2),flush=True)

if __name__=='__main__':main()
