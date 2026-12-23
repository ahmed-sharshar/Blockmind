# BLOCKMIND final scores

Split: **test** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 and agreement in scores.json).


## S2-P

| configuration | type | type bal. | entry | middle | reflectance bal. | finish bal. | shelter outdoor bal. | coverage |
|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 75.7 [47.9, 90.1]† | 75.7 [47.9, 90.1]† | 30.5 | 32.4 | 88.7 [77.5, 93.4] | 37.0 [26.2, 65.6]† | 57.5 [38.3, 73.0] | 100.0 |
| claude-sonnet-5-5 | 73.2 [46.6, 88.6]† | 73.2 [46.6, 88.6]† | 30.4 | 31.2 | 84.3 [73.0, 91.0] | 34.7 [24.2, 63.6]† | 45.9 [32.1, 59.3] | 100.0 |
| gemini-4-hydrogen | 77.0 [47.7, 91.3]† | 77.0 [47.7, 91.3]† | 28.5 | 28.4 | 81.0 [71.8, 90.4] | 38.2 [26.9, 67.0]† | 51.5 [39.6, 65.4] | 98.9 |
| gemini-4-neon | 77.1 [49.0, 91.0]† | 77.1 [49.0, 91.0]† | 31.1 | 32.9 | 80.5 [69.9, 89.0] | 36.6 [25.6, 64.8]† | 58.9 [40.4, 74.6] | 99.7 |
| glm46v_flash | 58.9 [34.1, 77.0]† | 58.9 [34.1, 77.0]† | 17.9 | 19.0 | 68.0 [55.4, 78.9] | 29.7 [21.0, 59.9]† | 41.1 [32.2, 56.8]† | 100.0 |
| gpt-6.2-astra | 76.9 [49.5, 89.5]† | 76.9 [49.5, 89.5]† | 32.8 | 33.8 | 89.0 [78.3, 93.9] | 35.8 [24.7, 65.4]† | 58.7 [40.4, 75.4] | 100.0 |
| gpt-6.2-sol | 76.8 [48.0, 90.8]† | 76.8 [48.0, 90.8]† | 33.7 | 33.8 | 80.5 [69.4, 88.2] | 36.2 [24.4, 65.2]† | 59.1 [39.5, 74.3] | 100.0 |
| gpt-6.3-astra | 76.8 [49.1, 90.6]† | 76.8 [49.1, 90.6]† | 32.5 | 33.5 | 88.7 [77.7, 93.7] | 37.1 [25.8, 66.3]† | 59.3 [40.1, 75.6] | 100.0 |
| internvl35_14b | 35.9 [23.0, 66.5]† | 35.9 [23.0, 66.5]† | 18.4 | 18.4 | 64.3 [53.5, 73.0] | 25.4 [16.8, 55.7]† | 37.6 [26.1, 56.3]† | 98.3 |
| kimivl_a3b_thinking2506_freetext | 29.7 [18.7, 59.8]† | 29.7 [18.7, 59.8]† | 15.3 | 16.2 | 68.6 [53.5, 77.1] | 24.0 [16.1, 54.4]† | 36.2 [24.5, 51.7]† | 76.6 |
| minicpmv47_35b_a3b_fp8 | 64.8 [37.8, 81.3]† | 64.8 [37.8, 81.3]† | 24.0 | 25.3 | 77.6 [67.5, 87.1] | 33.6 [24.0, 64.5]† | 37.8 [29.0, 52.5]† | 100.0 |
| ovis25_9b | 40.2 [25.6, 69.8]† | 40.2 [25.6, 69.8]† | 14.3 | 13.3 | 74.1 [59.7, 82.2] | 24.7 [16.0, 56.9]† | 32.8 [28.2, 49.2]† | 95.0 |
| qwen36_27b_fp8 | 70.9 [42.4, 86.5]† | 70.9 [42.4, 86.5]† | 33.0 | 32.9 | 78.6 [67.9, 87.0] | 33.3 [24.4, 64.7]† | 40.6 [30.8, 56.2]† | 99.4 |
| qwen36_35b_a3b_fp8 | 68.0 [40.3, 84.4]† | 68.0 [40.3, 84.4]† | 28.3 | 28.8 | 76.8 [65.9, 87.3] | 34.2 [23.8, 64.2]† | 34.0 [28.3, 50.1]† | 97.8 |

Counts (units / buildings / walks): type, type bal., entry, middle, coverage: 363 / 23 / 50 · reflectance bal.: 390 / 23 / 50 · finish bal.: 358 / 23 / 50 · shelter outdoor bal.: 191 / 23 / 50

Baselines on the same cells (key only): finish: majority (painted) 16.7, balanced 16.7; frequency guessing 16.7, balanced 16.7 · finish_merged: majority (painted) 20.0, balanced 20.0; frequency guessing 19.9, balanced 19.9 · reference_entry: majority (gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt) 2.7, balanced 2.7; frequency guessing 2.7, balanced 2.7 · reference_middle: majority (gypsum_or_plaster) 2.9, balanced 2.9; frequency guessing 2.8, balanced 2.8 · reference_type: majority (plaster_gypsum) 10.0, balanced 10.0; frequency guessing 9.9, balanced 9.9 · reflectance: majority (non_reflective) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · shelter: majority (overhead) 33.3, balanced 33.3; frequency guessing 33.2, balanced 33.2

## S2-O (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | kind | width | see_through | blocking | state | opening score |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 98.0 [85.4, 99.4]† | 81.9 [45.9, 90.5]† | 64.6 [46.7, 78.1]† | 94.9 [42.7, 96.4]† | 54.4 [25.4, 84.4]† | 78.8 |
| claude-sonnet-5-5 | 98.0 [85.4, 99.4]† | 79.8 [43.9, 88.6]† | 74.7 [49.8, 89.0]† | 91.8 [40.6, 95.0]† | 53.8 [23.8, 84.0]† | 79.6 |
| gemini-4-hydrogen | 98.0 [85.4, 99.4]† | 70.7 [38.5, 87.1] | 63.2 [41.2, 80.4] | 48.0 [41.8, 91.4]† | 55.0 [27.0, 84.6]† | 67.0 |
| gemini-4-neon | 98.0 [85.4, 99.4]† | 85.1 [49.2, 93.0]† | 64.6 [46.7, 78.1]† | 96.9 [45.6, 97.8]† | 54.4 [25.4, 84.4]† | 79.8 |
| glm46v_flash | 98.0 [85.4, 99.4]† | 66.0 [32.5, 79.5]† | 63.2 [41.3, 80.4] | 48.0 [41.6, 91.4]† | 64.8 [20.8, 86.6]† | 68.0 |
| gpt-6.2-astra | 98.0 [85.4, 99.4]† | 84.0 [47.6, 91.0]† | 65.7 [48.1, 78.6]† | 95.9 [44.8, 97.3]† | 53.8 [23.8, 84.0]† | 79.5 |
| gpt-6.2-sol | 98.0 [85.4, 99.4]† | 81.9 [46.8, 90.8]† | 61.5 [43.1, 77.7]† | 93.9 [43.3, 96.0]† | 54.4 [25.4, 84.4]† | 77.9 |
| gpt-6.3-astra | 98.0 [85.4, 99.4]† | 86.2 [49.3, 93.5]† | 65.7 [48.1, 78.6]† | 96.9 [45.6, 97.8]† | 54.4 [25.4, 84.4]† | 80.2 |
| internvl35_14b | 94.0 [79.5, 97.4]† | 39.0 [24.1, 70.0]† | 57.3 [38.8, 76.1]† | 94.9 [44.7, 96.7]† | 49.3 [16.2, 79.3]† | 66.9 |
| kimivl_a3b_thinking2506_freetext | 82.0 [67.6, 91.5] | 42.7 [19.5, 71.6] | 54.3 [35.1, 74.6] | 45.9 [40.1, 90.7]† | 56.2 [16.2, 81.6]† | 56.2 |
| minicpmv47_35b_a3b_fp8 | 98.0 [85.4, 99.4]† | 61.0 [32.9, 78.2] | 71.6 [44.6, 86.6] | 46.9 [38.2, 90.6]† | 51.7 [18.2, 81.1]† | 65.8 |
| ovis25_9b | 90.0 [76.4, 95.2]† | 51.1 [26.4, 76.6] | 59.5 [40.8, 76.8]† | 98.0 [49.2, 98.6]† | 50.8 [20.6, 82.2]† | 69.9 |
| qwen36_27b_fp8 | 98.0 [85.4, 99.4]† | 63.3 [33.9, 82.8] | 66.9 [41.5, 82.2] | 98.0 [49.2, 98.6]† | 57.0 [24.6, 85.4]† | 76.6 |
| qwen36_35b_a3b_fp8 | 96.0 [80.4, 98.4]† | 65.4 [36.2, 83.7] | 69.6 [41.8, 85.5] | 43.9 [33.0, 88.3]† | 57.9 [21.0, 84.7]† | 66.5 |

