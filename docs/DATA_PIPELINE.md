# How the benchmark data was made

Everything a model sees comes from three inputs: the Matterport3D photographs (`dataset/`), the human annotations
(`annotations/`) and the walk definitions the annotators labelled (`data/annotation_tasks/stage2/`). This page traces
each file in `data/` back to them.

## Images (rebuilt by you)

`scripts/materialize_images.py` reads `data/images_manifest_stage1.jsonl` (4,488 images) and
`data/images_manifest_stage2.jsonl` (3,148 images). Each row names the output, the recipe, the raw photograph with its
sha256 (or the earlier output it builds on), every drawing parameter, and the expected sha256. The recipes
(`scripts/materialize/`, standard library and Pillow only) are the same drawing code as `scripts/final_render_s1.py`
and `final_render_s2.py`.

| Kind | Images | Output | What |
|---|---|---|---|
| `s1_site_copy` | 620 | `data/annotation_tasks/stage1/data/<task>/image.jpg` | the Stage 1 photographs as annotated (the first 500 re-encoded as JPEG quality 88, the 120 added later byte copies) |
| `s1_ring` | 1,934 | `data/stage1_points/images/` | Stage 1 items: the photograph with a ring (white, red, white; radii 16 / 14 / 11 px) at the annotated pixel |
| `s1_alt` | 1,934 | `data/benchmark/robustness/alt_marker/stage1/` | the alternative-marker arm (larger blue ring) |
| `s2_site_copy` | 656 | `data/annotation_tasks/stage2/data/images/` | the Stage 2 photographs, byte copies |
| `s2_ring` | 672 | `data/stage2_walks/images/` | walk frames with numbered ring markers and the OPENING box |
| `s2_final` | 672 | `data/benchmark/stage2_frames/images/` | the frames the Stage 2 requests use: the ring frames, with the OPENING callout removed from the 7 frames where annotator 1 marked it as another object or a wrong box |
| `q_image` | 476 | `data/benchmark/questions/images/` | question-set images (a ring on a frame) |
| `s2_alt` | 672 | `data/benchmark/robustness/alt_marker/stage2/` | alternative-marker walk frames |

## Stage 1

- `data/stage1_points/`: every annotated point, 1,934 in all. These are annotator 1's 1,485 Stage 1 points, 443
  surface markers labelled in the Stage 2 walks, and 6 closed doors from the walks. Each point carries its photograph
  (`task_id`), pixel and answers, with the labels mapped by `final_label_policy.py`. Physics answers come from the
  material catalogue (`data/material_hierarchy.json`).
- `data/benchmark/stage1/`: the items models are asked, 1,920 points after quality control (`data/benchmark/qc/`), with
  the split. It holds the key as derived (`answers_original.jsonl`) and the final key (`answers.jsonl`). Every
  difference between the two is a logged rule (`key_changes.jsonl`): the merged classes, the paint rule, and the
  physics bands from the sourced ranges (`data/benchmark/catalogue_ranges.json`, sources in
  `catalogue_ranges_sources/`).

## Stage 2

- `data/annotation_tasks/stage2/`: the 56 walks as annotated. `dataset.json` holds each frame's photograph and
  sha256, its side, the objects in view and the boundary box. `collection-tasks.json` holds the markers and their
  position in every frame, the OPENING box and the direction texts.
- `data/stage2_walks/`: the questions of every walk family (`items.jsonl`), the key derived from annotator 1's
  answers, the walk definitions with numbered markers (`episodes.json`) and the facts the oracle memory conditions
  use.
- `data/benchmark/stage2_frames/`: the same walks with the frames the requests use (see `s2_final` above).
  `scripts/final_s2.py frames check` verifies that every other file is identical to `data/stage2_walks/` and that the
  7 changed frames differ only inside the callout region.
- `data/benchmark/stage2/`: the final Stage 2 key (`answers.jsonl`), the key as derived (`answers_original.jsonl`),
  the ray-traced exposure key (`answers_geokey.jsonl`, from `data/raytraced_exposure/`), the mesh-visibility key for
  re-seen markers (`answers_vgeo.jsonl`), the facts given as text in one control (`facts.json`), and the log of annotator
  1's recheck (`annotation_recheck_log.json`, used by the human-parity analysis).
- `data/benchmark/questions/`: the 1,996 question-set items, their keys and subsets, built from the same walks and keys.
- `data/benchmark/robustness/`: the rewordings (`paraphrases.json`), the answer-format ablation, the memory controls and
  the alternative-marker style.
- `data/benchmark/splits.json`: dev (6 one-walk buildings and their points; never reported) and test, the robustness
  subset and the anchor set.

## Checks

Every file in `data/benchmark/` was written by the scripts in `scripts/` with a manifest of the sha256 of its inputs
and outputs, and every change to a key is logged with its rule. The `check` commands in the README verify the files
against those records. `scripts/final_agreement.py` derives annotator 1's Stage 2 key again from
`annotations/annotator_1_stage2.json` and checks that it equals the shipped key.

How the walks and Stage 1 photographs were chosen in the first place (the search over all 90 scans, the visual
reviews) is documented in [provenance/](../provenance/README.md).
