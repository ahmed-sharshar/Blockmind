# BLOCKMIND Level 2: expanded dataset-capacity census

Date: 2026-09-18. All **90 local Matterport3D scans** were screened.

## Result to use

The current **assistant-RGB-screened, deduplicated capacity is 59 / 62 / 67 distinct boundary episodes** under the three requested variants. These are usable pre-annotation candidates, not completed human-certified benchmark ground truth or a proven absolute maximum over every physical doorway in Matterport3D.

| Variant | Maximum translation step | Native boundary-object matching distance | Visibility threshold | Distinct screened boundaries | Open-air outdoor | Semi-outdoor | Distinct buildings |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reference | 3.0 m | 0.75 m | 40 pixels | **59** | 55 | 4 | **29** |
| Looser boundary matching | 3.0 m | 1.00 m | 20 pixels | **62** | 58 | 4 | **29** |
| Looser matching + 3.5 m allowance | 3.5 m | 1.00 m | 20 pixels | **67** | 60 | 7 | **30** |

The sets are nested: loosening matching/visibility adds **3 boundaries**, and allowing 3.5 m adds **5 more**. The total combined capacity is **67**, not the sum of the three rows. The looser-matching variant changes both association distance and visibility threshold; its gain cannot be attributed to either change in isolation.

If “distinct houses” means **at most one episode per building**, the capacities are **29 / 29 / 30**, not 59 / 62 / 67. Multiple genuinely different boundary openings within a building are included in the boundary totals.

“Semi-outdoor” follows the project enclosure taxonomy, including garages. A roofed, open-sided porch can be outdoor; a roof alone does not make it an enclosed semi-outdoor area.

## Fixed rules in every variant

- Exactly **12 different original RGB images**, with **6 before and 6 after** the indoor-to-exterior crossing.
- At least **3 physically distinct capture positions on each side**. Rotation-in-place is permitted. A position can be revisited using a different original view; an RGB image cannot repeat.
- Every consecutive image pair has symmetric, occlusion-aware, mesh-supported image overlap **at least 0.15**. This is measured from the images' camera geometry and mesh-visible surfaces, not inferred from translation distance.
- Every translation follows a **reciprocal unobstructed edge of the native R2R-style navigation graph**, never an MST over positions.
- The same designated native boundary-object ID has the required visible area in at least **2 delivered pre-crossing frames**.
- Exactly one indoor-to-**outdoor OR semi-outdoor** class transition in the image route, followed by RGB screening of the actual crossing. Multiple indoor native regions may occur before it; multiple regions of the same target context may occur afterward.
- No heading-error or mandatory eye-level-image exclusion. Near-horizontal views are preferred when feasible, but this preference cannot turn an otherwise feasible candidate into a negative.
- Depth, instance masks and their cyan overlays are **annotation/audit aids only**, not model-visible inputs.

Visibility pixels are measured in a **160×128 first-hit instance render**. The association distance is from the native door-instance oriented bounding box to the **whole navigation crossing segment**, preserving the previous variants' definition. Distance to a polygon-derived threshold point is a separate diagnostic. Neither numerical proximity nor a native door label alone establishes correct boundary identity.

The 0.15 overlap threshold is an explicit project operational setting. It is **not claimed to be a verified published numerical OST-Bench threshold**. The post-crossing side stays within one exposure context, so indoor→garage→open-air is not treated as a single-transition episode.

## What changed from the earlier conservative census

The expanded search permits approaches through several connected indoor regions, allows capture revisits with different original images, and enumerates all eligible native door instances rather than selecting only the nearest object or one route per native region pair. Same-floor and small polygon-gap checks are diagnostic flags rather than automatic exclusions. The native reciprocal navigation graph remains mandatory.

This recovers valid multi-room approaches, but also exposes duplicate object labels and nearby unrelated doors. Consequently, neither the earlier shortlist nor this pass's raw native-object totals should be interpreted as distinct physical-doorway capacity.

## Automatic passes versus distinct physical boundaries

| Variant | Automatically feasible native object IDs | Accepted after RGB screening | Uncertain, withheld | Rejected | Duplicate accepted IDs collapsed | Final distinct boundaries |
|---|---:|---:|---:|---:|---:|---:|
| Reference | 102 | 89 | 3 | 10 | 30 | **59** |
| Looser matching | 116 | 99 | 3 | 14 | 37 | **62** |
| Looser + 3.5 m | 126 | 104 | 3 | 19 | 37 | **67** |

All **126** automatically passing native candidates received a canonical 12-frame RGB review, supported by rendered object-instance masks. Confirmed opposing leaves, sliding/folding panels, frame components and duplicate surface labels of the **same physical aperture** count once. Separate apertures connecting the same rooms remain separate boundaries.

All 90 native `.house` files have zero portal records. Their object IDs are not authoritative physical doorway-assembly IDs. Assembly grouping here is explicit, evidence-backed assistant screening, not human consensus. Correctly identified door-assembly instances with frame-heavy or incomplete glass geometry can be retained, but isolated-leaf/material annotation remains flagged when necessary. Where a real leaf and a trim-only instance are both available at the same tier, the exported representative prefers the leaf.

The three withheld native candidates are:

- `82sE5b5pLXE:object:464:outdoor`: mixed threshold/capture context and security-gate layout make the exact exposure crossing uncertain.
- `Uxmj2M2itWa:object:10:outdoor`: native target mask/visible door identity is inconsistent in a required pre-view.
- `rqfALeAoiTq:object:371:outdoor`: target boundary identity remains uncertain.

These are **three native candidates**, not three promised additional independent physical episodes. Rejected witnesses sometimes expose a taxonomy error or an earlier interior door; rejection of that witness is not proof that the entire building has no recoverable episode.

Two initially withheld cases (`b8cTxDM8gDG:object:113` and `p5wJjkQkbXX:object:597`) were resolved by reviewing 108 alternate original horizontal/upward views at the exact selected departure positions. These establish a roofless courtyard and a roofed but open-sided front porch respectively. Both are included in the final counts with inward-facing canonical-view quality warnings; the 12-frame sequences and numerical criteria did not change. Requiring an outward-facing departure image would be an additional criterion that was not requested. The earlier intermediate totals 57/60/65 are superseded by **59/62/67**. See [context evidence](evidence/context_recheck_sources.json).

## Verification and completeness

- 90/90 scan inventories completed without errors; 32 scans had eligible native boundary candidates.
- 134 candidate object/context units × 3 profiles = **402** decisions; **344** passing route certificates and **58** negatives under the frozen inventory and settings.
- **33,948** original camera views covered: 15,660 cached renders reused and 18,288 new renders.
- **1,398,906** eligible image pairs covered: 632,070 previously tested pairs safely reused and 766,836 newly measured. A missing old edge was reused as a negative only where the old adjacency established that the pair had actually been tested.
- **1,279 unique selected adjacent image pairs** independently recomputed; no disagreement above one pixel and no structural certificate errors.
- Exact target masks re-rendered for **1,062 unique canonical review images** across all 32 active scans; zero cached-count mismatches.
- Five exact-solver tests passed, including **350 random small graphs checked against unpruned brute force**.
- All selected six-frame sides also have three distinct native XYZ positions, not merely three different capture identifiers.

For each allowed crossing image pair, the route solver exhaustively tests six-frame simple image paths on each side. It uses sound reachability pruning and memoization, not a beam search, timeout or random-route sample. Six frames can use at most five translations, so limiting rendered approach positions to five graph moves from a crossing is complete for this particular 6+6 construction. See [the exact-search protocol](PROTOCOL.md).

Polygon traces and level metadata are auxiliary diagnostics: missing or overlapping polygons are common and do not independently certify physical crossing count. The report therefore distinguishes exact **image-graph feasibility** from reviewed **physical interpretation**.

## Why this is not the dataset's absolute physical maximum

The image-route search is complete **within the frozen native-object associations and region/capture classifications**. The physical-world inventory is not fully annotated:

- Of 404 native indoor-to-exterior links within 3.5 m, 189 entered the retained association pool and 215 did not.
- Among those 215, 67 cannot supply three positions on each side within the six-frame side construction; **147 have sufficient positions but no eligible native door-instance match within 1 m**, and one has only an already-identified wrong-door association.
- There are also **78 links touching unknown context labels** and two auxiliary semi-outdoor↔outdoor links, outside the main indoor-origin pool.

These are navigation **links**, not additional unique scenes. They must not be added to 67. Some may support further physical boundaries after capture-level context correction or manual boundary-object identification. Others will be duplicates or genuinely unsuitable.

Thus **67 is the current screened, deduplicated capacity demonstrated by stored witnesses under the requested loosest settings**. It is not a justified claim that Matterport3D contains only 67 potentially usable physical transitions.

## Benchmark-readiness limits

The census has not completed pane-transparency, door-state, shelter or directional reachability human ground truth, and it does not establish the requested clear/obscured/opaque quotas. Native navigation support does not prove that every pictured door/gate is open or traversable in its photographed state.

These results establish **Level 2 12-frame witnesses**. They do not automatically certify a Level 3 eight-frame horizon after the last delivered boundary/surface sighting, nor do they export the final longer Level 3 route. Those are separate selection/annotation steps. Existing material annotations, the annotation website and previous trial exports were not changed.

## Saved outputs

- [Summary JSON](summary.json) and [capacity table](capacity_by_variant.csv).
- [Screened boundary ledger by variant](screened_boundaries.csv): one row per accepted physical assembly per variant; do not sum rows across variants.
- [All 126 native-candidate decisions](candidate_review.csv): accepted, uncertain and rejected, with assembly IDs and reasons.
- [Canonical route certificates](l2_capacity_certificates.json): native object IDs, 12 source RGB filenames, capture positions, overlap measurements, visibility counts and review provenance. Relaxed tiers reuse the reviewed stricter witness when available.
- [RGB and exact-mask review gallery](review_gallery.html).
- [Independent validation summary](evidence/independent_validation_summary.json), frozen inventories/graphs/search results/reviews under `evidence/`, and implementation snapshots under `code/`.

The code snapshots preserve the original audit paths and helper imports for provenance; they are not advertised as a standalone redistributed dataset package. The source data remain under `dataset/v1/scans`; the original working audit is `.`.