Counts (units / buildings / walks): kind, width, see_through, blocking, state: 50 / 23 / 50

Baselines on the same cells (key only): blocking: majority (none) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · kind: majority (door) 100.0, balanced 100.0; frequency guessing 100.0, balanced 100.0 · see_through: majority (clear) 33.3, balanced 33.3; frequency guessing 33.3, balanced 33.3 · state: majority (open) 25.0, balanced 25.0; frequency guessing 24.8, balanced 24.8 · width: majority (double_door) 33.3, balanced 33.3; frequency guessing 33.4, balanced 33.4

## S2-D

| configuration | bal. | acc | coverage |
|---|---|---|---|
| claude-fable-5-2 | 90.7 [71.5, 95.3]† | 90.7 [71.5, 95.3]† | 100.0 |
| claude-sonnet-5-5 | 87.6 [68.2, 93.3]† | 87.6 [68.2, 93.3]† | 100.0 |
| gemini-4-hydrogen | 84.8 [66.5, 91.8]† | 84.8 [66.5, 91.8]† | 98.2 |
| gemini-4-neon | 89.6 [71.0, 94.5]† | 89.6 [71.0, 94.5]† | 100.0 |
| glm46v_flash | 75.6 [54.9, 86.0] | 75.6 [54.9, 86.0] | 100.0 |
| gpt-6.2-astra | 89.8 [71.2, 95.5]† | 89.8 [71.2, 95.5]† | 100.0 |
| gpt-6.2-sol | 87.6 [70.1, 93.1]† | 87.6 [70.1, 93.1]† | 100.0 |
| gpt-6.3-astra | 86.9 [68.5, 93.1]† | 86.9 [68.5, 93.1]† | 100.0 |
| internvl35_14b | 78.0 [61.7, 86.5]† | 78.0 [61.7, 86.5]† | 100.0 |
| kimivl_a3b_thinking2506_freetext | 59.5 [39.3, 72.9] | 59.5 [39.3, 72.9] | 100.0 |
| minicpmv47_35b_a3b_fp8 | 75.3 [55.4, 83.7] | 75.3 [55.4, 83.7] | 100.0 |
| ovis25_9b | 69.1 [49.1, 80.1] | 69.1 [49.1, 80.1] | 100.0 |
| qwen36_27b_fp8 | 84.7 [60.1, 89.6]† | 84.7 [60.1, 89.6]† | 100.0 |
| qwen36_35b_a3b_fp8 | 86.7 [68.1, 92.2]† | 86.7 [68.1, 92.2]† | 100.0 |

Counts (units / buildings / walks): bal., acc, coverage: 109 / 21 / 39

Baselines on the same cells (key only): answer: majority (different) 50.0, balanced 50.0; frequency guessing 49.7, balanced 49.7

## S2-V (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | exact set | any visible bal. | per image bal. | F1 |
|---|---|---|---|---|
| claude-fable-5-2 | 29.8 [9.4, 80.3]† | 75.7 [60.1, 81.6]† | 86.4 [74.8, 90.3]† | 62.9 [53.6, 70.9] |
| claude-sonnet-5-5 | 39.9 [11.5, 82.4]† | 78.6 [61.5, 83.6]† | 88.3 [78.3, 92.4]† | 66.0 [54.0, 73.2] |
| gemini-4-hydrogen | 33.3 [10.0, 80.8]† | 82.7 [68.2, 88.0]† | 87.7 [77.8, 91.6]† | 70.5 [61.2, 77.2] |
| gemini-4-neon | 34.6 [10.9, 82.5]† | 81.4 [66.5, 87.1]† | 87.8 [75.6, 91.2]† | 70.6 [61.9, 77.5] |
| glm46v_flash | 15.7 [6.4, 74.4]† | 67.1 [52.2, 77.0] | 65.9 [57.7, 73.4] | 58.0 [48.1, 67.3] |
| gpt-6.2-astra | 21.5 [7.5, 77.1]† | 77.5 [62.2, 83.9]† | 86.1 [74.3, 90.1]† | 63.2 [54.5, 71.5] |
| gpt-6.2-sol | 30.5 [9.3, 80.4]† | 78.1 [63.1, 84.4]† | 86.0 [76.0, 90.3]† | 65.3 [56.2, 73.2] |
| gpt-6.3-astra | 31.5 [10.3, 81.6]† | 82.7 [67.7, 88.2]† | 88.1 [76.7, 92.0]† | 71.4 [62.5, 78.6] |
| internvl35_14b | 7.4 [4.0, 70.6]† | 63.4 [47.2, 73.4] | 56.5 [47.0, 63.4] | 44.9 [36.1, 53.2] |
| kimivl_a3b_thinking2506_freetext | 5.0 [4.0, 70.4]† | 59.0 [45.2, 70.2] | 61.1 [50.5, 68.1] | 54.7 [44.4, 62.7] |
| minicpmv47_35b_a3b_fp8 | 15.1 [5.7, 75.0]† | 69.1 [50.9, 77.3]† | 77.8 [65.2, 84.9]† | 57.7 [47.6, 66.2] |
| ovis25_9b | 9.9 [4.6, 72.7]† | 62.2 [48.4, 73.4] | 56.7 [48.8, 63.8] | 46.2 [37.1, 55.5] |
| qwen36_27b_fp8 | 15.6 [5.0, 75.9]† | 64.9 [48.9, 71.0]† | 74.8 [65.0, 81.6] | 45.6 [36.8, 54.6] |
| qwen36_35b_a3b_fp8 | 10.4 [3.7, 72.9]† | 53.5 [40.9, 61.5] | 64.9 [54.3, 73.2] | 33.7 [26.2, 42.6] |

Counts (units / buildings / walks): exact set, any visible bal., F1: 170 / 22 / 43 · per image bal.: 1,020 / 22 / 43

Baselines on the same cells (key only): any_visible: majority (False) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · image.10: majority (False) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · image.11: majority (False) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · image.12: majority (False) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · image.7: majority (False) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · image.8: majority (False) 50.0, balanced 50.0; frequency guessing 49.9, balanced 49.9 · image.9: majority (False) 50.0, balanced 50.0; frequency guessing 49.9, balanced 49.9 · images: majority (('none',)) 5.0, balanced 5.0; frequency guessing 5.0, balanced 5.0

## S2-A

