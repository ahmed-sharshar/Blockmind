# Dataset

BLOCKMIND is built entirely on Matterport3D (90 buildings). Setup steps are in
[dataset/README.md](../dataset/README.md); this page says what the benchmark takes from the dataset.

## What the benchmark reads from Matterport3D

Only the **`undistorted_color_images`** (1280×1024 JPEG photographs): 1,266 of them, from all 90 scans, listed in
`dataset/required_photos.txt`. Every image a model sees is made from one of them by `scripts/materialize_images.py`:

- Stage 1: the photograph with a ring around the annotated point (1,934 points), and an alternative-marker version.
- Stage 2: 672 walk frames (56 walks × 12 photographs from 29 scans) with numbered ring markers and the OPENING box,
  the question-set images, and the alternative-marker frames.

The photographs are used at full size, never cropped. Closed models received the Stage 2 and question-set photographs
resized to 960×768 at send time.

## Derived metadata in `data/`

| File | Holds |
|---|---|
| `data/annotation_tasks/stage2/dataset.json` | the 56 walks: each frame's photograph and sha256, side (indoor / outdoor), camera pose and intrinsics, the objects in view (Matterport3D object ids, mpcat40 categories), the boundary box, mesh-projected marker proposals |
| `data/annotation_tasks/stage2/collection-tasks.json` | the markers the annotators labelled and their position in every frame, the OPENING box, direction texts |
| `data/images_manifest_stage{1,2}.jsonl` | for every image: the source photograph and its sha256, the drawing parameters, the expected sha256 |
| `data/raytraced_exposure/` | ray-traced sun and rain exposure of every marker, cast against the Matterport3D meshes |

No photograph, depth image, mesh or segmentation is included. The material hierarchy (`data/material_hierarchy.json`)
and the physics ranges with their sources (`data/benchmark/catalogue_ranges.json`, `catalogue_ranges_sources/`) are
the project's own.

## Terms

Matterport3D may only be used under its [Terms of Use](http://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf) (academic,
non-commercial research). The images rebuilt from it by this repository fall under the same terms: do not
redistribute them. Cite Matterport3D (Chang et al., *Matterport3D: Learning from RGB-D Data in Indoor Environments*,
3DV 2017) when you use the benchmark.
