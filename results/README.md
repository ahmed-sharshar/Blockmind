# Published model answers

Every answer behind the published results, one folder per model (configuration) and experiment arm:

```
results/
  stage1/<configuration>/<arm>/          Stage 1: one photograph, one marked surface
  stage1_greedy_repeat/<configuration>/main/   Stage 1 greedy configurations repeated (a reproducibility check)
  stage2/<model>/<arm>/                  Stage 2: the twelve-photograph walks
  questions/<model>/<arm>/               the 15 question sets
  baselines/<baseline>/<stage>/          shortcut and lookup baselines, in the same format
  scores/reference/<report>/             the reference reports (docs/RESULTS.md)
  agreement/reference/                   agreement between the three annotators
  index.csv                              one row per run folder: stage, model, open / closed, reasoning, arm,
                                         items, answers, valid answers
```

Each run folder holds `predictions.jsonl` (the parsed answers the scorer reads), `responses.jsonl.gz` (the raw final text of every answer) and `run.json` (model version, serving, sampling, reasoning setting, prompt and data hashes); [docs/RESULTS.md](../docs/RESULTS.md) describes the fields. A Stage 1 configuration ending in `_think` runs the model with reasoning on; Stage 2 and the question sets always run with reasoning on except the `format_off_*` arms, which only the open models that can switch reasoning off have (the closed models and Kimi-VL-Thinking always reason). Kimi-VL folders end in `_freetext` (answers sent without the JSON grammar). A few open-model arms hold fewer answers than items x samples: requests the model never answered (they count as wrong).

## Stage 1

| Model | Folder | Type | Reasoning (main) | Arms | Answers |
|---|---|---|---|---|---|
| Claude Fable 5.2 | `stage1/claude-fable-5-2/` | closed | on | 20 | 15,644 |
| Claude Sonnet 5.5 | `stage1/claude-sonnet-5-5/` | closed | on | 20 | 15,644 |
| GPT-6.2 Astra | `stage1/gpt-6.2-astra/` | closed | on | 20 | 15,644 |
| GPT-6.2 Sol | `stage1/gpt-6.2-sol/` | closed | on | 20 | 15,644 |
| GPT-6.3 Astra | `stage1/gpt-6.3-astra/` | closed | on | 20 | 15,644 |
| Gemini 4 Hydrogen | `stage1/gemini-4-hydrogen/` | closed | on | 20 | 15,644 |
| Gemini 4 Neon | `stage1/gemini-4-neon/` | closed | on | 20 | 15,644 |
| GLM-4.6V-Flash | `stage1/glm46v_flash/` | open | off | 21 | 16,212 |
| GLM-4.6V-Flash | `stage1/glm46v_flash_think/` | open | on | 21 | 16,212 |
| InternVL3.5-14B | `stage1/internvl35_14b/` | open | off | 21 | 16,212 |
| InternVL3.5-14B | `stage1/internvl35_14b_think/` | open | on | 21 | 16,212 |
| Kimi-VL-A3B-Instruct | `stage1/kimivl_a3b_instruct_freetext/` | open | off | 21 | 16,212 |
| Kimi-VL-A3B-Thinking-2506 | `stage1/kimivl_a3b_thinking2506_freetext/` | open | on | 21 | 16,212 |
| LLaVA-OneVision-1.5-8B | `stage1/llavaov15_8b/` | open | off | 21 | 16,212 |
| MiniCPM-V-4.7-35B-A3B (FP8) | `stage1/minicpmv47_35b_a3b_fp8/` | open | off | 21 | 16,212 |
| MiniCPM-V-4.7-35B-A3B (FP8) | `stage1/minicpmv47_35b_a3b_fp8_think/` | open | on | 21 | 16,212 |
| Molmo2-8B | `stage1/molmo2_8b/` | open | off | 21 | 16,212 |
| Ovis2.5-9B | `stage1/ovis25_9b/` | open | off | 21 | 16,212 |
| Ovis2.5-9B | `stage1/ovis25_9b_think/` | open | on | 21 | 16,212 |
| Qwen3.6-27B (FP8) | `stage1/qwen36_27b_fp8/` | open | off | 21 | 16,212 |
| Qwen3.6-27B (FP8) | `stage1/qwen36_27b_fp8_think/` | open | on | 21 | 16,212 |
| Qwen3.6-35B-A3B (FP8) | `stage1/qwen36_35b_a3b_fp8/` | open | off | 21 | 16,212 |
| Qwen3.6-35B-A3B (FP8) | `stage1/qwen36_35b_a3b_fp8_think/` | open | on | 21 | 16,212 |

