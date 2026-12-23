# BLOCKMIND

![BLOCKMIND overview: one walk through a doorway, the three steps the benchmark tests, and where models fail](docs/figure1.png)

BLOCKMIND is a diagnostic benchmark that asks whether vision-language models reason about building materials, their
physics, and what happens across the boundary between indoors and outdoors, using real homes from
[Matterport3D](https://niessner.github.io/Matterport/). It has two stages:

- **Stage 1: points.** A model sees one photograph with a ring around a surface, names its material and reflectance,
  and judges its thermal mass and porosity. 1,920 scored points in all 90 Matterport3D buildings.
- **Stage 2: walks.** A model sees a walk of 12 photographs that crosses one doorway from inside to outside (56 walks in
  29 buildings) and answers questions about the surfaces, the opening, sun and rain exposure, passage, heating, which
  surfaces are the same material, whether a surface is seen again, and what it remembers from earlier photographs.
  1,996 further items in 15 question sets probe the same reasoning one question at a time.

Every answer is checked against the main annotator's labels, changed only by logged rules; two further annotators
labelled a subset to measure agreement.

This repository holds everything needed to rebuild the benchmark from Matterport3D, run models on it, and rescore the
published model answers. Apart from the small photo crops in the overview figure above (as in the paper), it contains
**no Matterport3D image**: you download the dataset, and one script rebuilds every image the benchmark shows a model,
byte for byte.

## Contents

```
annotations/          the human labels: annotator_{1,2,3}_stage{1,2}.json (annotator 1 = the benchmark key)
data/
  benchmark/          the benchmark: Stage 1 and Stage 2 items and keys, final walk frames, question sets,
                      robustness arms, splits, quality control, physics ranges (with sources), key-change log
  stage1_points/      the Stage 1 point set the items are drawn from (and its rebuilt ring images)
  stage2_walks/       the 56 walks with numbered markers (and their rebuilt frames)
  annotation_tasks/   what the annotators labelled: the Stage 2 walk definitions (photographs, sides, markers, the
                      OPENING box); the rebuilt photographs of both stages
  raytraced_exposure/ ray-traced sun and rain exposure of every marker (the second Stage 2 exposure key)
  images_manifest_stage{1,2}.jsonl   how every image is rebuilt from Matterport3D, with its sha256
  material_hierarchy.json, agreement_selection.json, fonts/
dataset/              empty: put Matterport3D here (see dataset/README.md)
scripts/              the code (below)
blockmind/            the shared package (Stage 2 runner, prompts, keys; Stage 1 dataset and catalogue)
tests/                unit tests
results/              every model answer behind the published results (one folder per model and arm, with an
                      index: results/README.md, results/index.csv), the baselines, the reference reports
provenance/           how the walks and photographs were chosen
docs/                 the benchmark, the data, running models, results and scoring
```

| Script | Does |
|---|---|
| `materialize_images.py` | rebuilds every image from Matterport3D and checks it |
| `final_s1.py`, `final_s2.py`, `final_questions.py` | build every request and run a model on Stage 1, Stage 2, the question sets (`run`), and check the data (`check`) |
| `final_backends.py`, `open_models_stage{1,2}.py`, `hf_vlm_server.py` | serving open models (vLLM or transformers) and the API clients |
| `final_closed_launch.py`, `final_closed_s{1,2}_driver.py`, `final_closed_reuse.py` | closed models (Anthropic, OpenAI, Google) through the batch APIs, with the cost settings |
| `final_pool.py`, `open_model_jobs.json` | runs the open-model jobs on free GPUs; the exact job list of the published runs |
| `final_score.py`, `final_stats.py`, `final_baselines.py` | scoring, statistics, baselines |
| `final_added_arms.py`, `final_added_arms_scores.py` | four arms that change one sentence of the prompt (the "solid block" sentence deleted or replaced, the material named beside the photograph, the "about the same" rule stated): running them, checking the requests, scoring them |
| `final_paper_evidence.py`, `final_paper_analyses.py`, `final_paper_checks.py` | the paper's further comparisons: knowing vs using, textiles, near ties, annotators scored like models, door pairs |
| `final_s1_review.py`, `final_s1_report.py` | the Stage 1 report's added analyses and its HTML / PDF version |
| `final_agreement.py` | agreement between the three annotators, and models on the points where two annotators agree |
| `final_keys.py`, `final_splits.py`, `final_ranges.py`, `final_robustness.py` | the answer keys, splits, physics ranges and robustness arms (and their checks) |
| `final_common.py`, `final_s2_prompts.py`, `final_s2_variants.py`, `final_render_s{1,2}.py`, `final_label_policy.py` | shared paths and wording, the Stage 2 prompt layer, the marker renderers, the label policy |
| `reproduce_scores.sh`, `compare_scores.py` | rescoring every published answer and comparing with the reference reports |

## Quick start

All commands run from the repository root.

**1. Environments.** The main environment builds and checks the data, rebuilds the images and sends requests; the
scoring environment computes the statistics. Serving open models needs vLLM ([docs/RUNNING_MODELS.md](docs/RUNNING_MODELS.md)).

```bash
python3.10 -m venv .venv        && .venv/bin/pip install -r requirements.txt
python3.11 -m venv .venv_stats  && .venv_stats/bin/pip install -r requirements/stats.txt
```

**2. Matterport3D.** Request access at the [Matterport3D page](https://niessner.github.io/Matterport/), accept its
terms, and download the `undistorted_color_images` of the 90 scans into `dataset/` ([dataset/README.md](dataset/README.md)).

**3. Rebuild the images** the models see (7,636 images, about 4 GB, a minute on 32 cores):

```bash
.venv/bin/python scripts/materialize_images.py
# {"images": 7636, "byte-identical": 7636}
```

**4. Check the data** against the hashes and rules recorded when it was built:

```bash
.venv/bin/python scripts/final_s1.py check --images
.venv/bin/python scripts/final_keys.py check
.venv/bin/python scripts/final_splits.py check
.venv/bin/python scripts/final_ranges.py check
.venv/bin/python scripts/final_s2.py frames check
.venv/bin/python scripts/final_questions.py check
.venv/bin/python scripts/final_robustness.py check
.venv/bin/python scripts/final_added_arms.py check
```

**5. Rescore the published answers** and compare with the reference reports (no GPU, no API; about an hour):

```bash
bash scripts/reproduce_scores.sh
```

**6. Run a model**: [docs/RUNNING_MODELS.md](docs/RUNNING_MODELS.md). Closed models need your own API keys in
`.secrets.json` (`anthropic_api_key`, `openai_api_key`, `gemini_api_key`; shipped empty; keep it out of commits once
filled: `git update-index --skip-worktree .secrets.json`), or `ANTHROPIC_API_KEY` in the environment for Anthropic.

## Published model answers

Every answer of every model in every experiment is in `results/`, one folder per model and arm:

```
results/stage1/<configuration>/<arm>/      Stage 1: main run, every robustness arm and the added arms (23 configurations)
results/stage2/<model>/<arm>/              Stage 2 walks: main, text-only, free notes and every robustness arm (14 models)
results/questions/<model>/<arm>/           question sets: main, text-only, every robustness arm and the added arm (14 models)
results/stage1_greedy_repeat/<configuration>/main/   greedy Stage 1 configurations run a second time
```

[results/README.md](results/README.md) lists every model and arm, and `results/index.csv` has one row per run folder
(model, open or closed, reasoning setting, arm, answers, valid answers).

| | Stage 1 | Stage 2 and question sets |
|---|---|---|
| Open, served locally | 16 configurations of 9 models, reasoning on and off where the model offers both: Qwen3.6-35B-A3B, Qwen3.6-27B, MiniCPM-V-4.7-35B-A3B, GLM-4.6V-Flash, Ovis2.5-9B, InternVL3.5-14B, Kimi-VL-A3B (Instruct, Thinking-2506), Molmo2-8B, LLaVA-OneVision-1.5-8B | the 7 models with reasoning: Qwen3.6-35B-A3B, Qwen3.6-27B, MiniCPM-V-4.7, GLM-4.6V-Flash, Ovis2.5-9B, InternVL3.5-14B, Kimi-VL-A3B-Thinking-2506 |
| Closed, by API | 7 models: GPT-6.2 Sol, GPT-6.2 Astra, GPT-6.3 Astra (OpenAI); Claude Sonnet 5.5, Claude Fable 5.2 (Anthropic); Gemini 4 Neon, Gemini 4 Hydrogen (Google) | the same 7 |

Every run folder records the model version, checkpoint revision, serving engine, sampling, reasoning setting and
prompt hashes (`run.json`). The paper reports balanced accuracy; the reference reports in `results/scores/reference/`
include the balanced reports behind its numbers ([docs/RESULTS.md](docs/RESULTS.md)).

## Reproducibility

- **Images.** Each image is rebuilt from the raw photographs and checked against its sha256. Byte identity needs the
  pinned Pillow (12.1.1 with libjpeg-turbo 3.1.3, zlib 1.3.1, FreeType 2.14.1, raqm 0.10.3) and the DejaVu Sans Bold
  font in `data/fonts/`; with other builds the rebuilder reports pixel-identical or different images.
- **Same requests.** A request id is the sha256 of the whole request (prompt, images, settings). The shipped code on
  the rebuilt images produces exactly the request ids found in `results/`.
- **Frozen files.** The benchmark files hold the same records the published runs read. Every path in them is relative
  to the repository root, and every sha256 they record (of inputs, outputs and images) is the sha256 of the file as
  shipped, so the `check` commands verify them.
- **Rules, not edits.** Quality-control decisions, label mappings and key rules are constants in the code; every change
  to the answer key is logged with its rule.

## Data use

Matterport3D is distributed by its authors under the [Matterport3D Terms of Use](http://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf);
you need their permission to download it, and the images rebuilt from it fall under the same terms. The JSON files in
`data/` hold derived metadata of the photographs used (camera poses, intrinsics, object labels, as other Matterport3D
task datasets do) but no image or mesh. The DejaVu fonts are under their own free licence (`data/fonts/LICENSE.dejavu.txt`).
