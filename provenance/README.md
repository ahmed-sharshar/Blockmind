# Provenance: how the walks and photographs were chosen

These files document the one-time steps that chose what the benchmark shows. Their outputs are part of `data/`
(`data/annotation_tasks/`, the image manifests), and nothing in the benchmark reruns them. They need more of
Matterport3D than the benchmark itself: `house_segmentations`, `matterport_mesh`, `undistorted_camera_parameters`,
`undistorted_depth_images`, and the Matterport3DSimulator connectivity graphs.

## Stage 2 walks (`stage2_walks/`)

A walk is 12 different photographs, 6 indoors then 6 outdoors or semi-outdoors, that crosses one doorway, with the
door seen at least twice before the crossing.

| Step | Files | What |
|---|---|---|
| 1. Search | `1_search/` | Exact search over all 90 scans for feasible walks per boundary (rules in `PROTOCOL.md`): rooms and outdoor regions from the house segmentations, routes on the navigation graph, door visibility on the mesh, then visual review of the photographs (`reviews/`; region-label corrections in `build_capacity_inventory.py`). Result: 59 boundaries in 29 buildings (`summary.json`). |
| 2. Export | `2_export/` | The walks whose boundary is at least 100 pixels in its reference view: 56 walks (`export_walks.py`, kept as the record of this step: it built on the search stage's sample exporter, which is not included). Door-direction proposals (`door_directions.py`). |
| 3. Audit | `3_audit/` | Independent check of the export with two visual passes and an adjudication (`selection.json`, `visual_adjudication.json`). `audit_walks.py` also writes each walk's mesh-derived geometry, which the question-set builder uses to propose boundary cells. |
| 4. Walk definitions | `4_walk_definitions/` | `build_dataset.py` writes `data/annotation_tasks/stage2/dataset.json`, and `create_collection_tasks.cjs` writes `collection-tasks.json`: the markers the annotators labelled, with their position in every frame, and the OPENING box. |

## Ray-traced exposure key (`stage2_raytraced_key/`)

`raycast_labels.py --omni` casts sun and rain rays from every marker against the mesh (with
`blockmind/level2/raycast.py`) and writes `data/raytraced_exposure/`, the second exposure key beside the annotator's.

## Stage 1 photographs (`stage1_photos/`)

`select_photos.py` chose the Stage 1 photographs from the Matterport3D object labels, covering every building and
the material classes. `add_rare_classes.py` added 120 photographs of rare classes (mirrors, blinds), and
`write_task_photos.py` wrote the photographs the annotators labelled.
