# Results and scoring

`results/` holds every model answer behind the published results, so anyone can rescore them against
the keys, try other scoring rules, or compare a new model on exactly the same items.

## Layout

Every model answer is in one folder per model (or configuration) and arm. The walk parts a main run was split into
when it ran are merged into one folder.

```
results/
  README.md, index.csv                     every model and arm; one row per run folder (see below)
  stage1/<config>/<arm>/                   Stage 1: main (test split) and every robustness arm (robustness subset)
  stage1_greedy_repeat/<config>/main/      greedy configurations run a second time (reproducibility check)
  stage2/<model>/<arm>/                    Stage 2 walks: final (main), final_blind (text only), final_free (free
                                           notes) and every robustness arm
  questions/<model>/<arm>/                 question sets: main, text_only and every robustness arm
  baselines/                               baseline predictions (same format)
  scores/reference/<report>/               the reference reports (below)
  agreement/reference/                     agreement between the three annotators (balanced/: as in the paper)
```

`<config>` is the configuration tag (`_think` = reasoning on; Kimi-VL runs end in `_freetext`, sent without the JSON
grammar), `<model>` the model tag or API id. Arms use `_` for `:` (`paraphrase:1` → `paraphrase_1`); a row's
`variant` field holds the arm's own name.

| Stage | Arms |
|---|---|
| Stage 1 | `main`; `stability_1-3` (sampled reruns); `paraphrase_1-5` (reworded questions); `format_free`, `format_choice` (answer format); `marker_alt` (another marker); `rotation_1-2` (option order); `object_named` (object name given); `material_1-3` (material given as text); `wording_plain`, `wording_as_laid` (the "solid block" sentence deleted / replaced), `named_photo` (material named beside the photograph; open models) |
| Stage 2 | `final`, `final_blind` (text only), `final_free` (free notes); `stability_1-3`, `stability_blind_1-3`; `paraphrase_1-5`, `paraphrase_memory_1-5` (reworded questions and memory questions); `rotation_1-3`; `marker_alt`; memory controls `memory_invariance`, `memory_notes_only`, `memory_current_photo_only`; `facts_in_text` (the walk's facts given as text) |
| Question sets | `main`, `text_only`; `paraphrase_1-5`; `rotation_1-4`; `marker_alt`; `format_on_free`, `format_on_choice` (answer format, reasoning on); `format_off_json`, `format_off_free`, `format_off_choice` (reasoning off: only the open models that can switch it off); `rule_stated` (the two heat comparisons with the "about the same" rule stated: the seven open models and one closed model per provider) |

[results/README.md](../results/README.md) gives every arm of every stage with what it changes, and the model list.
`results/index.csv` has one row per run folder: `folder, stage, model, type` (open / closed), `serving, configuration,
reasoning` (on / off), `arm, group` (main / control / robustness / exploratory / check), `items, answers, valid, description`.

## Files in a run folder

| File | Contents |
|---|---|
| `predictions.jsonl` | One row per request and sample, the scorer's input: `protocol`, `stage`, `experiment`, `family`, `item_id`, `condition`, `variant`, `sample`, `answer` (the parsed answer, field → option), `valid`, `stop_reason`, `model`, `model_version`, `request_id`, `usage` (tokens). |
| `responses.jsonl.gz` | The raw final text of every request (`request_id`, the item / sample identifiers, `response_text`, `stop_reason`), so answers can be re-parsed. Reasoning text, provider ids, costs and timings are not included. |
| `run.json` | How the run was made: model and checkpoint revision, server and its version, sampling, reasoning setting and effort, answer budgets, image settings, prompt and data hashes, the walks / points covered. |

An answer is valid only if it parses strictly (exactly the required keys, values from the option list); invalid,
missing and `not_sure` answers count as wrong. `stop_reason` shows cut-offs (a request that used its whole reasoning
budget without answering); the reports give cut-off rates per model.

## Rescoring

```bash
bash scripts/reproduce_scores.sh
```

rescores every shipped answer into `results/scores/reproduced/` and compares the result with
`results/scores/reference/`, value by value (`scripts/compare_scores.py`). The reference reports were made the same way
from these files:

| Report | Runs | What |
|---|---|---|
| `stage1_open16` | the 16 open Stage 1 configurations | the pre-registered comparisons (reference configuration MiniCPM-V-4.7 with reasoning), plain accuracy |
| `stage1_all` | the 16 + the 7 closed models | with `review_additions.json` (closed models' comparisons Holm-corrected among themselves; class composition, per-class recall, consistency between the named material and the physics band, rotation and greedy checks) and the HTML report `stage1_results.html` |
| `stage1_all_balanced` | the same | as `stage1_all` with every accuracy balanced: **the paper's Stage 1 numbers** |
| `stage2_open` | the 7 open Stage 2 models | Stage 2 and question sets, pre-registered comparisons (reference MiniCPM-V-4.7), plain accuracy |
| `stage2_all` | the 7 open + the 7 closed models | Stage 2 and question sets for every model side by side |
| `stage2_all_balanced` | the same | as `stage2_all` with every accuracy balanced: **the paper's Stage 2 and question-set numbers** |
| `stage1_paper` | the 23 Stage 1 configurations | as `stage1_all_balanced` with textiles left out of thermal mass, because the prompt asks for a solid block and the catalogue gives a textile as laid: **the paper's thermal-mass numbers** |
| `questions_paper` | the 14 models | warm after dark on the pairs whose published ranges do not overlap and that hold no textile: **the paper's after-dark numbers** |
| `stage2_shortcuts_side_rule_balanced`, `stage2_shortcuts_majority_balanced` | every model + a shortcut baseline | each model compared with the side rule and with the majority answer (balanced) |

Further analyses of the paper, in the same folder:

| Folder | Script | Files |
|---|---|---|
| `added_arms` | `final_added_arms_scores.py` | `wording.json` (thermal mass with the "solid block" sentence deleted or replaced), `named.json` (physics from the photograph, the photograph and the name, the name alone), `rule.json` (heat comparisons as asked and with the "about the same" rule stated) |
| `paper_evidence` | `final_paper_evidence.py` | `evidence.json`, `evidence.md`: the confirmatory comparisons, closed against open, reasoning on against off, knowing against using |
| `paper_analyses` | `final_paper_analyses.py` | `textiles.json`, `heating.json` (clear pairs, near ties, typical values), `humans.json` (the two further annotators scored like models), `answered.json` |
| `paper_checks` | `final_paper_checks.py` | `exposure.json` (leave one annotator out), `doors.json` (open / sealed pairs), `stage1.json` (without laminate; thermal mass per material) |

Balanced accuracy is the mean over the key's classes of the accuracy within each class (pairs and groups are classed
by their cells' keys), so a model cannot score well by always giving the most common answer.

Each `scores.json` holds, per experiment and configuration, every measure with its interval (`experiments`), the
paired comparisons with Holm-adjusted p-values (`comparisons`), rank intervals (`ranks`), the robustness arms
(`robustness`), cut-off rates, the shortcut audit and the human-parity checks; `report.md` is a readable summary.

To score a subset or a new model, pass run folders to the scorer:

```bash
.venv_stats/bin/python scripts/final_score.py score --balanced-all --runs results/stage1/glm46v_flash \
    results/mine/stage1/my_model --stages s1 --split test --reference minicpmv47_35b_a3b_fp8_think \
    --out results/mine/scores
```

Two parts of a report are not bit-reproducible: the variational-Bayes fit of the memory decay model (statsmodels
`fit_vb`; the pooled logistic fit with walk-bootstrap intervals beside it is), and the last digit of a few floats
(summation order). `compare_scores.py` skips the first and compares numbers to a relative tolerance of 1e-9.

## Agreement between annotators

`scripts/final_agreement.py --out results/agreement/reproduced` compares the main annotator with the two second
annotators: Stage 1 raw labels, the 15 scored classes and the catalogue physics; Stage 2 keys re-derived for each
annotator with the final key rules; building-bootstrap intervals; and each model scored on the points where two
annotators agree. With `--balanced-all` the material scores are balanced accuracy, as in the paper
(`results/agreement/reference/balanced/`).