| configuration | agreement subset bal. | annotator bal. | geometry bal. | side-rule-violating bal. | pass^3 | coverage | undecidable: not_sure |
|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 93.8 [88.6, 96.6]† | 84.0 [79.9, 88.4] | 88.7 [80.1, 92.4]† | 79.7 [69.4, 85.0]† | 79.6 [75.4, 85.1] | 98.6 | 0.0 [0.0, 65.8]† |
| claude-sonnet-5-5 | 90.6 [85.0, 94.9]† | 81.9 [78.1, 86.6] | 86.0 [77.8, 90.1]† | 65.4 [56.9, 71.5] | 78.5 [74.4, 83.8]† | 100.0 | 0.0 [0.0, 65.8]† |
| gemini-4-hydrogen | 91.5 [86.9, 95.9] | 82.1 [78.4, 87.0] | 87.3 [81.3, 91.7]† | 79.4 [71.1, 86.2] | 79.2 [75.3, 84.4] | 99.7 | 0.0 [0.0, 65.8]† |
| gemini-4-neon | 92.8 [88.6, 96.2] | 83.7 [79.9, 88.0] | 87.7 [80.4, 91.8]† | 80.7 [72.7, 86.0] | 82.1 [78.4, 86.5] | 100.0 | 0.0 [0.0, 65.8]† |
| glm46v_flash | 59.2 [50.8, 65.5]† | 58.0 [51.4, 63.7] | 56.6 [48.2, 63.4]† | 33.3 [26.1, 41.7] | 36.0 [29.4, 43.9] | 93.4 | 0.0 [0.0, 65.8]† |
| gpt-6.2-astra | 93.6 [87.8, 96.9]† | 84.1 [80.6, 89.2] | 88.5 [79.5, 92.4]† | 81.7 [72.5, 87.9] | 83.4 [80.0, 88.6] | 100.0 | 0.0 [0.0, 65.8]† |
| gpt-6.2-sol | 92.8 [88.8, 96.1] | 82.9 [79.5, 87.5] | 87.8 [79.1, 91.4]† | 80.5 [71.2, 86.3]† | 81.5 [77.9, 86.4] | 99.6 | 16.7 [1.3, 75.9]† |
| gpt-6.3-astra | 93.1 [87.2, 96.4]† | 83.3 [79.1, 87.7] | 88.4 [79.5, 92.0]† | 77.6 [66.7, 84.0]† | 82.6 [78.5, 87.2] | 100.0 | 0.0 [0.0, 65.8]† |
| internvl35_14b | 60.8 [53.8, 64.9] | 61.2 [55.0, 64.8] | 58.4 [51.9, 62.4] | 46.9 [38.3, 53.2] | 36.1 [30.4, 41.7] | 98.0 | 0.0 [0.0, 65.8]† |
| kimivl_a3b_thinking2506_freetext | 49.9 [43.1, 53.7] | 51.6 [45.8, 55.5] | 48.9 [42.4, 52.7]† | 39.6 [33.1, 46.3] | 23.1 [18.5, 29.4]† | 95.3 | 0.0 [0.0, 65.8]† |
| minicpmv47_35b_a3b_fp8 | 86.4 [82.1, 91.5] | 77.4 [73.6, 82.6]† | 82.7 [76.6, 87.6] | 67.2 [59.6, 73.5] | 67.6 [63.1, 74.2]† | 99.9 | 0.0 [0.0, 65.8]† |
| ovis25_9b | 37.1 [31.8, 42.7] | 40.3 [35.6, 44.6] | 36.9 [31.6, 42.3] | 32.5 [26.3, 39.0] | 12.5 [9.8, 19.0]† | 77.8 | 16.7 [1.3, 75.9]† |
| qwen36_27b_fp8 | 83.9 [77.8, 89.1] | 74.1 [70.3, 79.9]† | 80.3 [73.7, 85.5] | 67.1 [60.3, 76.4] | 59.8 [54.9, 68.9]† | 94.0 | 0.0 [0.0, 65.8]† |
| qwen36_35b_a3b_fp8 | 71.7 [66.2, 78.7] | 63.7 [58.8, 69.9]† | 68.4 [62.4, 75.2] | 60.2 [52.5, 66.8] | 37.9 [30.7, 49.3]† | 81.3 | 0.0 [0.0, 65.8]† |
| baseline:side_rule | 78.7 [68.3, 82.0]† | 74.6 [69.0, 78.7] | 75.3 [66.3, 77.6]† | 0.0 [0.0, 9.3]†‡ | 74.6 [69.0, 78.7] | 100.0 | 0.0 [0.0, 65.8]† |

Counts (units / buildings / walks): agreement subset bal.: 1,726 / 22 / 43 · annotator bal., pass^3, coverage: 2,702 / 22 / 43 · geometry bal.: 1,952 / 22 / 43 · side-rule-violating bal.: 735 / 22 / 43 · undecidable: not_sure: 2 / 2 / 2

Baselines on the same cells (key only): marker_1.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_1.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.9, balanced 49.9 · marker_2.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_2.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.2, balanced 50.2 · marker_3.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · marker_3.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.9, balanced 49.9 · marker_4.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_4.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_5.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.8, balanced 49.8 · marker_5.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.2, balanced 50.2 · marker_6.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.9, balanced 49.9 · marker_6.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_7.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.8, balanced 49.8 · marker_7.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 49.8, balanced 49.8 · marker_8.rain: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0 · marker_8.sun: majority (not_hit) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1

## S2-B (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | exact set | rain bal. | sunlight bal. | air bal. | visible_light bal. |
|---|---|---|---|---|---|
| claude-fable-5-2 | 42.1 [27.8, 69.7]† | 96.4 [83.8, 98.5]† | 66.3 [38.1, 76.5] | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| claude-sonnet-5-5 | 42.2 [27.9, 69.8]† | 96.4 [83.8, 98.5]† | 66.4 [38.2, 76.6] | 99.4 [88.7, 99.7]† | 78.5 [54.7, 96.4] |
| gemini-4-hydrogen | 42.1 [27.8, 69.7]† | 96.4 [83.8, 98.5]† | 66.3 [38.0, 76.5] | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gemini-4-neon | 42.5 [28.2, 70.0]† | 96.4 [83.8, 98.5]† | 66.7 [38.5, 76.9] | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| glm46v_flash | 41.6 [26.0, 64.7]† | 82.8 [69.8, 88.0]† | 75.6 [45.5, 79.7]† | 96.7 [86.3, 98.2]† | 71.2 [43.4, 80.7] |
| gpt-6.2-astra | 42.5 [28.2, 70.0]† | 96.4 [83.8, 98.5]† | 66.7 [38.5, 76.9] | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gpt-6.2-sol | 42.5 [28.2, 70.0]† | 96.4 [83.8, 98.5]† | 66.7 [38.5, 76.9] | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gpt-6.3-astra | 42.5 [28.2, 70.0]† | 96.4 [83.8, 98.5]† | 69.4 [39.8, 77.3]† | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| internvl35_14b | 30.3 [16.6, 60.9]† | 76.7 [63.1, 84.7] | 63.8 [36.6, 75.2]† | 86.7 [75.1, 90.6]† | 64.1 [44.4, 82.4] |
| kimivl_a3b_thinking2506_freetext | 28.3 [13.8, 54.8]† | 55.5 [44.7, 66.8]† | 63.1 [33.1, 69.4]† | 83.7 [72.8, 88.6]† | 60.6 [32.7, 69.7]† |
| minicpmv47_35b_a3b_fp8 | 49.5 [33.9, 72.9]† | 84.2 [71.9, 88.4]† | 82.8 [53.4, 89.9]† | 99.0 [88.0, 99.5]† | 80.8 [56.1, 92.8] |
| ovis25_9b | 25.9 [12.2, 54.3]† | 51.8 [40.4, 63.9] | 57.0 [29.3, 67.3]† | 76.5 [65.6, 83.9]† | 55.2 [30.0, 68.3] |
| qwen36_27b_fp8 | 45.6 [30.5, 70.8]† | 95.2 [83.4, 97.7]† | 67.1 [38.8, 77.3] | 95.5 [85.2, 97.4]† | 79.2 [55.5, 92.9] |
| qwen36_35b_a3b_fp8 | 45.0 [30.4, 71.3]† | 93.6 [82.3, 96.9]† | 67.8 [39.6, 78.1] | 97.0 [87.2, 98.5]† | 76.4 [54.3, 92.7] |

Counts (units / buildings / walks): exact set, rain bal., sunlight bal., air bal., visible_light bal.: 168 / 22 / 42

