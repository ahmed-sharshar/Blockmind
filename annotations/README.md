# Annotations

All human labels of BLOCKMIND: one complete file per stage and annotator.

| File | Annotator | What |
|---|---|---|
| `annotator_1_stage1.json` | 1 (the main annotator; their labels are the benchmark key) | Stage 1: 620 photographs from all 90 Matterport3D buildings, 1,485 points |
| `annotator_1_stage2.json` | 1 | Stage 2: all 56 walks, every question of the walk form |
| `annotator_2_stage1.json`, `annotator_3_stage1.json` | 2, 3 (anonymised) | Stage 1 on 124 of the photographs, at annotator 1's 387 points (same point ids and positions; they gave object, material and reflectance) |
| `annotator_2_stage2.json`, `annotator_3_stage2.json` | 2, 3 | Stage 2 on 19 of the 56 walks (`data/agreement_selection.json`) |

The benchmark keys in `data/benchmark/` are derived from annotator 1's files by fixed rules; every change made by a
rule is logged in `data/benchmark/key_changes.jsonl`. Annotators 2 and 3 are used only to measure agreement
(`scripts/final_agreement.py`), which re-derives each annotator's Stage 2 key with the same rules and checks that
annotator 1's derivation reproduces the benchmark key exactly.

## Stage 1 files

`tasks[]`: one photograph each. `task_id` = `<scan>__<capture>_i<camera>_<yaw>` names the Matterport3D photograph
`<scan>/undistorted_color_images/<capture>_i<camera>_<yaw>.jpg`. Each task has `points[]`:

```json
{"point_id": "p_989e…",
 "position": {"x": 1196, "y": 244, "image_width": 1280, "image_height": 1024,
              "x_normalized": 0.935, "y_normalized": 0.239, "origin": "top_left"},
 "object_name": {"source": "image_class_list", "mpcat40": 1, "value": "wall"},
 "material": {"source": "recommended_list", "value": "painted drywall"},
 "reflectance": "non_reflective"}
```

Positions are pixels of the original 1280×1024 photograph. `scripts/final_label_policy.py` maps the material labels
onto the benchmark's 15 classes.

## Stage 2 files

`episodes[]`: one walk each (`episode_id` = `scene_<nnn>_<scan>_O<object>`) with `answers` for every question of the
walk form (exterior context, enclosure, shelter, the opening and its pane, glazing, door state and material, passage,
and for each marker its material, finish, reflectance, porosity, sun and rain exposure and obstructions), the quality
gates (`checks`) and `answer_provenance`. `tasks` holds the walk layout the answers refer to, matching
`data/annotation_tasks/stage2/` (the 12 photographs of each walk, the numbered markers and the OPENING box). The
file's `annotation_status` field reads `draft` because that is the annotation tool's export format; every walk is
complete.
