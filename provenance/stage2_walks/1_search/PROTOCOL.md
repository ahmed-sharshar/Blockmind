# Independent audit protocol for final capacity variants

This note specifies how to interpret the census. It does not change existing
annotations, older census artifacts, or the production website.

## Exact image-route feasibility

For a fixed candidate physical-boundary association and crossing frame pair
`(a, b)`, build an image graph whose vertices are original RGB images. An edge
requires the declared symmetric overlap threshold. Different capture positions
additionally require a reciprocal native navigation edge and the movement
sanity bound; views at the same capture do not require a translation edge.

Each side is a six-vertex simple path in this image graph. “Simple” concerns
image identity, not capture position: different original images may revisit a
capture. Each path must cover at least three distinct capture IDs. The indoor
path must contain at least two sufficiently visible images of the SAME target
boundary object. Semantic side membership may include several native regions.

The side ending at `a` can be searched away from `a` and reversed afterward:
symmetry of overlap and reciprocity of translation make reversal valid. The
exterior side starts at `b`. Their class memberships are disjoint, so finding
one feasible side of each type is enough for a feasible 12-frame episode;
there is no cross-side image-reuse conflict or other coupling beyond the fixed
crossing pair and target identity.

An exact DFS has states `(last_frame, used_frame_set)`. Depth, visited capture
set, and target-sighting count are derivable from that set for a fixed target,
so no discarded order history affects future feasibility. Memoization must
also be scoped to the start's allowed side graph, overlap/step profile, target,
visibility threshold, target path length, and capture requirement.

Sound early failures include:

- Fewer than the remaining number of unused frames reachable within the
  remaining step budget.
- The current capture set union all optimistically reachable capture IDs has
  fewer than three IDs.
- Current sightings plus the smaller of remaining slots and optimistically
  reachable visible unused frames is below two.

The optimistic reachability computation excludes already-used images but may
ignore future frame-simplicity constraints. That can overestimate feasibility,
which is safe for pruning. It must not underestimate reachable nodes.

No beam, per-node expansion quota, score-based pruning, timeout, or random
sampling may be labelled an exhaustive negative. Interrupted searches need an
explicit `incomplete` status. Finding one valid path is sufficient to prove
availability, but its viewing quality can subsequently be optimized without
changing the capacity count.

`exact_side_reference.py` is an independent reference oracle. Its outputs
match unpruned exhaustive enumeration on 350 deterministic small random graphs
plus targeted tests for capture revisits, duplicate images, and class membership.

## What an exact negative actually establishes

Exhaustion proves absence only within the frozen image graph and boundary
associations supplied to it. It does not establish absence of an unlabelled
door, a misclassified exterior area, or a boundary hidden by incomplete mesh.
Report image-graph completeness separately from scene-context and physical
boundary completeness. Store versions/hashes of all three input sets.

## Physical doorway deduplication

The official `.house` format has a portal-count field, but all 90 local house
headers have `#portals = 0` (verified in this audit). Native `O` entries identify
segmented objects/parts; they do not provide authoritative doorway assemblies.
The same doorway can have multiple leaves, frames, sliding panels, or mirrored
assignments, while one segmented object can span more than one opening.

Do not equate any of the following:

1. Route count.
2. Native region-pair count.
3. Unique native object-ID count.
4. Geometric grouping count.
5. Certified distinct physical-boundary count.

A physical-boundary ledger should store scan ID, a doorway/group ID, linked
native object IDs, crossing supports, adjacent class/region identities, threshold
location or extent, representative RGB evidence, and grouping status. Collapse
only definite aliases/parts of the same physical aperture. Geometric proximity,
common crossing support, overlapping boxes, and aligned planes can propose
groups for review but do not by themselves certify identity.

Conversely, enumerate separately confirmed distinct apertures connecting the
same region pair. Do not collapse them simply because endpoint regions match.
An opened leaf may lie away from the aperture, and the closest object to an
entire navigation segment can be an unrelated interior door; test the actual
threshold and RGB evidence, not only whole-link distance.

## Residual uncertainty categories to count explicitly

Keep route feasibility and identity/context decisions as separate fields.
Useful mutually exclusive final disposition categories, with optional extra
flags, are:

- `exact_route_infeasible`: exhaustive negative within declared graph.
- `search_incomplete`: no capacity claim for the unfinished item.
- `context_unknown_or_mixed`: indoor/outdoor classification unresolved.
- `boundary_instance_missing_or_incorrect`: no trustworthy link to the crossed
  aperture, even if some nearby door is visible.
- `rgb_visibility_or_registration_uncertain`: mechanical render evidence not
  convincingly supported by selected RGB views.
- `physical_boundary_grouping_unresolved`: feasible and plausible but native
  objects/parts cannot yet be counted as distinct apertures.
- `assistant_screened_boundary_candidate`: inspected and plausible, not human GT.
- `human_certified_boundary`: certified by the prescribed annotation procedure.

State how many definitely duplicated routes/leaf objects were collapsed.
Unresolved identities are not extra confirmed episodes. An “upper bound” based
on object IDs is conditional on that representation and is not an upper bound
on every physical doorway in the dataset. The user's three requested variants
are protocol alternatives, not statistical confidence intervals.

Source for `.house` schema:
[Matterport official data organization](https://github.com/niessner/Matterport/blob/master/data_organization.md#house_segmentations).