Baselines on the same cells (key only): channel.air: majority (True) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · channel.rain: majority (False) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · channel.sunlight: majority (True) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · channel.visible_light: majority (True) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1 · passes: majority (('sunlight', 'visible_light')) 20.0, balanced 20.0; frequency guessing 19.9, balanced 19.9

## S2-C (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | pair strict | items | items bal. | clear pairs | near-tie pairs |
|---|---|---|---|---|---|
| claude-fable-5-2 | 57.4 [46.8, 69.5] | 71.7 [60.8, 81.4]† | 71.7 [60.8, 81.4]† | 92.4 [79.1, 96.3]† | 22.4 [14.6, 42.6] |
| claude-sonnet-5-5 | 53.1 [42.7, 65.0] | 73.7 [64.1, 82.4] | 73.7 [64.1, 82.4] | 83.2 [70.8, 89.2] | 23.0 [14.7, 40.8] |
| gemini-4-hydrogen | 64.0 [51.8, 74.5] | 77.2 [65.3, 85.1]† | 77.2 [65.3, 85.1]† | 87.5 [75.4, 92.2] | 40.6 [28.3, 56.8] |
| gemini-4-neon | 64.2 [50.5, 73.7] | 77.0 [63.1, 83.6]† | 77.0 [63.1, 83.6]† | 92.1 [76.8, 95.6]† | 36.4 [24.3, 51.8] |
| glm46v_flash | 12.9 [7.8, 28.1]† | 43.1 [36.0, 55.0]† | 43.1 [36.0, 55.0]† | 11.9 [7.3, 22.1]† | 13.9 [8.3, 34.0] |
| gpt-6.2-astra | 59.3 [48.4, 69.5] | 74.7 [62.7, 82.7]† | 74.7 [62.7, 82.7]† | 93.7 [80.8, 96.9]† | 24.8 [16.3, 42.3] |
| gpt-6.2-sol | 57.2 [46.1, 68.1] | 72.3 [61.4, 81.2]† | 72.3 [61.4, 81.2]† | 95.0 [80.4, 97.9]† | 19.4 [12.1, 38.3] |
| gpt-6.3-astra | 62.5 [50.4, 72.7] | 76.1 [63.4, 84.1]† | 76.1 [63.4, 84.1]† | 94.7 [80.5, 97.5]† | 30.3 [20.4, 47.9] |
| internvl35_14b | 2.1 [1.2, 14.2]† | 36.0 [29.5, 45.2]† | 36.0 [29.5, 45.2]† | 3.6 [1.9, 13.5]† | 0.6 [0.5, 15.1]† |
| kimivl_a3b_thinking2506_freetext | 7.2 [4.0, 23.3]† | 35.0 [27.4, 44.8]† | 35.0 [27.4, 44.8]† | 1.0 [0.6, 13.8]† | 13.3 [7.3, 33.0] |
| minicpmv47_35b_a3b_fp8 | 36.2 [27.1, 52.3]† | 56.0 [43.8, 68.9] | 56.0 [43.8, 68.9] | 59.7 [46.5, 71.1] | 12.7 [7.9, 33.5]† |
| ovis25_9b | 8.8 [4.7, 24.0]† | 35.5 [27.8, 47.7]† | 35.5 [27.8, 47.7]† | 6.6 [3.6, 16.2]† | 10.9 [5.9, 31.9]† |
| qwen36_27b_fp8 | 42.3 [32.7, 57.7]† | 68.3 [58.8, 78.4] | 68.3 [58.8, 78.4] | 71.9 [58.0, 82.0] | 12.7 [7.6, 33.5] |
| qwen36_35b_a3b_fp8 | 37.4 [29.1, 49.8] | 64.4 [55.0, 72.9] | 64.4 [55.0, 72.9] | 70.0 [55.8, 79.3] | 4.8 [2.6, 20.4]† |

Counts (units / buildings / walks): pair strict: 156 / 19 / 41 · items, items bal.: 624 / 19 / 41 · clear pairs: 101 / 17 / 34 · near-tie pairs: 55 / 18 / 30

Baselines on the same cells (key only): answer: majority (about_the_same) 33.3, balanced 33.3; frequency guessing 33.3, balanced 33.3

## Pre-specified comparisons (each configuration vs the reference; Holm)

| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |
|---|---|---|---|---|---|---|---|---|
| S2-A | balanced accuracy on the key-agreement subset | claude-fable-5-2 | baseline:side_rule | +15.1 [+11.0, +22.6] | 0.000 | 0.000 | [+10.4, +20.8] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | claude-sonnet-5-5 | baseline:side_rule | +11.9 [+8.2, +19.9] | 0.000 | 0.000 | [+7.0, +17.8] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | gemini-4-hydrogen | baseline:side_rule | +12.7 [+9.8, +22.0] | 0.000 | 0.000 | [+8.7, +18.2] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | gemini-4-neon | baseline:side_rule | +14.0 [+11.6, +22.8] | 0.000 | 0.000 | [+9.7, +19.5] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | glm46v_flash | baseline:side_rule | -19.5 [-25.7, -11.9] | 0.000 | 0.000 | [-23.7, -14.6] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | gpt-6.2-astra | baseline:side_rule | +14.9 [+12.1, +23.6] | 0.000 | 0.000 | [+10.3, +20.4] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | gpt-6.2-sol | baseline:side_rule | +14.1 [+10.6, +21.8] | 0.000 | 0.000 | [+9.4, +19.9] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | gpt-6.3-astra | baseline:side_rule | +14.4 [+11.4, +22.6] | 0.000 | 0.000 | [+9.8, +19.7] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | internvl35_14b | baseline:side_rule | -17.9 [-24.0, -12.7] | 0.000 | 0.000 | [-22.1, -13.8] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | kimivl_a3b_thinking2506_freetext | baseline:side_rule | -28.8 [-34.4, -23.7] | 0.000 | 0.000 | [-33.1, -25.0] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | minicpmv47_35b_a3b_fp8 | baseline:side_rule | +7.7 [+5.1, +15.6] | 0.002 | 0.005 | [+2.6, +14.1] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | ovis25_9b | baseline:side_rule | -41.6 [-45.9, -34.5] | 0.000 | 0.000 | [-45.5, -37.3] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | qwen36_27b_fp8 | baseline:side_rule | +5.2 [+0.9, +12.0] | 0.022 | 0.045 | [+1.6, +9.6] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | qwen36_35b_a3b_fp8 | baseline:side_rule | -7.0 [-10.9, +2.2] | 0.176 | 0.176 | [-11.6, -1.2] | 1,726 / 22 / 43 |

## Rank intervals (joint cluster bootstrap; main headlines only)

- S2-P: material type balanced accuracy (363 units, 23 buildings, 50 walks): gemini-4-hydrogen 1–8, gemini-4-neon 1–8, gpt-6.2-sol 1–7, gpt-6.3-astra 1–7, gpt-6.2-astra 1–7, claude-fable-5-2 1–8, claude-sonnet-5-5 3–9, qwen36_27b_fp8 1–9, qwen36_35b_a3b_fp8 5–10, minicpmv47_35b_a3b_fp8 8–11, glm46v_flash 10–11, ovis25_9b 12–13, internvl35_14b 12–14, kimivl_a3b_thinking2506_freetext 13–14
- S2-D: balanced accuracy (109 units, 21 buildings, 39 walks): claude-fable-5-2 1–7, gpt-6.2-astra 1–7, gemini-4-neon 1–6, claude-sonnet-5-5 1–9, gpt-6.2-sol 1–9, gpt-6.3-astra 1–10, qwen36_35b_a3b_fp8 1–10, gemini-4-hydrogen 3–11, qwen36_27b_fp8 2–11, internvl35_14b 3–13, glm46v_flash 7–13, minicpmv47_35b_a3b_fp8 7–13, ovis25_9b 10–14, kimivl_a3b_thinking2506_freetext 13–14
- S2-A: balanced accuracy on the key-agreement subset (1,726 units, 22 buildings, 43 walks): claude-fable-5-2 1–5, gpt-6.2-astra 1–3, gpt-6.3-astra 2–6, gemini-4-neon 1–6, gpt-6.2-sol 2–6, gemini-4-hydrogen 4–7, claude-sonnet-5-5 5–7, minicpmv47_35b_a3b_fp8 8–9, qwen36_27b_fp8 8–9, baseline:side_rule 10–10, qwen36_35b_a3b_fp8 11–11, internvl35_14b 12–13, glm46v_flash 12–13, kimivl_a3b_thinking2506_freetext 14–14, ovis25_9b 15–15
- S2-M: balanced recall of material type from own notes (M_note, every round) (381 units, 20 buildings, 36 walks): gpt-6.2-sol 1–5, gpt-6.3-astra 1–5, claude-fable-5-2 2–8, gemini-4-hydrogen 2–7, gemini-4-neon 1–9, gpt-6.2-astra 2–7, qwen36_27b_fp8 2–9, qwen36_35b_a3b_fp8 5–12, glm46v_flash 7–11, minicpmv47_35b_a3b_fp8 7–12, ovis25_9b 8–12, claude-sonnet-5-5 11–13, internvl35_14b 11–14, kimivl_a3b_thinking2506_freetext 13–14