| Arm | Group | What |
|---|---|---|
| `main` | main | the main run: every test point |
| `format_choice` | robustness | multiple-choice letters instead of JSON |
| `format_free` | robustness | free-text answers instead of JSON |
| `marker_alt` | robustness | the alternative marker |
| `paraphrase_1` | robustness | a reworded prompt |
| `paraphrase_2` | robustness | a reworded prompt |
| `paraphrase_3` | robustness | a reworded prompt |
| `paraphrase_4` | robustness | a reworded prompt |
| `paraphrase_5` | robustness | a reworded prompt |
| `rotation_1` | robustness | answer options rotated by k places |
| `rotation_2` | robustness | answer options rotated by k places |
| `stability_1` | robustness | the main run repeated (run-to-run variation), robustness subset |
| `stability_2` | robustness | the main run repeated (run-to-run variation), robustness subset |
| `stability_3` | robustness | the main run repeated (run-to-run variation), robustness subset |
| `material_1` | exploratory | physics from the annotator's material named in text, no photograph (sample k) |
| `material_2` | exploratory | physics from the annotator's material named in text, no photograph (sample k) |
| `material_3` | exploratory | physics from the annotator's material named in text, no photograph (sample k) |
| `named_photo` | exploratory | physics from the photograph with the annotator's material named (clear-cut points) |
| `object_named` | exploratory | material and reflectance with the object's name given |
| `wording_as_laid` | exploratory | physics with that sentence replaced: the material as laid in the building |
| `wording_plain` | exploratory | physics with the “solid block” sentence deleted (clear-cut thermal-mass points) |

## Stage 2

| Model | Folder | Type | Reasoning (main) | Arms | Answers |
|---|---|---|---|---|---|
| Claude Fable 5.2 | `stage2/claude-fable-5-2/` | closed | on | 27 | 24,643 |
| Claude Sonnet 5.5 | `stage2/claude-sonnet-5-5/` | closed | on | 27 | 24,643 |
| GPT-6.2 Astra | `stage2/gpt-6.2-astra/` | closed | on | 27 | 24,643 |
| GPT-6.2 Sol | `stage2/gpt-6.2-sol/` | closed | on | 27 | 24,643 |
| GPT-6.3 Astra | `stage2/gpt-6.3-astra/` | closed | on | 27 | 24,643 |
| Gemini 4 Hydrogen | `stage2/gemini-4-hydrogen/` | closed | on | 27 | 24,643 |
| Gemini 4 Neon | `stage2/gemini-4-neon/` | closed | on | 27 | 24,643 |
| GLM-4.6V-Flash | `stage2/glm46v_flash/` | open | on | 27 | 24,602 |
| InternVL3.5-14B | `stage2/internvl35_14b/` | open | on | 27 | 24,643 |
| Kimi-VL-A3B-Thinking-2506 | `stage2/kimivl_a3b_thinking2506_freetext/` | open | on | 27 | 24,339 |
| MiniCPM-V-4.7-35B-A3B (FP8) | `stage2/minicpmv47_35b_a3b_fp8/` | open | on | 27 | 24,544 |
| Ovis2.5-9B | `stage2/ovis25_9b/` | open | on | 27 | 24,643 |
| Qwen3.6-27B (FP8) | `stage2/qwen36_27b_fp8/` | open | on | 27 | 24,564 |
| Qwen3.6-35B-A3B (FP8) | `stage2/qwen36_35b_a3b_fp8/` | open | on | 27 | 24,643 |

| Arm | Group | What |
|---|---|---|
| `final` | main | the walk with photographs: perception, exposure, passage, heating, same type, re-seen, memory |
| `final_free` | main | memory with free notes (no note format given) |
| `facts_in_text` | control | exposure with every perceptual fact of the walk given in text |
| `final_blind` | control | the same questions as text only, forced choice (no photographs) |
| `memory_current_photo_only` | control | memory: the current photograph only (the surface out of view) |
| `memory_invariance` | control | memory: every photograph so far, out of walking order |
| `memory_notes_only` | control | memory: the model's own notes only, no current photograph |
| `marker_alt` | robustness | the alternative marker |
| `paraphrase_1` | robustness | a reworded prompt (photograph tasks) |
| `paraphrase_2` | robustness | a reworded prompt (photograph tasks) |
| `paraphrase_3` | robustness | a reworded prompt (photograph tasks) |
| `paraphrase_4` | robustness | a reworded prompt (photograph tasks) |
| `paraphrase_5` | robustness | a reworded prompt (photograph tasks) |
| `paraphrase_memory_1` | robustness | a reworded prompt (memory tasks, notes rewritten) |
| `paraphrase_memory_2` | robustness | a reworded prompt (memory tasks, notes rewritten) |
| `paraphrase_memory_3` | robustness | a reworded prompt (memory tasks, notes rewritten) |
| `paraphrase_memory_4` | robustness | a reworded prompt (memory tasks, notes rewritten) |
| `paraphrase_memory_5` | robustness | a reworded prompt (memory tasks, notes rewritten) |
| `rotation_1` | robustness | answer options rotated by k places |
| `rotation_2` | robustness | answer options rotated by k places |
| `rotation_3` | robustness | answer options rotated by k places |
| `stability_1` | robustness | the single-answer tasks of final repeated |
| `stability_2` | robustness | the single-answer tasks of final repeated |
| `stability_3` | robustness | the single-answer tasks of final repeated |
| `stability_blind_1` | robustness | final_blind repeated |
| `stability_blind_2` | robustness | final_blind repeated |
| `stability_blind_3` | robustness | final_blind repeated |