## Cut-off (max_tokens) rate per configuration and experiment

| configuration · experiment | rows | cut off |
|---|---|---|
| claude-fable-5-2 | S2-A | 876 | 0.8 |
| claude-fable-5-2 | S2-P | 1108 | 0.0 |
| claude-fable-5-2 | S2-O | 169 | 0.0 |
| claude-fable-5-2 | S2-V | 531 | 0.9 |
| claude-fable-5-2 | S2-D | 420 | 0.0 |
| claude-fable-5-2 | S2-M | 8908 | 0.0 |
| claude-fable-5-2 | S2-B | 756 | 0.0 |
| claude-fable-5-2 | S2-C | 3212 | 0.0 |
| claude-fable-5-2 | S2-N | 1122 | 0.0 |
| claude-fable-5-2 | S2-X | 2915 | 0.0 |
| claude-fable-5-2 | S2-F | 4626 | 0.0 |
| claude-sonnet-5-5 | S2-A | 876 | 0.0 |
| claude-sonnet-5-5 | S2-P | 1108 | 0.0 |
| claude-sonnet-5-5 | S2-O | 169 | 0.0 |
| claude-sonnet-5-5 | S2-V | 531 | 0.0 |
| claude-sonnet-5-5 | S2-D | 420 | 0.0 |
| claude-sonnet-5-5 | S2-M | 8908 | 0.0 |
| claude-sonnet-5-5 | S2-B | 756 | 0.0 |
| claude-sonnet-5-5 | S2-C | 3212 | 0.0 |
| claude-sonnet-5-5 | S2-N | 1122 | 0.0 |
| claude-sonnet-5-5 | S2-X | 2915 | 0.0 |
| claude-sonnet-5-5 | S2-F | 4626 | 0.0 |
| gemini-4-hydrogen | S2-A | 876 | 0.0 |
| gemini-4-hydrogen | S2-P | 1108 | 0.0 |
| gemini-4-hydrogen | S2-O | 169 | 0.0 |
| gemini-4-hydrogen | S2-V | 531 | 0.0 |
| gemini-4-hydrogen | S2-D | 420 | 0.0 |
| gemini-4-hydrogen | S2-M | 8908 | 0.0 |
| gemini-4-hydrogen | S2-B | 756 | 0.0 |
| gemini-4-hydrogen | S2-C | 3212 | 0.0 |
| gemini-4-hydrogen | S2-N | 1122 | 0.0 |
| gemini-4-hydrogen | S2-X | 2915 | 0.0 |
| gemini-4-hydrogen | S2-F | 4626 | 0.0 |
| gemini-4-neon | S2-A | 876 | 0.0 |
| gemini-4-neon | S2-P | 1108 | 0.0 |
| gemini-4-neon | S2-O | 169 | 0.0 |
| gemini-4-neon | S2-V | 531 | 0.0 |
| gemini-4-neon | S2-D | 420 | 0.0 |
| gemini-4-neon | S2-M | 8908 | 0.0 |
| gemini-4-neon | S2-B | 756 | 0.0 |
| gemini-4-neon | S2-C | 3212 | 0.0 |
| gemini-4-neon | S2-N | 1122 | 0.0 |
| gemini-4-neon | S2-X | 2915 | 0.0 |
| gemini-4-neon | S2-F | 4626 | 0.0 |
| glm46v_flash | S2-A | 876 | 0.0 |
| glm46v_flash | S2-P | 1108 | 0.0 |
| glm46v_flash | S2-O | 169 | 0.0 |
| glm46v_flash | S2-V | 531 | 0.0 |
| glm46v_flash | S2-D | 420 | 0.0 |
| glm46v_flash | S2-M | 8876 | 0.0 |
| glm46v_flash | S2-B | 756 | 0.0 |
| glm46v_flash | S2-C | 3212 | 0.0 |
| glm46v_flash | S2-N | 1113 | 0.1 |
| glm46v_flash | S2-X | 2915 | 0.2 |
| glm46v_flash | S2-F | 4626 | 0.0 |
| gpt-6.2-astra | S2-A | 876 | 0.0 |
| gpt-6.2-astra | S2-P | 1108 | 0.0 |
| gpt-6.2-astra | S2-O | 169 | 0.0 |
| gpt-6.2-astra | S2-V | 531 | 0.0 |
| gpt-6.2-astra | S2-D | 420 | 0.0 |
| gpt-6.2-astra | S2-M | 8908 | 0.0 |
| gpt-6.2-astra | S2-B | 756 | 0.0 |
| gpt-6.2-astra | S2-C | 3212 | 0.0 |
| gpt-6.2-astra | S2-N | 1122 | 0.0 |
| gpt-6.2-astra | S2-X | 2915 | 0.0 |
| gpt-6.2-astra | S2-F | 4626 | 0.0 |
| gpt-6.2-sol | S2-A | 876 | 0.0 |
| gpt-6.2-sol | S2-P | 1108 | 0.0 |
| gpt-6.2-sol | S2-O | 169 | 0.0 |
| gpt-6.2-sol | S2-V | 531 | 0.0 |
| gpt-6.2-sol | S2-D | 420 | 0.0 |
| gpt-6.2-sol | S2-M | 8908 | 0.0 |
| gpt-6.2-sol | S2-B | 756 | 0.0 |
| gpt-6.2-sol | S2-C | 3212 | 0.0 |
| gpt-6.2-sol | S2-N | 1122 | 0.0 |
| gpt-6.2-sol | S2-X | 2915 | 0.0 |
| gpt-6.2-sol | S2-F | 4626 | 0.0 |
| gpt-6.3-astra | S2-A | 876 | 0.0 |
| gpt-6.3-astra | S2-P | 1108 | 0.0 |
| gpt-6.3-astra | S2-O | 169 | 0.0 |
| gpt-6.3-astra | S2-V | 531 | 0.0 |
| gpt-6.3-astra | S2-D | 420 | 0.0 |
| gpt-6.3-astra | S2-M | 8908 | 0.0 |
| gpt-6.3-astra | S2-B | 756 | 0.0 |
| gpt-6.3-astra | S2-C | 3212 | 0.0 |
| gpt-6.3-astra | S2-N | 1122 | 0.0 |
| gpt-6.3-astra | S2-X | 2915 | 0.0 |
| gpt-6.3-astra | S2-F | 4626 | 0.0 |
| internvl35_14b | S2-A | 876 | 0.1 |
| internvl35_14b | S2-P | 1108 | 0.2 |
| internvl35_14b | S2-O | 169 | 0.0 |
| internvl35_14b | S2-V | 531 | 0.0 |
| internvl35_14b | S2-D | 420 | 0.0 |
| internvl35_14b | S2-M | 8908 | 0.0 |
| internvl35_14b | S2-B | 756 | 0.1 |
| internvl35_14b | S2-C | 3212 | 0.0 |
| internvl35_14b | S2-N | 1122 | 1.4 |
| internvl35_14b | S2-X | 2915 | 0.0 |
| internvl35_14b | S2-F | 4626 | 0.0 |
| kimivl_a3b_thinking2506_freetext | S2-A | 876 | 0.2 |
| kimivl_a3b_thinking2506_freetext | S2-P | 1108 | 0.0 |
| kimivl_a3b_thinking2506_freetext | S2-O | 169 | 0.6 |
| kimivl_a3b_thinking2506_freetext | S2-V | 531 | 0.2 |
| kimivl_a3b_thinking2506_freetext | S2-D | 420 | 0.0 |
| kimivl_a3b_thinking2506_freetext | S2-M | 8714 | 1.4 |
| kimivl_a3b_thinking2506_freetext | S2-B | 756 | 0.5 |
| kimivl_a3b_thinking2506_freetext | S2-C | 3212 | 0.2 |
| kimivl_a3b_thinking2506_freetext | S2-N | 1074 | 25.7 |
| kimivl_a3b_thinking2506_freetext | S2-X | 2915 | 6.2 |
| kimivl_a3b_thinking2506_freetext | S2-F | 4564 | 3.0 |
| minicpmv47_35b_a3b_fp8 | S2-A | 876 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-P | 1108 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-O | 169 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-V | 531 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-D | 420 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-M | 8872 | 0.1 |
| minicpmv47_35b_a3b_fp8 | S2-B | 756 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-C | 3212 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-N | 1103 | 0.3 |
| minicpmv47_35b_a3b_fp8 | S2-X | 2915 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S2-F | 4582 | 0.1 |
| ovis25_9b | S2-A | 876 | 0.0 |
| ovis25_9b | S2-P | 1108 | 0.2 |
| ovis25_9b | S2-O | 169 | 0.0 |
| ovis25_9b | S2-V | 531 | 0.2 |
| ovis25_9b | S2-D | 420 | 0.0 |
| ovis25_9b | S2-M | 8908 | 0.1 |
| ovis25_9b | S2-B | 756 | 0.4 |
| ovis25_9b | S2-C | 3212 | 0.0 |
| ovis25_9b | S2-N | 1122 | 0.0 |
| ovis25_9b | S2-X | 2915 | 0.1 |
| ovis25_9b | S2-F | 4626 | 0.0 |
| qwen36_27b_fp8 | S2-A | 876 | 6.6 |
| qwen36_27b_fp8 | S2-P | 1108 | 0.5 |
| qwen36_27b_fp8 | S2-O | 169 | 0.0 |
| qwen36_27b_fp8 | S2-V | 531 | 4.0 |
| qwen36_27b_fp8 | S2-D | 420 | 0.0 |
| qwen36_27b_fp8 | S2-M | 8863 | 1.0 |
| qwen36_27b_fp8 | S2-B | 756 | 0.0 |
| qwen36_27b_fp8 | S2-C | 3212 | 0.1 |
| qwen36_27b_fp8 | S2-N | 1109 | 0.2 |
| qwen36_27b_fp8 | S2-X | 2915 | 0.1 |
| qwen36_27b_fp8 | S2-F | 4605 | 1.2 |
| qwen36_35b_a3b_fp8 | S2-A | 876 | 18.4 |
| qwen36_35b_a3b_fp8 | S2-P | 1108 | 1.4 |
| qwen36_35b_a3b_fp8 | S2-O | 169 | 2.4 |
| qwen36_35b_a3b_fp8 | S2-V | 531 | 16.8 |
| qwen36_35b_a3b_fp8 | S2-D | 420 | 0.7 |
| qwen36_35b_a3b_fp8 | S2-M | 8908 | 2.2 |
| qwen36_35b_a3b_fp8 | S2-B | 756 | 1.6 |
| qwen36_35b_a3b_fp8 | S2-C | 3212 | 0.7 |
| qwen36_35b_a3b_fp8 | S2-N | 1122 | 0.0 |
| qwen36_35b_a3b_fp8 | S2-X | 2915 | 0.0 |
| qwen36_35b_a3b_fp8 | S2-F | 4626 | 1.7 |
| baseline:side_rule | S2-A | 196 | 0.0 |

Everything else (subsets, keys, linked analyses, robustness, TsT audit, memory ladder and note audit) is in scores.json.

## Human-parity splits (exploratory)

Exploratory sensitivity rows from the human-parity audit: scoring only, no rerun; like-for-like subsets of what the annotator had. Not in the Holm list, the rank intervals, the comparisons or the BH list; every number above this section is unchanged by them.


### S2-A: by projected dot across the crossing

Dot across = the site drew the marker's projected dot in a frame on the other side of the crossing (they saw it there; the model sees the marker only on its own side).

| configuration | agreement bal., dot across | agreement bal., no dot across | annotator bal., dot across | annotator bal., no dot across |
|---|---|---|---|---|
| claude-fable-5-2 | 92.6 [83.6, 96.5]† | 94.2 [87.3, 97.3]† | 85.4 [79.1, 90.2] | 83.5 [79.3, 88.8] |
| claude-sonnet-5-5 | 87.6 [76.4, 94.7] | 91.7 [84.5, 95.2]† | 81.7 [71.9, 87.8]† | 82.0 [78.1, 86.7] |
| gemini-4-hydrogen | 91.8 [82.9, 97.0]† | 91.3 [86.0, 95.9] | 85.2 [78.7, 90.7] | 80.9 [77.1, 86.6]† |
| gemini-4-neon | 93.1 [82.9, 97.3]† | 92.6 [87.2, 96.3] | 86.2 [79.7, 91.2] | 82.8 [78.6, 87.5] |
| glm46v_flash | 57.5 [46.9, 66.6] | 60.0 [50.9, 67.3]† | 56.3 [47.4, 64.2] | 58.7 [50.8, 64.9] |
| gpt-6.2-astra | 93.8 [82.2, 97.9]† | 93.5 [87.8, 97.3]† | 87.2 [80.1, 92.5] | 82.9 [79.7, 88.1] |
| gpt-6.2-sol | 93.2 [82.9, 97.5]† | 92.7 [87.5, 96.2]† | 85.6 [79.1, 91.5] | 81.8 [78.0, 86.8] |
| gpt-6.3-astra | 93.4 [81.7, 97.4]† | 93.0 [87.6, 96.7]† | 86.4 [78.5, 91.3]† | 82.1 [78.1, 87.1] |
| internvl35_14b | 62.3 [52.8, 70.8] | 60.3 [51.9, 64.5]† | 61.7 [53.5, 67.9] | 61.1 [53.7, 64.6]† |
| kimivl_a3b_thinking2506_freetext | 54.4 [44.3, 61.6] | 48.3 [41.4, 52.8] | 53.4 [45.6, 59.5] | 50.9 [44.2, 55.3]† |
| minicpmv47_35b_a3b_fp8 | 88.5 [80.2, 93.4] | 85.7 [79.1, 90.9] | 80.2 [73.4, 84.7]† | 76.3 [71.7, 82.9]† |
| ovis25_9b | 37.7 [30.3, 45.7] | 36.9 [31.0, 43.6] | 40.7 [34.6, 46.7] | 40.2 [34.8, 44.9] |
| qwen36_27b_fp8 | 85.2 [78.5, 91.1] | 83.3 [75.2, 88.5]† | 76.7 [71.0, 82.5] | 73.1 [68.4, 79.3] |
| qwen36_35b_a3b_fp8 | 72.8 [65.1, 81.0] | 71.2 [64.1, 78.5] | 67.3 [60.5, 73.4] | 62.3 [56.7, 68.9] |
| baseline:side_rule | 79.4 [61.6, 86.8]† | 78.3 [64.4, 80.8]† | 71.6 [54.8, 79.8]† | 75.8 [67.8, 79.3]† |

Counts (units / buildings / walks): agreement bal., dot across: 497 / 19 / 33 · agreement bal., no dot across: 1,229 / 22 / 43 · annotator bal., dot across: 775 / 21 / 35 · annotator bal., no dot across: 1,927 / 22 / 43