## Question sets

| Model | Folder | Type | Reasoning (main) | Arms | Answers |
|---|---|---|---|---|---|
| Claude Fable 5.2 | `questions/claude-fable-5-2/` | closed | on | 14 | 19,558 |
| Claude Sonnet 5.5 | `questions/claude-sonnet-5-5/` | closed | on | 15 | 21,562 |
| GPT-6.2 Astra | `questions/gpt-6.2-astra/` | closed | on | 14 | 19,558 |
| GPT-6.2 Sol | `questions/gpt-6.2-sol/` | closed | on | 15 | 21,562 |
| GPT-6.3 Astra | `questions/gpt-6.3-astra/` | closed | on | 14 | 19,558 |
| Gemini 4 Hydrogen | `questions/gemini-4-hydrogen/` | closed | on | 15 | 21,562 |
| Gemini 4 Neon | `questions/gemini-4-neon/` | closed | on | 14 | 19,558 |
| GLM-4.6V-Flash | `questions/glm46v_flash/` | open | on | 18 | 22,804 |
| InternVL3.5-14B | `questions/internvl35_14b/` | open | on | 18 | 22,804 |
| Kimi-VL-A3B-Thinking-2506 | `questions/kimivl_a3b_thinking2506_freetext/` | open | on | 15 | 21,562 |
| MiniCPM-V-4.7-35B-A3B (FP8) | `questions/minicpmv47_35b_a3b_fp8/` | open | on | 18 | 22,804 |
| Ovis2.5-9B | `questions/ovis25_9b/` | open | on | 18 | 22,804 |
| Qwen3.6-27B (FP8) | `questions/qwen36_27b_fp8/` | open | on | 18 | 22,804 |
| Qwen3.6-35B-A3B (FP8) | `questions/qwen36_35b_a3b_fp8/` | open | on | 18 | 22,804 |

| Arm | Group | What |
|---|---|---|
| `main` | main | every item of the 15 question sets |
| `text_only` | control | the same items as text only (no photographs) |
| `format_off_choice` | robustness | answer format (JSON, free text, multiple choice), reasoning off where the model can switch it off |
| `format_off_free` | robustness | answer format (JSON, free text, multiple choice), reasoning off where the model can switch it off |
| `format_off_json` | robustness | answer format (JSON, free text, multiple choice), reasoning off where the model can switch it off |
| `format_on_choice` | robustness | answer format (JSON, free text, multiple choice), reasoning on |
| `format_on_free` | robustness | answer format (JSON, free text, multiple choice), reasoning on |
| `marker_alt` | robustness | the alternative marker |
| `paraphrase_1` | robustness | a reworded prompt |
| `paraphrase_2` | robustness | a reworded prompt |
| `paraphrase_3` | robustness | a reworded prompt |
| `paraphrase_4` | robustness | a reworded prompt |
| `paraphrase_5` | robustness | a reworded prompt |
| `rotation_1` | robustness | answer options rotated by k places |
| `rotation_2` | robustness | answer options rotated by k places |
| `rotation_3` | robustness | answer options rotated by k places |
| `rotation_4` | robustness | answer options rotated by k places |
| `rule_stated` | exploratory | the two heat comparisons with the rule for “about the same” stated |

## Stage 1 greedy repeat

The greedy open configurations' main run repeated once on the robustness subset (9 configurations), to measure how far a greedy run reproduces itself. Its rows carry the variant `main`, so it is kept apart from `stage1/`.

The robustness subset, the arms and how each is scored are described in [docs/BENCHMARK.md](../docs/BENCHMARK.md).