Majority baseline on the same cells (key only): agreement bal., dot across: not_hit 50.0 · agreement bal., no dot across: not_hit 50.0 · annotator bal., dot across: not_hit 50.0 · annotator bal., no dot across: not_hit 50.0

### S2-A: agreement subset without their 2026-11-15 recheck changes

Changed = cells whose answer they changed in the recheck (their recheck answers are the key); rechecked = every cell they were asked to recheck.

| configuration | agreement bal. | without changed cells | changed cells only (acc) | without any rechecked cell |
|---|---|---|---|---|
| claude-fable-5-2 | 93.8 [88.6, 96.6]† | 93.8 [88.5, 96.5]† | 92.2 [61.6, 98.3]† | 94.2 [88.9, 96.9]† |
| claude-sonnet-5-5 | 90.6 [85.0, 94.9]† | 90.7 [84.8, 94.8]† | 87.1 [56.9, 97.4]† | 91.1 [85.3, 95.2] |
| gemini-4-hydrogen | 91.5 [86.9, 95.9] | 91.6 [86.9, 95.8] | 87.1 [56.9, 97.4]† | 91.9 [87.2, 96.2] |
| gemini-4-neon | 92.8 [88.6, 96.2] | 93.0 [88.6, 96.4] | 84.9 [54.1, 95.5]† | 93.3 [88.9, 96.8] |
| glm46v_flash | 59.2 [50.8, 65.5]† | 59.2 [50.6, 65.5]† | 57.6 [27.1, 76.6] | 59.4 [50.9, 65.6]† |
| gpt-6.2-astra | 93.6 [87.8, 96.9]† | 93.7 [88.0, 96.9]† | 87.1 [56.9, 97.4]† | 94.0 [88.2, 97.3]† |
| gpt-6.2-sol | 92.8 [88.8, 96.1] | 93.1 [89.0, 96.3] | 81.2 [51.9, 95.0]† | 93.5 [89.4, 96.7] |
| gpt-6.3-astra | 93.1 [87.2, 96.4]† | 93.3 [87.3, 96.4]† | 87.1 [56.9, 97.4]† | 93.6 [87.6, 96.8]† |
| internvl35_14b | 60.8 [53.8, 64.9] | 61.4 [54.4, 65.4] | 38.3 [16.5, 64.4] | 61.6 [54.5, 65.7]† |
| kimivl_a3b_thinking2506_freetext | 49.9 [43.1, 53.7] | 50.4 [43.7, 54.3] | 26.3 [11.2, 55.0]† | 50.5 [43.6, 54.4] |
| minicpmv47_35b_a3b_fp8 | 86.4 [82.1, 91.5] | 86.7 [82.3, 91.9] | 75.0 [39.0, 89.2] | 87.3 [83.2, 92.5] |
| ovis25_9b | 37.1 [31.8, 42.7] | 37.6 [32.2, 43.5] | 17.5 [7.6, 49.0]† | 37.6 [32.2, 43.6] |
| qwen36_27b_fp8 | 83.9 [77.8, 89.1] | 83.8 [77.5, 89.0] | 86.3 [55.3, 95.6]† | 84.1 [78.0, 89.3] |
| qwen36_35b_a3b_fp8 | 71.7 [66.2, 78.7] | 71.8 [66.4, 79.2] | 67.1 [37.7, 83.4]† | 72.0 [66.7, 79.3] |
| baseline:side_rule | 78.7 [68.3, 82.0]† | 79.1 [68.7, 82.9]† | 56.5 [34.3, 74.7]† | 79.5 [68.9, 83.8]† |

Counts (units / buildings / walks): agreement bal.: 1,726 / 22 / 43 · without changed cells: 1,688 / 22 / 43 · changed cells only (acc): 38 / 9 / 14 · without any rechecked cell: 1,673 / 22 / 43

Majority baseline on the same cells (key only): agreement bal.: not_hit 50.0 · without changed cells: not_hit 50.0 · changed cells only (acc): not_hit 50.0 · without any rechecked cell: not_hit 50.0

### S2-P: by projected dot across the crossing

As S2-A.

| configuration | type, dot across | type, no dot across | entry, dot across | entry, no dot across |
|---|---|---|---|---|
| claude-fable-5-2 | 78.5 [42.0, 94.6]† | 70.9 [46.6, 88.0]† | 37.7 [16.3, 83.7]† | 27.9 |
| claude-sonnet-5-5 | 70.7 [36.8, 90.9]† | 70.6 [46.4, 88.4]† | 38.8 [15.4, 83.7]† | 28.2 |
| gemini-4-hydrogen | 74.8 [39.6, 93.1]† | 75.0 [48.3, 91.1]† | 37.4 [15.8, 83.0]† | 26.8 |
| gemini-4-neon | 79.1 [43.1, 94.8]† | 72.9 [47.9, 89.7]† | 35.4 [16.5, 82.8]† | 29.9 |
| glm46v_flash | 55.4 [26.6, 82.5]† | 55.9 [34.7, 78.3] | 23.4 [10.2, 79.4]† | 16.5 |
| gpt-6.2-astra | 74.5 [40.2, 93.1]† | 74.9 [50.7, 88.7]† | 38.8 [16.5, 84.3]† | 31.2 |
| gpt-6.2-sol | 72.7 [38.2, 92.3]† | 76.3 [49.8, 91.7]† | 38.9 [15.6, 85.3]† | 32.3 |
| gpt-6.3-astra | 73.9 [39.5, 92.8]† | 75.2 [50.4, 90.7]† | 36.7 [15.4, 82.3]† | 31.5 |
| internvl35_14b | 29.8 [15.5, 72.1]† | 43.0 [25.3, 68.6]† | 18.5 [7.5, 76.0]† | 21.6 |
| kimivl_a3b_thinking2506_freetext | 26.1 [11.1, 68.1]† | 34.8 [21.2, 63.1]† | 18.5 [5.9, 74.9]† | 15.1 |
| minicpmv47_35b_a3b_fp8 | 57.1 [27.7, 84.3]† | 65.2 [40.8, 83.4]† | 21.4 [9.2, 77.7]† | 24.7 |
| ovis25_9b | 33.6 [19.2, 73.7]† | 48.5 [28.1, 73.8]† | 18.7 [8.1, 76.9]† | 16.4 |
| qwen36_27b_fp8 | 61.6 [31.0, 86.8]† | 73.2 [46.6, 89.8]† | 34.5 [11.7, 80.6]† | 35.5 |
| qwen36_35b_a3b_fp8 | 64.4 [32.6, 87.9]† | 66.4 [41.2, 85.7] | 30.0 [11.8, 80.0]† | 26.8 |

Counts (units / buildings / walks): type, dot across, entry, dot across: 104 / 21 / 39 · type, no dot across, entry, no dot across: 259 / 23 / 50

Majority baseline on the same cells (key only): type, dot across: plaster_gypsum 10.0 · type, no dot across: plaster_gypsum 11.1 · entry, dot across: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 4.8 · entry, no dot across: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 3.0

### S2-P: by key source

Their entry = the key is an entry they chose (incl. a substrate they named under paint); paint rule = a painted wall or ceiling with the substrate unseen, keyed by the gypsum / plaster union.

| configuration | type, their entry | type, paint rule | entry, their entry | entry, paint rule | middle, their entry | middle, paint rule |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 76.3 [43.1, 90.4]† | 93.2 [80.4, 96.6]† | 29.2 | 75.8 [67.5, 85.3] | 31.2 | 75.8 [67.5, 85.3] |
| claude-sonnet-5-5 | 70.5 [40.5, 88.2]† | 94.7 [80.1, 96.7]† | 29.0 | 81.1 [71.2, 89.5] | 29.9 | 81.1 [71.2, 89.5] |
| gemini-4-hydrogen | 74.5 [41.5, 91.0]† | 92.4 [82.2, 97.2] | 27.3 | 75.0 [69.2, 89.5] | 28.1 | 75.0 [69.2, 89.5] |
| gemini-4-neon | 74.5 [42.7, 90.6]† | 93.2 [82.5, 97.9] | 29.9 | 72.7 [66.0, 86.5] | 31.8 | 72.7 [66.0, 86.5] |
| glm46v_flash | 53.6 [27.2, 76.7]† | 87.1 [78.6, 92.2] | 16.0 | 87.1 [78.6, 92.2] | 17.4 | 87.1 [78.6, 92.2] |
| gpt-6.2-astra | 74.4 [43.6, 89.3]† | 93.2 [77.7, 96.2]† | 31.3 | 85.6 [75.2, 92.3] | 32.3 | 85.6 [75.2, 92.3] |
| gpt-6.2-sol | 74.3 [42.1, 90.6]† | 92.4 [78.5, 96.3]† | 32.1 | 90.9 [78.3, 95.4] | 33.1 | 90.9 [78.3, 95.4] |
| gpt-6.3-astra | 74.2 [43.0, 90.4]† | 92.4 [79.5, 96.4]† | 31.2 | 79.5 [71.9, 92.2] | 32.2 | 79.5 [71.9, 92.2] |
| internvl35_14b | 33.4 [17.3, 66.4]† | 92.4 [75.1, 94.5]† | 16.3 | 92.4 [75.1, 94.5]† | 17.7 | 92.4 [75.1, 94.5]† |
| kimivl_a3b_thinking2506_freetext | 29.2 [16.7, 63.9]† | 38.6 [28.4, 47.9] | 14.6 | 38.6 [28.4, 47.9] | 16.0 | 38.6 [28.4, 47.9] |
| minicpmv47_35b_a3b_fp8 | 62.6 [31.8, 81.2]† | 90.2 [77.8, 94.0]† | 22.2 | 87.1 [76.4, 92.3] | 23.8 | 87.1 [76.4, 92.3] |
| ovis25_9b | 38.2 [20.0, 70.0]† | 87.1 [75.0, 91.3] | 12.3 | 86.4 [74.9, 90.9] | 12.8 | 86.4 [74.9, 90.9] |
| qwen36_27b_fp8 | 69.3 [37.5, 87.1]† | 82.6 [68.4, 87.8] | 31.8 | 73.5 [62.1, 81.5] | 32.7 | 73.5 [62.1, 81.5] |
| qwen36_35b_a3b_fp8 | 65.9 [35.2, 84.6]† | 88.6 [69.7, 91.3]† | 26.8 | 78.8 [67.3, 84.8] | 27.6 | 78.8 [67.3, 84.8] |

Counts (units / buildings / walks): type, their entry, entry, their entry, middle, their entry: 231 / 23 / 50 · type, paint rule, entry, paint rule, middle, paint rule: 132 / 22 / 49

Majority baseline on the same cells (key only): type, their entry: wood_bamboo 10.0 · type, paint rule: plaster_gypsum 100.0 · entry, their entry: engineered_wood 2.8 · entry, paint rule: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 100.0 · middle, their entry: engineered_wood 2.9 · middle, paint rule: gypsum_or_plaster 100.0

### S2-B: channels without the d1 FULLY OPEN sunlight / rain cells

From-above FULLY OPEN sunlight and rain follow a labelling convention (their labels: sunlight passes in every walk whatever the cover, rain in 2 of 48); air and visible_light unchanged.

| configuration | rain bal. | rain bal., without d1 open | rain, d1 open only | sunlight bal. | sunlight bal., without d1 open | sunlight, d1 open only | air bal. | visible_light bal. |
|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.3 [38.1, 76.5] | 74.9 [45.8, 85.1] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| claude-sonnet-5-5 | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.4 [38.2, 76.6] | 75.0 [46.0, 85.2] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.5 [54.7, 96.4] |
| gemini-4-hydrogen | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.3 [38.0, 76.5] | 74.9 [45.8, 85.1] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gemini-4-neon | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.7 [38.5, 76.9] | 75.4 [46.4, 85.5] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| glm46v_flash | 82.8 [69.8, 88.0]† | 94.9 [80.8, 97.5]† | 52.5 [16.0, 66.3]† | 75.6 [45.5, 79.7]† | 68.1 [37.9, 72.9]† | 94.4 [80.8, 97.9]† | 96.7 [86.3, 98.2]† | 71.2 [43.4, 80.7] |
| gpt-6.2-astra | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.7 [38.5, 76.9] | 75.4 [46.4, 85.5] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gpt-6.2-sol | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 66.7 [38.5, 76.9] | 75.4 [46.4, 85.5] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| gpt-6.3-astra | 96.4 [83.8, 98.5]† | 98.3 [86.1, 99.1]† | 50.0 [44.4, 85.1]† | 69.4 [39.8, 77.3]† | 78.2 [47.7, 85.9] | 0.0 [0.1, 11.9]†‡ | 99.4 [88.7, 99.7]† | 78.6 [55.4, 96.5] |
| internvl35_14b | 76.7 [63.1, 84.7] | 82.2 [67.9, 88.7]† | 71.7 [31.7, 84.2]† | 63.8 [36.6, 75.2]† | 56.8 [29.5, 69.1]† | 89.7 [74.1, 94.7]† | 86.7 [75.1, 90.6]† | 64.1 [44.4, 82.4] |
| kimivl_a3b_thinking2506_freetext | 55.5 [44.7, 66.8]† | 63.8 [53.5, 73.0]† | 60.0 [21.7, 73.9]† | 63.1 [33.1, 69.4]† | 55.6 [26.3, 61.9]† | 74.6 [59.4, 86.1] | 83.7 [72.8, 88.6]† | 60.6 [32.7, 69.7]† |
| minicpmv47_35b_a3b_fp8 | 84.2 [71.9, 88.4]† | 97.2 [84.1, 98.5]† | 49.6 [14.4, 63.6]† | 82.8 [53.4, 89.9]† | 81.5 [51.2, 89.1]† | 84.1 [68.5, 91.6]† | 99.0 [88.0, 99.5]† | 80.8 [56.1, 92.8] |
| ovis25_9b | 51.8 [40.4, 63.9] | 62.9 [51.0, 73.7] | 25.8 [9.2, 59.4]† | 57.0 [29.3, 67.3]† | 49.7 [22.7, 60.8]† | 72.2 [56.2, 83.4] | 76.5 [65.6, 83.9]† | 55.2 [30.0, 68.3] |
| qwen36_27b_fp8 | 95.2 [83.4, 97.7]† | 97.8 [84.7, 98.9]† | 47.5 [40.4, 84.0]† | 67.1 [38.8, 77.3] | 75.0 [46.0, 85.2] | 5.6 [2.6, 20.8]† | 95.5 [85.2, 97.4]† | 79.2 [55.5, 92.9] |
| qwen36_35b_a3b_fp8 | 93.6 [82.3, 96.9]† | 96.4 [83.8, 98.2]† | 46.2 [38.9, 83.3]† | 67.8 [39.6, 78.1] | 76.1 [47.2, 86.3] | 4.8 [2.4, 20.0]† | 97.0 [87.2, 98.5]† | 76.4 [54.3, 92.7] |

Counts (units / buildings / walks): rain bal., sunlight bal., air bal., visible_light bal.: 168 / 22 / 42 · rain bal., without d1 open, sunlight bal., without d1 open: 126 / 22 / 42 · rain, d1 open only, sunlight, d1 open only: 42 / 22 / 42

Majority baseline on the same cells (key only): rain bal.: False 50.0 · rain bal., without d1 open: False 50.0 · rain, d1 open only: False 50.0 · sunlight bal.: True 50.0 · sunlight bal., without d1 open: True 50.0 · sunlight, d1 open only: True 100.0 · air bal.: True 50.0 · visible_light bal.: True 50.0

### S2-V

S2-V is not comparable to the annotator: they saw the projected dot in 119 of their 137 visible frames (all walks; 107 of 124 on this split); Q-RS is the parity measure.

