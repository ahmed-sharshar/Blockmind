# BLOCKMIND final scores

Split: **test** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 and agreement in scores.json).


## S2-P

| configuration | type | type bal. | entry | middle | reflectance bal. | finish bal. | shelter outdoor bal. | coverage |
|---|---|---|---|---|---|---|---|---|
| glm46v_flash | 68.6 [62.8, 73.8] | 58.9 [34.1, 77.0]† | 47.7 [41.0, 54.2] | 48.2 [41.6, 54.6] | 68.0 [55.4, 78.9] | 29.7 [21.0, 59.9]† | 41.1 [32.2, 56.8]† | 100.0 |
| internvl35_14b | 57.6 [50.3, 63.1] | 35.9 [23.0, 66.5]† | 44.4 [36.1, 50.9] | 44.6 [36.5, 51.0] | 64.3 [53.5, 73.0] | 25.4 [16.8, 55.7]† | 37.6 [26.1, 56.3]† | 98.3 |
| kimivl_a3b_thinking2506_freetext | 39.4 [33.3, 45.9] | 29.7 [18.7, 59.8]† | 27.5 [21.5, 33.8] | 28.1 [22.0, 34.2] | 68.6 [53.5, 77.1] | 24.0 [16.1, 54.4]† | 36.2 [24.5, 51.7]† | 76.6 |
| minicpmv47_35b_a3b_fp8 | 75.2 [67.9, 79.5] | 64.8 [37.8, 81.3]† | 48.2 [40.9, 55.0] | 48.5 [41.2, 55.1] | 77.6 [67.5, 87.1] | 33.6 [24.0, 64.5]† | 37.8 [29.0, 52.5]† | 100.0 |
| ovis25_9b | 61.2 [55.0, 66.6] | 40.2 [25.6, 69.8]† | 46.0 [38.5, 52.3] | 46.6 [39.1, 52.7] | 74.1 [59.7, 82.2] | 24.7 [16.0, 56.9]† | 32.8 [28.2, 49.2]† | 95.0 |
| qwen36_27b_fp8 | 78.5 [72.0, 82.5] | 70.9 [42.4, 86.5]† | 49.0 [42.5, 54.8] | 49.0 [42.5, 54.8] | 78.6 [67.9, 87.0] | 33.3 [24.4, 64.7]† | 40.6 [30.8, 56.2]† | 99.4 |
| qwen36_35b_a3b_fp8 | 78.5 [70.0, 82.5] | 68.0 [40.3, 84.4]† | 49.0 [41.4, 54.8] | 49.0 [41.4, 54.8] | 76.8 [65.9, 87.3] | 34.2 [23.8, 64.2]† | 34.0 [28.3, 50.1]† | 97.8 |

Counts (units / buildings / walks): type, type bal., entry, middle, coverage: 363 / 23 / 50 · reflectance bal.: 390 / 23 / 50 · finish bal.: 358 / 23 / 50 · shelter outdoor bal.: 191 / 23 / 50

Baselines on the same cells (key only): finish: majority (painted) 64.0, balanced 16.7; frequency guessing 44.8, balanced 16.7 · finish_merged: majority (painted) 64.0, balanced 20.0; frequency guessing 45.6, balanced 19.9 · reference_entry: majority (gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt) 36.4, balanced 2.7; frequency guessing 16.9, balanced 2.7 · reference_middle: majority (gypsum_or_plaster) 37.2, balanced 2.9; frequency guessing 17.5, balanced 2.8 · reference_type: majority (plaster_gypsum) 37.2, balanced 10.0; frequency guessing 21.0, balanced 9.9 · reflectance: majority (non_reflective) 88.7, balanced 50.0; frequency guessing 80.0, balanced 50.1 · shelter: majority (overhead) 79.6, balanced 33.3; frequency guessing 65.9, balanced 33.2

## S2-O (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | kind | width | see_through | blocking | state | opening score |
|---|---|---|---|---|---|---|
| glm46v_flash | 98.0 [85.4, 99.4]† | 66.0 [32.5, 79.5]† | 63.2 [41.3, 80.4] | 48.0 [41.6, 91.4]† | 64.8 [20.8, 86.6]† | 76.4 [60.9, 85.2]† |
| internvl35_14b | 94.0 [79.5, 97.4]† | 39.0 [24.1, 70.0]† | 57.3 [38.8, 76.1]† | 94.9 [44.7, 96.7]† | 49.3 [16.2, 79.3]† | 72.8 [57.4, 82.5]† |
| kimivl_a3b_thinking2506_freetext | 82.0 [67.6, 91.5] | 42.7 [19.5, 71.6] | 54.3 [35.1, 74.6] | 45.9 [40.1, 90.7]† | 56.2 [16.2, 81.6]† | 67.2 [52.3, 78.6] |
| minicpmv47_35b_a3b_fp8 | 98.0 [85.4, 99.4]† | 61.0 [32.9, 78.2] | 71.6 [44.6, 86.6] | 46.9 [38.2, 90.6]† | 51.7 [18.2, 81.1]† | 76.4 [60.6, 85.1]† |
| ovis25_9b | 90.0 [76.4, 95.2]† | 51.1 [26.4, 76.6] | 59.5 [40.8, 76.8]† | 98.0 [49.2, 98.6]† | 50.8 [20.6, 82.2]† | 77.2 [62.0, 85.9]† |
| qwen36_27b_fp8 | 98.0 [85.4, 99.4]† | 63.3 [33.9, 82.8] | 66.9 [41.5, 82.2] | 98.0 [49.2, 98.6]† | 57.0 [24.6, 85.4]† | 81.6 [66.2, 88.9]† |
| qwen36_35b_a3b_fp8 | 96.0 [80.4, 98.4]† | 65.4 [36.2, 83.7] | 69.6 [41.8, 85.5] | 43.9 [33.0, 88.3]† | 57.9 [21.0, 84.7]† | 77.2 [61.0, 85.6]† |

Counts (units / buildings / walks): kind, width, see_through, blocking, state, opening score: 50 / 23 / 50

Baselines on the same cells (key only): blocking: majority (none) 98.0, balanced 50.0; frequency guessing 96.0, balanced 50.0 · kind: majority (door) 100.0, balanced 100.0; frequency guessing 100.0, balanced 100.0 · see_through: majority (clear) 66.0, balanced 33.3; frequency guessing 49.3, balanced 33.3 · state: majority (open) 84.0, balanced 25.0; frequency guessing 71.6, balanced 24.8 · width: majority (double_door) 62.0, balanced 33.3; frequency guessing 49.1, balanced 33.4

## S2-D

| configuration | bal. | acc | coverage |
|---|---|---|---|
| glm46v_flash | 75.6 [54.9, 86.0] | 76.1 [58.8, 83.8] | 100.0 |
| internvl35_14b | 78.0 [61.7, 86.5]† | 78.9 [67.4, 85.5] | 100.0 |
| kimivl_a3b_thinking2506_freetext | 59.5 [39.3, 72.9] | 59.6 [46.4, 69.0] | 100.0 |
| minicpmv47_35b_a3b_fp8 | 75.3 [55.4, 83.7] | 76.1 [59.7, 82.3] | 100.0 |
| ovis25_9b | 69.1 [49.1, 80.1] | 69.7 [56.3, 77.6] | 100.0 |
| qwen36_27b_fp8 | 84.7 [60.1, 89.6]† | 85.3 [64.0, 89.0]† | 100.0 |
| qwen36_35b_a3b_fp8 | 86.7 [68.1, 92.2]† | 87.2 [71.0, 91.0]† | 100.0 |

Counts (units / buildings / walks): bal., acc, coverage: 109 / 21 / 39

Baselines on the same cells (key only): answer: majority (different) 53.2, balanced 50.0; frequency guessing 50.0, balanced 49.7

## S2-V (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | exact set | any visible bal. | per image bal. | F1 |
|---|---|---|---|---|
| glm46v_flash | 48.8 [38.9, 60.2] | 67.1 [52.2, 77.0] | 65.9 [57.7, 73.4] | 58.0 [48.1, 67.3] |
| internvl35_14b | 37.6 [28.7, 46.1] | 63.4 [47.2, 73.4] | 56.5 [47.0, 63.4] | 44.9 [36.1, 53.2] |
| kimivl_a3b_thinking2506_freetext | 46.5 [36.6, 54.6] | 59.0 [45.2, 70.2] | 61.1 [50.5, 68.1] | 54.7 [44.4, 62.7] |
| minicpmv47_35b_a3b_fp8 | 43.5 [31.0, 54.9] | 69.1 [50.9, 77.3]† | 77.8 [65.2, 84.9]† | 57.7 [47.6, 66.2] |
| ovis25_9b | 38.8 [30.9, 49.2] | 62.2 [48.4, 73.4] | 56.7 [48.8, 63.8] | 46.2 [37.1, 55.5] |
| qwen36_27b_fp8 | 30.6 [21.4, 40.2] | 64.9 [48.9, 71.0]† | 74.8 [65.0, 81.6] | 45.6 [36.8, 54.6] |
| qwen36_35b_a3b_fp8 | 19.4 [13.4, 28.0] | 53.5 [40.9, 61.5] | 64.9 [54.3, 73.2] | 33.7 [26.2, 42.6] |

Counts (units / buildings / walks): exact set, any visible bal., F1: 170 / 22 / 43 · per image bal.: 1,020 / 22 / 43

Baselines on the same cells (key only): any_visible: majority (False) 62.9, balanced 50.0; frequency guessing 53.5, balanced 50.1 · image.10: majority (False) 91.2, balanced 50.0; frequency guessing 83.9, balanced 50.0 · image.11: majority (False) 94.7, balanced 50.0; frequency guessing 89.9, balanced 50.0 · image.12: majority (False) 94.1, balanced 50.0; frequency guessing 88.9, balanced 50.0 · image.7: majority (False) 78.8, balanced 50.0; frequency guessing 66.7, balanced 50.0 · image.8: majority (False) 84.7, balanced 50.0; frequency guessing 74.0, balanced 49.9 · image.9: majority (False) 83.5, balanced 50.0; frequency guessing 72.4, balanced 49.9 · images: majority (('none',)) 62.9, balanced 5.0; frequency guessing 41.0, balanced 5.0

## S2-A

| configuration | agreement subset bal. | annotator bal. | geometry bal. | side-rule-violating bal. | pass^3 | coverage | undecidable: not_sure |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 59.2 [50.8, 65.5]† | 58.0 [51.4, 63.7] | 56.6 [48.2, 63.4]† | 33.3 [26.1, 41.7] | 36.7 [33.1, 42.9] | 93.4 | 0.0 [0.0, 65.8]† |
| internvl35_14b | 60.8 [53.8, 64.9] | 61.2 [55.0, 64.8] | 58.4 [51.9, 62.4] | 46.9 [38.3, 53.2] | 38.2 [33.0, 42.9] | 98.0 | 0.0 [0.0, 65.8]† |
| kimivl_a3b_thinking2506_freetext | 49.9 [43.1, 53.7] | 51.6 [45.8, 55.5] | 48.9 [42.4, 52.7]† | 39.6 [33.1, 46.3] | 26.1 [22.6, 30.1] | 95.3 | 0.0 [0.0, 65.8]† |
| minicpmv47_35b_a3b_fp8 | 86.4 [82.1, 91.5] | 77.4 [73.6, 82.6]† | 82.7 [76.6, 87.6] | 67.2 [59.6, 73.5] | 70.2 [67.1, 73.4] | 99.9 | 0.0 [0.0, 65.8]† |
| ovis25_9b | 37.1 [31.8, 42.7] | 40.3 [35.6, 44.6] | 36.9 [31.6, 42.3] | 32.5 [26.3, 39.0] | 13.7 [11.5, 17.8] | 77.8 | 16.7 [1.3, 75.9]† |
| qwen36_27b_fp8 | 83.9 [77.8, 89.1] | 74.1 [70.3, 79.9]† | 80.3 [73.7, 85.5] | 67.1 [60.3, 76.4] | 62.4 [58.8, 67.7] | 94.0 | 0.0 [0.0, 65.8]† |
| qwen36_35b_a3b_fp8 | 71.7 [66.2, 78.7] | 63.7 [58.8, 69.9]† | 68.4 [62.4, 75.2] | 60.2 [52.5, 66.8] | 39.3 [32.6, 44.8] | 81.3 | 0.0 [0.0, 65.8]† |

Counts (units / buildings / walks): agreement subset bal.: 1,726 / 22 / 43 · annotator bal., pass^3, coverage: 2,702 / 22 / 43 · geometry bal.: 1,952 / 22 / 43 · side-rule-violating bal.: 735 / 22 / 43 · undecidable: not_sure: 2 / 2 / 2

Baselines on the same cells (key only): marker_1.rain: majority (not_hit) 76.2, balanced 50.0; frequency guessing 63.6, balanced 50.0 · marker_1.sun: majority (not_hit) 65.1, balanced 50.0; frequency guessing 54.5, balanced 49.9 · marker_2.rain: majority (not_hit) 71.8, balanced 50.0; frequency guessing 59.4, balanced 50.0 · marker_2.sun: majority (not_hit) 57.3, balanced 50.0; frequency guessing 51.3, balanced 50.2 · marker_3.rain: majority (not_hit) 66.9, balanced 50.0; frequency guessing 55.7, balanced 50.1 · marker_3.sun: majority (not_hit) 60.5, balanced 50.0; frequency guessing 52.1, balanced 49.9 · marker_4.rain: majority (not_hit) 70.8, balanced 50.0; frequency guessing 58.6, balanced 50.0 · marker_4.sun: majority (not_hit) 56.5, balanced 50.0; frequency guessing 50.9, balanced 50.0 · marker_5.rain: majority (not_hit) 71.9, balanced 50.0; frequency guessing 59.3, balanced 49.8 · marker_5.sun: majority (not_hit) 58.3, balanced 50.0; frequency guessing 51.5, balanced 50.2 · marker_6.rain: majority (not_hit) 66.7, balanced 50.0; frequency guessing 55.4, balanced 49.9 · marker_6.sun: majority (not_hit) 53.6, balanced 50.0; frequency guessing 50.2, balanced 50.0 · marker_7.rain: majority (not_hit) 69.2, balanced 50.0; frequency guessing 57.1, balanced 49.8 · marker_7.sun: majority (not_hit) 60.5, balanced 50.0; frequency guessing 51.9, balanced 49.8 · marker_8.rain: majority (not_hit) 63.1, balanced 50.0; frequency guessing 53.4, balanced 50.0 · marker_8.sun: majority (not_hit) 54.2, balanced 50.0; frequency guessing 50.4, balanced 50.1

## S2-B (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | exact set | rain bal. | sunlight bal. | air bal. | visible_light bal. |
|---|---|---|---|---|---|
| glm46v_flash | 30.6 [23.8, 39.3] | 82.8 [69.8, 88.0]† | 75.6 [45.5, 79.7]† | 96.7 [86.3, 98.2]† | 71.2 [43.4, 80.7] |
| internvl35_14b | 26.8 [20.6, 35.4] | 76.7 [63.1, 84.7] | 63.8 [36.6, 75.2]† | 86.7 [75.1, 90.6]† | 64.1 [44.4, 82.4] |
| kimivl_a3b_thinking2506_freetext | 15.9 [11.6, 25.0] | 55.5 [44.7, 66.8]† | 63.1 [33.1, 69.4]† | 83.7 [72.8, 88.6]† | 60.6 [32.7, 69.7]† |
| minicpmv47_35b_a3b_fp8 | 54.4 [46.2, 62.6] | 84.2 [71.9, 88.4]† | 82.8 [53.4, 89.9]† | 99.0 [88.0, 99.5]† | 80.8 [56.1, 92.8] |
| ovis25_9b | 16.1 [11.7, 25.7] | 51.8 [40.4, 63.9] | 57.0 [29.3, 67.3]† | 76.5 [65.6, 83.9]† | 55.2 [30.0, 68.3] |
| qwen36_27b_fp8 | 48.4 [40.3, 56.5] | 95.2 [83.4, 97.7]† | 67.1 [38.8, 77.3] | 95.5 [85.2, 97.4]† | 79.2 [55.5, 92.9] |
| qwen36_35b_a3b_fp8 | 49.8 [41.7, 58.0] | 93.6 [82.3, 96.9]† | 67.8 [39.6, 78.1] | 97.0 [87.2, 98.5]† | 76.4 [54.3, 92.7] |

Counts (units / buildings / walks): exact set, rain bal., sunlight bal., air bal., visible_light bal.: 168 / 22 / 42

Baselines on the same cells (key only): channel.air: majority (True) 50.6, balanced 50.0; frequency guessing 50.1, balanced 50.1 · channel.rain: majority (False) 75.6, balanced 50.0; frequency guessing 63.2, balanced 50.1 · channel.sunlight: majority (True) 96.4, balanced 50.0; frequency guessing 93.1, balanced 50.1 · channel.visible_light: majority (True) 95.8, balanced 50.0; frequency guessing 92.0, balanced 50.1 · passes: majority (('sunlight', 'visible_light')) 45.8, balanced 20.0; frequency guessing 33.6, balanced 19.9

## S2-C (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | pair strict | items | items bal. | clear pairs | near-tie pairs |
|---|---|---|---|---|---|
| glm46v_flash | 12.6 [8.4, 21.7] | 42.7 [36.4, 48.8] | 43.1 [36.0, 55.0]† | 11.9 [7.3, 22.1]† | 13.9 [8.3, 34.0] |
| internvl35_14b | 2.6 [1.4, 10.0]† | 35.3 [29.7, 40.5] | 36.0 [29.5, 45.2]† | 3.6 [1.9, 13.5]† | 0.6 [0.5, 15.1]† |
| kimivl_a3b_thinking2506_freetext | 5.3 [3.1, 14.6]† | 35.1 [30.3, 40.0] | 35.0 [27.4, 44.8]† | 1.0 [0.6, 13.8]† | 13.3 [7.3, 33.0] |
| minicpmv47_35b_a3b_fp8 | 43.2 [34.0, 53.1] | 55.1 [43.1, 63.0] | 56.0 [43.8, 68.9] | 59.7 [46.5, 71.1] | 12.7 [7.9, 33.5]† |
| ovis25_9b | 8.1 [4.9, 17.8]† | 35.4 [27.9, 40.8] | 35.5 [27.8, 47.7]† | 6.6 [3.6, 16.2]† | 10.9 [5.9, 31.9]† |
| qwen36_27b_fp8 | 51.1 [41.1, 60.2] | 67.2 [59.5, 72.9] | 68.3 [58.8, 78.4] | 71.9 [58.0, 82.0] | 12.7 [7.6, 33.5] |
| qwen36_35b_a3b_fp8 | 47.0 [36.2, 56.0] | 63.2 [52.9, 68.7] | 64.4 [55.0, 72.9] | 70.0 [55.8, 79.3] | 4.8 [2.6, 20.4]† |

Counts (units / buildings / walks): pair strict: 156 / 19 / 41 · items, items bal.: 624 / 19 / 41 · clear pairs: 101 / 17 / 34 · near-tie pairs: 55 / 18 / 30

Baselines on the same cells (key only): answer: majority (about_the_same) 35.3, balanced 33.3; frequency guessing 33.4, balanced 33.3

## Q-DS (probe)

Role: probe: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | exact answer | text only |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 87.1 [70.4, 94.6] | 70.4 [44.7, 91.5] | 86.4 [69.1, 94.4] | 86.4 [69.1, 94.4] | 100.0 | 79.5 [61.6, 88.3] | 15.2 [8.8, 33.7] |
| internvl35_14b | 69.7 [52.7, 81.0] | 68.3 [35.4, 85.7] | 70.5 [52.8, 81.8] | 56.8 [38.6, 71.6] | 100.0 | 65.9 [48.7, 77.7] | 20.5 [12.2, 38.5] |
| kimivl_a3b_thinking2506_freetext | 84.8 [64.7, 91.1] | 54.2 [38.6, 83.0] | 86.4 [66.1, 92.8] | 77.3 [56.5, 86.3] | 100.0 | 72.7 [51.8, 81.7] | 22.0 [13.3, 39.2] |
| minicpmv47_35b_a3b_fp8 | 81.8 [64.7, 90.0] | 60.0 [39.8, 87.3] | 81.8 [64.5, 90.8] | 77.3 [59.0, 86.9] | 100.0 | 59.8 [43.2, 72.8] | 10.6 [5.2, 30.7] |
| ovis25_9b | 87.9 [72.3, 93.8] | 74.6 [45.8, 91.6] | 88.6 [72.9, 94.5] | 84.1 [68.2, 91.5] | 100.0 | 70.5 [54.1, 81.5] | 12.9 [7.3, 31.4] |
| qwen36_27b_fp8 | 85.6 [67.8, 91.9] | 69.6 [42.6, 89.8] | 88.6 [71.6, 94.3] | 77.3 [57.3, 86.6] | 100.0 | 73.5 [55.6, 83.2] | 87.1 [65.7, 92.2]† |
| qwen36_35b_a3b_fp8 | 84.8 [67.4, 91.4] | 65.4 [41.9, 88.8] | 88.6 [68.6, 94.5] | 70.5 [52.4, 81.3] | 99.2 | 59.8 [42.8, 72.5] | 13.6 [7.7, 32.0] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, exact answer, text only: 44 / 21 / 44

Baselines on the same cells (key only): answer: majority (open) 86.4, balanced 33.3; frequency guessing 75.3, balanced 32.7 · door_closed: majority (not_closed) 90.9, balanced 50.0; frequency guessing 83.4, balanced 49.7

## Q-ES (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 42.4 [33.5, 53.3] | 33.6 [19.1, 65.4]† | 43.4 [33.9, 55.0] | 31.0 [22.7, 43.8] | 98.7 | 28.7 [19.6, 38.5] |
| internvl35_14b | 40.6 [31.5, 50.8] | 41.8 [19.1, 66.8]† | 39.5 [28.7, 49.6] | 26.4 [18.6, 38.2] | 100.0 | 28.2 [16.1, 41.3] |
| kimivl_a3b_thinking2506_freetext | 37.0 [26.7, 51.1] | 43.0 [22.0, 69.4]† | 34.9 [24.2, 52.0] | 20.2 [11.8, 35.1] | 90.7 | 30.7 [22.4, 39.9] |
| minicpmv47_35b_a3b_fp8 | 48.8 [35.6, 57.7] | 47.6 [25.5, 72.0]† | 47.3 [33.9, 56.3] | 42.6 [30.5, 52.2] | 100.0 | 22.2 [13.2, 38.9] |
| ovis25_9b | 42.9 [32.0, 53.0] | 35.8 [18.9, 67.2]† | 42.6 [28.2, 53.5] | 23.3 [15.6, 37.5] | 99.7 | 38.2 [29.3, 47.7] |
| qwen36_27b_fp8 | 51.7 [41.4, 60.4] | 46.6 [25.8, 71.4]† | 54.3 [42.1, 62.5] | 41.9 [31.8, 51.8] | 100.0 | 29.7 [18.0, 44.7] |
| qwen36_35b_a3b_fp8 | 48.3 [37.5, 57.2] | 40.8 [23.6, 65.7]† | 49.6 [37.4, 58.0] | 42.6 [33.5, 53.5] | 100.0 | 24.8 [13.4, 41.2] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 129 / 22 / 43

Baselines on the same cells (key only): context: majority (semi_outdoor) 74.4, balanced 50.0; frequency guessing 62.1, balanced 50.3 · enclosure: majority (enclosed_porch) 67.4, balanced 25.0; frequency guessing 51.3, balanced 25.1 · shelter: majority (overhead) 48.8, balanced 33.3; frequency guessing 37.5, balanced 33.8

## Q-GD

| configuration | diverging items, both right | diverging: sun | acc (all items) | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|---|
| glm46v_flash | 11.1 [5.3, 44.8]† | 33.3 [17.4, 62.8] | 59.9 [44.9, 70.4] | 49.8 [32.7, 69.4]† | 62.8 [43.0, 73.6] | 30.9 [20.4, 45.2] | 100.0 | 67.7 [52.1, 77.4] |
| internvl35_14b | 5.6 [2.8, 39.0]† | 7.4 [3.4, 40.4]† | 76.6 [62.5, 85.0] | 50.2 [38.8, 68.4]† | 77.7 [62.6, 85.8] | 67.0 [53.7, 78.1] | 99.6 | 70.2 [54.8, 79.4] |
| kimivl_a3b_thinking2506_freetext | 20.4 [9.9, 53.2]† | 27.8 [14.2, 58.3]† | 73.0 [59.0, 82.2]† | 55.8 [40.8, 74.2]† | 75.5 [61.2, 85.6] | 50.0 [34.0, 64.4] | 98.6 | 62.4 [46.9, 72.5] |
| minicpmv47_35b_a3b_fp8 | 61.1 [35.3, 80.7] | 61.1 [35.3, 80.7] | 79.4 [63.2, 86.2] | 72.4 [50.0, 85.3]† | 78.7 [61.8, 85.5] | 67.0 [51.7, 76.4] | 100.0 | 68.8 [53.3, 78.2] |
| ovis25_9b | 51.9 [29.0, 75.6] | 51.9 [29.0, 75.6] | 62.8 [48.9, 73.5] | 58.6 [39.4, 76.0] | 63.8 [48.4, 75.9] | 45.7 [34.1, 58.7] | 92.9 | 71.3 [56.3, 80.7] |
| qwen36_27b_fp8 | 68.5 [39.1, 84.9] | 70.4 [40.1, 86.0] | 80.9 [65.7, 87.5]† | 76.9 [52.8, 88.0]† | 83.0 [63.9, 89.3]† | 67.0 [52.9, 77.0] | 99.3 | 71.6 [56.2, 80.4] |
| qwen36_35b_a3b_fp8 | 61.1 [32.8, 79.6] | 74.1 [44.8, 88.5] | 70.2 [56.1, 79.2] | 71.7 [49.3, 83.8]† | 77.7 [62.1, 85.2] | 47.9 [35.3, 60.5] | 96.5 | 69.1 [53.8, 78.7] |

Counts (units / buildings / walks): diverging items, both right, diverging: sun: 18 / 6 / 9 · acc (all items), bal., majority vote, pass^3, coverage, text only: 94 / 8 / 12

Baselines on the same cells (key only): rain: majority (not_hit) 100.0, balanced 100.0; frequency guessing 100.0, balanced 100.0 · sun: majority (not_hit) 61.7, balanced 50.0; frequency guessing 52.9, balanced 50.1

## Q-HS

| configuration | pair strict | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 38.3 [30.5, 45.7] | 51.6 [43.5, 57.5] | 53.8 [43.9, 63.2] | 54.7 [44.6, 61.2] | 30.7 [23.8, 37.9] | 100.0 | 30.6 [25.7, 35.1] |
| internvl35_14b | 18.8 [14.2, 26.4] | 38.5 [33.2, 44.5] | 40.3 [32.3, 49.4] | 39.0 [32.7, 46.0] | 22.9 [18.1, 28.9] | 99.2 | 29.0 [24.5, 33.8] |
| kimivl_a3b_thinking2506_freetext | 18.6 [14.4, 26.0] | 37.6 [33.1, 42.9] | 35.6 [28.4, 44.6]† | 33.9 [29.6, 40.4] | 12.7 [10.2, 18.3] | 98.8 | 28.7 [24.3, 33.3] |
| minicpmv47_35b_a3b_fp8 | 58.3 [47.1, 63.7] | 64.7 [53.5, 68.0] | 68.5 [54.0, 74.1]† | 64.4 [50.4, 67.3]† | 55.7 [43.6, 59.4] | 100.0 | 28.5 [24.2, 33.9] |
| ovis25_9b | 19.9 [15.1, 27.2] | 37.4 [32.0, 43.6] | 37.1 [28.9, 47.0]† | 34.5 [27.7, 43.0] | 12.3 [8.9, 21.0]† | 86.2 | 34.0 [29.6, 39.1] |
| qwen36_27b_fp8 | 61.0 [52.8, 67.2] | 66.9 [59.2, 71.3] | 71.5 [60.9, 77.8]† | 69.1 [60.5, 73.4] | 57.0 [47.5, 62.5] | 100.0 | 32.3 [27.9, 37.3] |
| qwen36_35b_a3b_fp8 | 60.9 [51.7, 66.8] | 66.7 [58.1, 70.7] | 71.2 [60.2, 76.8]† | 67.2 [59.0, 71.6] | 58.3 [46.6, 62.5] | 99.5 | 28.9 [24.6, 33.6] |

Counts (units / buildings / walks): pair strict: 236 / 23 / 50 · acc, bal., majority vote, pass^3, coverage, text only: 472 / 23 / 50

Baselines on the same cells (key only): answer: majority (about_the_same) 41.1, balanced 33.3; frequency guessing 34.3, balanced 33.4

## Q-HOT (descriptive)

Role: descriptive: intervals only, no ranking or Holm test.

| configuration | pair strict | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 100.0 [20.7, 100.0] | 100.0 [19.5, 99.0]‡ | 100.0 [15.7, 98.7]‡ | 100.0 [19.5, 99.0]‡ | 100.0 [19.5, 99.0]‡ | 100.0 | 66.7 [11.8, 92.8] |
| internvl35_14b | 100.0 [20.7, 100.0] | 100.0 [19.5, 99.0]‡ | 100.0 [15.7, 98.7]‡ | 100.0 [19.5, 99.0]‡ | 100.0 [19.5, 99.0]‡ | 100.0 | 50.0 [9.4, 90.6] |
| kimivl_a3b_thinking2506_freetext | 100.0 [20.7, 100.0] | 100.0 [19.5, 99.0]‡ | 100.0 [15.7, 98.7]‡ | 100.0 [19.5, 99.0]‡ | 100.0 [19.5, 99.0]‡ | 100.0 | 33.3 [7.2, 88.2] |
| minicpmv47_35b_a3b_fp8 | 100.0 [20.7, 100.0] | 100.0 [19.5, 99.0]‡ | 100.0 [15.7, 98.7]‡ | 100.0 [19.5, 99.0]‡ | 100.0 [19.5, 99.0]‡ | 100.0 | 66.7 [11.8, 92.8] |
| ovis25_9b | 0.0 [0.0, 79.3] | 33.3 [7.2, 88.2] | 33.3 [5.6, 88.6] | 50.0 [9.4, 90.6] | 0.0 [1.0, 80.5]‡ | 100.0 | 50.0 [9.4, 90.6] |
| qwen36_27b_fp8 | 0.0 [0.0, 79.3] | 33.3 [7.2, 88.2] | 33.3 [6.3, 90.0] | 0.0 [1.0, 80.5]‡ | 0.0 [1.0, 80.5]‡ | 100.0 | 50.0 [9.4, 90.6] |
| qwen36_35b_a3b_fp8 | 0.0 [0.0, 79.3] | 0.0 [1.0, 80.5]‡ | 0.0 [1.2, 84.0]‡ | 0.0 [1.0, 80.5]‡ | 0.0 [1.0, 80.5]‡ | 100.0 | 66.7 [11.8, 92.8] |

Counts (units / buildings / walks): pair strict: 1 / 1 / 1 · acc, bal., majority vote, pass^3, coverage, text only: 2 / 1 / 1

Baselines on the same cells (key only): answer: majority (first) 50.0, balanced 50.0; frequency guessing 51.0, balanced 51.0

## Q-MR (probe)

Role: probe: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 97.8 [92.0, 99.0]† | 98.1 [88.9, 99.2]† | 97.6 [91.3, 98.9]† | 97.3 [90.8, 98.8]† | 100.0 | 50.5 [44.8, 56.6] |
| internvl35_14b | 98.2 [94.1, 99.0]† | 98.5 [89.9, 99.1]† | 98.5 [90.8, 99.1]† | 97.3 [93.3, 98.4]† | 100.0 | 49.5 [43.4, 55.3] |
| kimivl_a3b_thinking2506_freetext | 85.2 [75.1, 90.0]† | 86.1 [75.3, 91.0]† | 88.8 [72.4, 92.2]† | 71.0 [55.7, 80.4] | 94.6 | 43.5 [37.7, 49.3] |
| minicpmv47_35b_a3b_fp8 | 99.9 [89.6, 99.8]†‡ | 99.9 [89.8, 99.9]†‡ | 100.0 [91.2, 100.0]†‡ | 99.7 [89.4, 99.8]† | 100.0 | 51.9 [45.7, 57.9] |
| ovis25_9b | 96.7 [93.0, 98.0]† | 96.1 [88.0, 97.7]† | 97.6 [93.4, 98.6]† | 93.5 [88.0, 95.4]† | 100.0 | 52.7 [46.5, 58.3] |
| qwen36_27b_fp8 | 100.0 [91.2, 100.0]†‡ | 100.0 [90.5, 99.9]†‡ | 100.0 [91.2, 100.0]†‡ | 100.0 [91.2, 100.0]†‡ | 100.0 | 55.1 [49.2, 60.7] |
| qwen36_35b_a3b_fp8 | 99.9 [89.7, 99.8]†‡ | 99.9 [89.9, 99.9]†‡ | 100.0 [91.2, 100.0]†‡ | 99.7 [89.6, 99.8]† | 100.0 | 45.2 [39.7, 51.3] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 338 / 22 / 43

Baselines on the same cells (key only): marker_1: majority (no) 60.5, balanced 50.0; frequency guessing 52.3, balanced 50.1 · marker_2: majority (yes) 58.5, balanced 50.0; frequency guessing 51.5, balanced 50.1 · marker_3: majority (no) 74.4, balanced 50.0; frequency guessing 61.9, balanced 49.9 · marker_4: majority (no) 52.4, balanced 50.0; frequency guessing 50.2, balanced 50.1 · marker_5: majority (no) 52.4, balanced 50.0; frequency guessing 49.8, balanced 49.6 · marker_6: majority (no) 76.2, balanced 50.0; frequency guessing 63.7, balanced 49.9 · marker_7: majority (no) 60.5, balanced 50.0; frequency guessing 52.4, balanced 50.2 · marker_8: majority (no) 66.7, balanced 50.0; frequency guessing 55.6, balanced 50.0

## Q-OS (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 68.9 [57.2, 80.0] | 81.3 [42.4, 89.9]† | 71.9 [59.3, 83.7] | 59.6 [48.7, 72.1] | 100.0 | 18.0 [10.6, 35.8] |
| internvl35_14b | 57.3 [45.5, 68.1] | 60.2 [40.7, 82.0]† | 57.3 [45.5, 68.0] | 48.3 [36.5, 60.3] | 100.0 | 18.0 [10.6, 35.8] |
| kimivl_a3b_thinking2506_freetext | 80.1 [67.5, 88.2] | 74.1 [41.3, 91.0]† | 83.1 [67.4, 91.6] | 66.3 [52.1, 78.9] | 97.4 | 23.6 [15.4, 35.5] |
| minicpmv47_35b_a3b_fp8 | 86.9 [75.6, 92.9] | 89.4 [49.8, 95.4]† | 89.9 [77.3, 95.0] | 80.9 [69.7, 89.9] | 100.0 | 22.8 [14.2, 37.9] |
| ovis25_9b | 83.5 [70.7, 90.6] | 68.5 [46.4, 92.4]† | 85.4 [70.2, 91.6] | 74.2 [57.2, 85.1] | 100.0 | 73.0 [56.0, 80.1] |
| qwen36_27b_fp8 | 91.8 [80.2, 95.9]† | 79.4 [51.7, 95.3]† | 92.1 [78.4, 95.6]† | 84.3 [72.8, 93.8] | 98.5 | 18.0 [10.6, 35.8] |
| qwen36_35b_a3b_fp8 | 86.5 [76.3, 92.9] | 87.1 [48.2, 94.9]† | 86.5 [74.6, 93.3] | 80.9 [70.4, 89.5] | 99.3 | 18.4 [10.7, 35.9] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 89 / 22 / 47

Baselines on the same cells (key only): reflectance: majority (reflective) 80.9, balanced 50.0; frequency guessing 68.9, balanced 49.8 · type: majority (glass) 81.0, balanced 33.3; frequency guessing 68.3, balanced 33.2

## Q-PA (control)

Role: control: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 39.1 [32.5, 49.4] | 50.0 [38.2, 59.3] | 38.6 [32.1, 49.4] | 26.2 [21.2, 41.2] | 100.0 | 25.7 [20.0, 35.0] |
| internvl35_14b | 27.4 [21.8, 35.8] | 23.3 [14.8, 33.9] | 26.7 [21.2, 35.4] | 22.8 [17.6, 30.8] | 99.7 | 27.6 [21.7, 36.2] |
| kimivl_a3b_thinking2506_freetext | 37.3 [30.8, 46.0] | 44.0 [32.7, 54.6] | 33.7 [27.4, 46.3] | 13.9 [9.9, 24.7]† | 97.9 | 31.2 [25.2, 40.3] |
| minicpmv47_35b_a3b_fp8 | 67.8 [60.3, 74.8] | 52.4 [43.4, 62.5] | 67.8 [60.3, 75.1] | 54.5 [46.4, 63.3] | 100.0 | 51.2 [43.4, 58.6] |
| ovis25_9b | 29.7 [23.8, 39.2] | 28.2 [19.4, 40.3] | 24.8 [19.2, 35.0] | 20.8 [15.6, 31.5] | 99.0 | 28.9 [22.8, 37.7] |
| qwen36_27b_fp8 | 92.6 [84.6, 95.1]† | 88.9 [78.0, 93.8] | 93.6 [83.8, 95.9]† | 87.1 [76.2, 91.1]† | 100.0 | 78.7 [70.7, 83.6] |
| qwen36_35b_a3b_fp8 | 92.7 [85.7, 95.3]† | 90.3 [79.0, 94.7]† | 94.6 [83.7, 96.5]† | 86.6 [77.5, 91.4] | 99.2 | 43.4 [36.3, 51.2] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 202 / 22 / 42

Baselines on the same cells (key only): rain: majority (no) 51.2, balanced 50.0; frequency guessing 50.0, balanced 50.0 · sunlight: majority (yes) 91.2, balanced 50.0; frequency guessing 83.9, balanced 50.1 · visible_light: majority (yes) 92.9, balanced 50.0; frequency guessing 86.6, balanced 50.1

## Q-PO (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | exact answer | text only |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 59.1 [43.7, 67.6] | 59.2 [38.6, 71.0] | 57.7 [40.7, 66.0] | 43.3 [28.2, 53.5] | 100.0 | 44.3 [32.1, 54.9] | 47.4 [35.9, 69.0] |
| internvl35_14b | 55.7 [43.3, 68.1] | 56.7 [40.7, 70.8] | 54.6 [40.8, 67.7] | 37.1 [28.0, 54.3] | 100.0 | 32.0 [23.2, 45.3] | 48.8 [37.9, 69.8]† |
| kimivl_a3b_thinking2506_freetext | 51.9 [37.8, 62.9] | 50.6 [36.6, 64.8] | 53.6 [35.4, 63.8] | 35.1 [22.7, 46.8] | 100.0 | 27.8 [19.0, 40.3] | 44.0 [34.4, 61.6] |
| minicpmv47_35b_a3b_fp8 | 44.7 [33.2, 60.8] | 46.5 [34.7, 60.0] | 42.3 [32.1, 62.6] | 35.1 [26.2, 54.1] | 100.0 | 17.9 [11.7, 31.0] | 49.1 [38.7, 69.1] |
| ovis25_9b | 50.9 [39.3, 62.8] | 51.9 [36.7, 66.0] | 50.5 [37.8, 63.2] | 33.0 [23.6, 48.4] | 96.6 | 13.1 [8.1, 24.3]† | 45.7 [35.4, 63.3] |
| qwen36_27b_fp8 | 57.4 [42.1, 71.2] | 59.4 [43.7, 67.3]† | 56.7 [40.3, 71.6] | 51.5 [36.7, 66.7] | 100.0 | 10.7 [6.4, 21.9]† | 48.8 [35.9, 59.4] |
| qwen36_35b_a3b_fp8 | 47.1 [35.8, 66.6] | 49.3 [38.8, 60.0]† | 45.4 [34.1, 64.6] | 42.3 [30.6, 63.3] | 100.0 | 9.6 [6.1, 24.6]† | 46.0 [35.5, 58.1] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, exact answer, text only: 97 / 17 / 36

Baselines on the same cells (key only): answer: majority (none) 52.6, balanced 33.3; frequency guessing 49.0, balanced 33.2 · obstruction_overhead: majority (no) 52.6, balanced 50.0; frequency guessing 50.0, balanced 49.8

## Q-RS

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 76.8 [67.5, 84.6] | 76.8 [63.3, 85.6] | 76.8 [66.7, 84.9] | 68.1 [58.9, 79.8] | 100.0 | 49.0 [41.5, 58.6] |
| internvl35_14b | 73.3 [65.4, 79.7] | 73.5 [61.5, 81.6]† | 74.9 [65.7, 81.5] | 58.0 [50.1, 66.8] | 100.0 | 48.3 [41.0, 57.8] |
| kimivl_a3b_thinking2506_freetext | 59.7 [51.6, 66.5] | 60.1 [48.3, 69.1]† | 63.8 [54.2, 70.3] | 32.4 [25.5, 41.1] | 100.0 | 48.5 [41.1, 56.9] |
| minicpmv47_35b_a3b_fp8 | 74.1 [66.0, 80.1] | 74.7 [63.7, 81.3]† | 75.8 [67.8, 81.8] | 62.8 [54.9, 70.5] | 99.8 | 48.3 [41.0, 57.8] |
| ovis25_9b | 63.9 [56.1, 70.5] | 63.8 [52.3, 72.7]† | 67.1 [59.1, 73.7] | 37.2 [30.2, 45.6] | 100.0 | 50.1 [42.5, 57.5] |
| qwen36_27b_fp8 | 84.7 [76.6, 89.0] | 84.9 [72.7, 90.0]† | 85.5 [77.0, 89.9] | 74.9 [65.6, 81.3] | 99.8 | 48.3 [41.0, 57.8] |
| qwen36_35b_a3b_fp8 | 81.2 [73.7, 86.3] | 81.5 [70.4, 87.6]† | 83.6 [75.2, 88.6] | 69.6 [61.9, 77.1] | 99.8 | 51.2 [43.7, 58.9] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 207 / 22 / 42

Baselines on the same cells (key only): answer: majority (yes) 51.7, balanced 50.0; frequency guessing 50.1, balanced 50.1

## Q-ST

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 84.0 [74.1, 88.4] | 83.0 [69.0, 89.2]† | 85.0 [73.4, 89.0] | 77.5 [66.3, 82.8] | 100.0 | 56.5 [48.2, 64.6] |
| internvl35_14b | 72.3 [61.9, 78.3] | 72.7 [58.0, 81.0] | 71.9 [59.8, 77.7] | 61.9 [51.9, 69.3] | 100.0 | 59.0 [50.5, 66.9] |
| kimivl_a3b_thinking2506_freetext | 63.1 [53.5, 70.3] | 64.7 [51.8, 74.2] | 66.9 [56.0, 73.9] | 37.5 [27.7, 45.7] | 100.0 | 46.2 [38.0, 54.9] |
| minicpmv47_35b_a3b_fp8 | 89.2 [77.3, 92.2]† | 89.3 [74.3, 93.3]† | 91.2 [76.2, 93.6]† | 81.9 [66.8, 85.8] | 100.0 | 58.8 [50.3, 66.8] |
| ovis25_9b | 70.6 [61.5, 77.1] | 70.3 [56.5, 79.2]† | 72.5 [62.2, 79.3] | 56.9 [45.0, 63.8] | 100.0 | 57.9 [49.5, 65.9] |
| qwen36_27b_fp8 | 87.7 [77.5, 91.2] | 87.1 [72.9, 91.9]† | 88.8 [74.6, 91.6]† | 80.6 [67.4, 85.2] | 100.0 | 59.0 [50.6, 66.9] |
| qwen36_35b_a3b_fp8 | 86.9 [75.6, 90.5]† | 86.6 [71.6, 91.7]† | 88.8 [74.7, 91.6]† | 78.8 [64.4, 83.5] | 100.0 | 57.9 [49.6, 66.0] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 160 / 23 / 50

Baselines on the same cells (key only): answer: majority (different) 58.8, balanced 50.0; frequency guessing 51.4, balanced 49.8

## Q-SH

| configuration | pair strict | pair strict, stereotype-controlled | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|---|
| glm46v_flash | 76.7 [63.5, 83.7] | 61.3 [31.7, 72.3] | 84.1 [73.1, 88.5] | 84.1 [71.7, 89.5] | 86.1 [72.9, 90.4] | 75.0 [62.2, 80.8] | 100.0 | 57.2 [47.6, 64.8] |
| internvl35_14b | 44.1 [33.0, 57.5] | 47.3 [23.7, 62.1] | 64.1 [53.6, 72.7] | 64.1 [51.8, 73.9] | 65.0 [52.3, 75.5] | 42.8 [32.8, 55.2] | 99.3 | 28.9 [22.4, 37.7] |
| kimivl_a3b_thinking2506_freetext | 40.4 [28.0, 51.0] | 35.5 [17.2, 52.7] | 59.4 [47.2, 66.2] | 59.4 [45.7, 68.6] | 63.9 [48.0, 70.9] | 29.4 [17.0, 37.5] | 99.4 | 24.6 [19.1, 33.4] |
| minicpmv47_35b_a3b_fp8 | 78.9 [64.6, 86.0] | 75.3 [38.8, 82.1] | 85.7 [73.2, 90.5] | 85.7 [71.8, 91.2] | 87.2 [73.7, 92.6] | 78.9 [65.4, 85.7] | 100.0 | 47.0 [38.7, 54.7] |
| ovis25_9b | 51.5 [39.7, 62.5] | 35.5 [19.2, 54.5] | 66.1 [55.6, 73.5] | 66.1 [53.6, 75.2] | 66.1 [53.0, 74.6] | 46.1 [35.8, 56.3] | 98.0 | 31.3 [24.6, 39.4] |
| qwen36_27b_fp8 | 85.6 [73.1, 91.8] | 79.6 [49.7, 87.7] | 89.8 [78.6, 94.3] | 89.8 [78.0, 94.3]† | 91.1 [78.8, 95.3]† | 82.2 [69.2, 90.7] | 99.8 | 10.0 [6.6, 16.6]† |
| qwen36_35b_a3b_fp8 | 79.6 [67.3, 87.2] | 73.1 [41.9, 82.3] | 85.6 [75.9, 90.9] | 85.6 [74.2, 91.2] | 87.8 [77.5, 93.8] | 76.1 [63.0, 84.5] | 100.0 | 36.1 [29.2, 44.5] |

Counts (units / buildings / walks): pair strict: 90 / 20 / 32 · pair strict, stereotype-controlled: 31 / 13 / 15 · acc, bal., majority vote, pass^3, coverage, text only: 180 / 20 / 32

Baselines on the same cells (key only): answer: majority (second) 50.0, balanced 50.0; frequency guessing 50.3, balanced 50.3

## Q-SP (descriptive)

Role: descriptive: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 88.1 [68.2, 92.0]† | 87.2 [56.0, 93.5] | 89.6 [68.6, 93.0]† | 85.1 [65.7, 90.1] | 100.0 | 76.6 [63.8, 87.4] |
| internvl35_14b | 81.6 [67.3, 90.3] | 56.0 [45.4, 71.7] | 80.6 [66.5, 90.1] | 80.6 [66.5, 90.1] | 100.0 | 79.1 [65.7, 89.7] |
| kimivl_a3b_thinking2506_freetext | 60.2 [46.8, 72.4] | 57.3 [36.2, 74.9] | 67.2 [52.3, 80.4] | 34.3 [23.8, 50.2] | 99.5 | 74.6 [62.2, 86.7] |
| minicpmv47_35b_a3b_fp8 | 79.1 [64.6, 88.7] | 82.4 [54.1, 91.9] | 80.6 [64.5, 90.2] | 73.1 [58.1, 84.9] | 100.0 | 32.8 [22.0, 45.8] |
| ovis25_9b | 87.1 [71.3, 92.2]† | 76.9 [53.2, 87.6] | 89.6 [73.1, 95.4] | 74.6 [55.4, 83.5] | 97.5 | 79.1 [65.7, 89.7] |
| qwen36_27b_fp8 | 87.6 [70.7, 92.3] | 89.5 [61.2, 94.7]† | 89.6 [71.7, 93.8] | 80.6 [62.6, 87.5] | 100.0 | 77.6 [64.3, 87.9] |
| qwen36_35b_a3b_fp8 | 71.6 [58.0, 82.5] | 80.3 [54.9, 88.7]† | 71.6 [58.0, 83.2] | 58.2 [45.2, 73.5] | 100.0 | 58.2 [45.7, 70.7] |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 67 / 19 / 39

Baselines on the same cells (key only): answer: majority (stays_on_surface) 79.1, balanced 50.0; frequency guessing 66.8, balanced 50.1

## Q-SU (diagnostic)

Role: diagnostic: intervals only, no ranking or Holm test.

| configuration | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|
| glm46v_flash | 73.3 [45.9, 88.6] | 56.7 [22.6, 90.8]† | 73.3 [45.9, 88.6] | 73.3 [45.9, 88.6] | 100.0 | 20.0 [7.8, 49.1] |
| internvl35_14b | 48.9 [26.7, 72.7] | 37.8 [11.7, 85.3]† | 40.0 [18.9, 66.4] | 40.0 [18.9, 66.4] | 100.0 | 11.1 [3.8, 39.2] |
| kimivl_a3b_thinking2506_freetext | 28.9 [13.2, 55.8] | 20.0 [6.5, 76.5]† | 33.3 [13.7, 58.4] | 6.7 [1.7, 33.2]† | 93.3 | 8.9 [3.8, 38.2]† |
| minicpmv47_35b_a3b_fp8 | 80.0 [53.0, 92.5] | 64.4 [24.6, 93.4]† | 80.0 [53.0, 92.5] | 73.3 [47.4, 90.7] | 97.8 | 20.0 [8.1, 47.8] |
| ovis25_9b | 40.0 [20.9, 66.6] | 34.4 [12.5, 81.0]† | 40.0 [20.8, 67.7] | 33.3 [16.0, 61.3] | 97.8 | 22.2 [8.9, 50.0] |
| qwen36_27b_fp8 | 86.7 [59.5, 95.7] | 70.0 [29.0, 94.6]† | 86.7 [59.5, 95.7] | 86.7 [59.5, 95.7] | 100.0 | 22.2 [9.0, 49.3] |
| qwen36_35b_a3b_fp8 | 82.2 [54.9, 93.3] | 65.6 [26.3, 93.7]† | 80.0 [53.0, 92.5] | 80.0 [53.0, 92.5] | 100.0 | 11.1 [4.3, 39.2]† |

Counts (units / buildings / walks): acc, bal., majority vote, pass^3, coverage, text only: 15 / 10 / 13

Baselines on the same cells (key only): answer: majority (wood_bamboo) 40.0, balanced 20.0; frequency guessing 26.4, balanced 20.2

## Q-WARM

| configuration | pair strict | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|
| glm46v_flash | 32.3 [21.1, 43.9] | 40.3 [28.3, 49.9] | 42.6 [29.9, 55.0] | 39.3 [26.3, 49.0] | 29.6 [18.2, 42.2] | 100.0 | 38.6 [31.2, 47.1] |
| internvl35_14b | 16.0 [10.1, 26.4] | 25.9 [19.9, 34.1] | 27.6 [19.7, 41.6]† | 24.5 [18.4, 32.7] | 22.4 [17.0, 31.0] | 100.0 | 28.6 [22.2, 36.6] |
| kimivl_a3b_thinking2506_freetext | 19.7 [13.1, 30.4]† | 38.4 [31.5, 47.2] | 38.7 [27.6, 52.9]† | 32.1 [25.4, 42.8] | 10.7 [6.3, 17.6] | 97.8 | 33.2 [26.3, 41.0] |
| minicpmv47_35b_a3b_fp8 | 42.9 [28.5, 54.1] | 46.9 [32.3, 56.5] | 49.4 [34.3, 61.2] | 45.9 [28.9, 54.8] | 39.8 [26.1, 51.2] | 100.0 | 28.1 [21.4, 36.8] |
| ovis25_9b | 15.6 [10.1, 26.5]† | 32.5 [25.9, 41.0] | 33.0 [22.5, 47.9]† | 27.0 [21.5, 37.3] | 11.2 [6.3, 19.7] | 92.2 | 34.0 [27.2, 42.0] |
| qwen36_27b_fp8 | 43.2 [31.2, 54.4] | 49.3 [37.9, 58.0] | 52.4 [39.8, 62.7] | 49.0 [34.9, 57.6] | 38.3 [26.2, 49.1] | 100.0 | 29.3 [22.8, 37.4] |
| qwen36_35b_a3b_fp8 | 39.8 [28.3, 51.6] | 49.3 [38.6, 57.7] | 52.3 [39.8, 62.4] | 51.5 [36.7, 59.3] | 35.2 [24.6, 47.1] | 98.5 | 32.7 [26.3, 41.2] |

Counts (units / buildings / walks): pair strict: 98 / 20 / 38 · acc, bal., majority vote, pass^3, coverage, text only: 196 / 20 / 38

Baselines on the same cells (key only): answer: majority (about_the_same) 37.8, balanced 33.3; frequency guessing 33.6, balanced 33.3

## Pre-specified comparisons (each configuration vs the reference; Holm)

| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |
|---|---|---|---|---|---|---|---|---|
| S2-P | material type accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -6.6 [-11.7, -0.7] | 0.026 | 0.823 | [-13.2, +0.9] | 363 / 23 / 50 |
| S2-P | material type accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -17.6 [-23.0, -11.8] | 0.000 | 0.000 | [-23.9, -11.2] | 363 / 23 / 50 |
| S2-P | material type accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -35.8 [-42.0, -27.8] | 0.000 | 0.000 | [-42.9, -27.6] | 363 / 23 / 50 |
| S2-P | material type accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -14.0 [-20.0, -5.7] | 0.001 | 0.031 | [-21.2, -6.9] | 363 / 23 / 50 |
| S2-P | material type accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +3.3 [-1.9, +8.4] | 0.183 | 1.000 | [-1.8, +8.6] | 363 / 23 / 50 |
| S2-P | material type accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +3.3 [-2.7, +8.9] | 0.269 | 1.000 | [-3.5, +9.4] | 363 / 23 / 50 |
| S2-D | balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | +0.2 [-13.4, +18.5] | 0.730 | 1.000 | [-13.3, +13.8] | 109 / 21 / 39 |
| S2-D | balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | +2.7 [-12.2, +21.2] | 0.596 | 1.000 | [-9.5, +17.5] | 109 / 21 / 39 |
| S2-D | balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -15.9 [-31.4, +4.2] | 0.122 | 1.000 | [-28.8, -1.7] | 109 / 21 / 39 |
| S2-D | balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -6.3 [-22.8, +10.3] | 0.458 | 1.000 | [-18.7, +6.9] | 109 / 21 / 39 |
| S2-D | balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +9.3 [-4.9, +25.1] | 0.205 | 1.000 | [-2.7, +22.1] | 109 / 21 / 39 |
| S2-D | balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +11.4 [-2.2, +26.0] | 0.093 | 1.000 | [+0.4, +23.5] | 109 / 21 / 39 |
| S2-A | balanced accuracy on the key-agreement subset | glm46v_flash | minicpmv47_35b_a3b_fp8 | -27.2 [-34.5, -21.0] | 0.000 | 0.000 | [-32.2, -23.1] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | internvl35_14b | minicpmv47_35b_a3b_fp8 | -25.6 [-33.5, -22.0] | 0.000 | 0.000 | [-32.6, -20.2] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -36.5 [-43.7, -32.7] | 0.000 | 0.000 | [-43.9, -30.4] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | ovis25_9b | minicpmv47_35b_a3b_fp8 | -49.3 [-55.6, -44.2] | 0.000 | 0.000 | [-55.2, -44.3] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | -2.6 [-6.0, +1.1] | 0.161 | 1.000 | [-5.7, +0.2] | 1,726 / 22 / 43 |
| S2-A | balanced accuracy on the key-agreement subset | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | -14.7 [-18.8, -10.2] | 0.000 | 0.000 | [-19.4, -10.7] | 1,726 / 22 / 43 |
| S2-M | recall material type from own notes (M_note, every round) | glm46v_flash | minicpmv47_35b_a3b_fp8 | -3.4 [-11.8, +5.5] | 0.404 | 1.000 | [-13.0, +5.5] | 412 / 20 / 36 |
| S2-M | recall material type from own notes (M_note, every round) | internvl35_14b | minicpmv47_35b_a3b_fp8 | -16.7 [-27.8, -5.1] | 0.004 | 0.165 | [-27.5, -7.7] | 412 / 20 / 36 |
| S2-M | recall material type from own notes (M_note, every round) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -40.9 [-46.6, -23.4] | 0.000 | 0.000 | [-50.6, -30.3] | 381 / 20 / 36 |
| S2-M | recall material type from own notes (M_note, every round) | ovis25_9b | minicpmv47_35b_a3b_fp8 | -5.1 [-17.9, +1.5] | 0.120 | 1.000 | [-14.3, +3.7] | 412 / 20 / 36 |
| S2-M | recall material type from own notes (M_note, every round) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +1.9 [-9.0, +9.8] | 0.977 | 1.000 | [-9.8, +12.0] | 412 / 20 / 36 |
| S2-M | recall material type from own notes (M_note, every round) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | -3.4 [-15.5, +3.5] | 0.230 | 1.000 | [-15.6, +6.0] | 412 / 20 / 36 |
| Q-GD | both fields right on the diverging items | glm46v_flash | minicpmv47_35b_a3b_fp8 | -50.0 [-66.2, -8.5] | 0.014 | 0.488 | [-71.7, -26.7] | 18 / 6 / 9 |
| Q-GD | both fields right on the diverging items | internvl35_14b | minicpmv47_35b_a3b_fp8 | -55.6 [-72.3, -18.0] | 0.003 | 0.135 | [-75.0, -39.1] | 18 / 6 / 9 |
| Q-GD | both fields right on the diverging items | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -40.7 [-59.5, -4.2] | 0.024 | 0.805 | [-61.4, -18.8] | 18 / 6 / 9 |
| Q-GD | both fields right on the diverging items | ovis25_9b | minicpmv47_35b_a3b_fp8 | -9.3 [-35.1, +21.7] | 0.657 | 1.000 | [-33.3, +15.0] | 18 / 6 / 9 |
| Q-GD | both fields right on the diverging items | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +7.4 [-21.8, +32.2] | 0.771 | 1.000 | [-16.7, +31.5] | 18 / 6 / 9 |
| Q-GD | both fields right on the diverging items | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +0.0 [-28.4, +27.1] | 0.960 | 1.000 | [-27.5, +23.8] | 18 / 6 / 9 |
| Q-HS | pair-level strict accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -20.1 [-26.6, -11.6] | 0.000 | 0.000 | [-26.6, -10.8] | 236 / 23 / 50 |
| Q-HS | pair-level strict accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -39.5 [-45.1, -28.5] | 0.000 | 0.000 | [-48.9, -28.4] | 236 / 23 / 50 |
| Q-HS | pair-level strict accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -39.7 [-46.0, -27.1] | 0.000 | 0.000 | [-49.8, -27.0] | 236 / 23 / 50 |
| Q-HS | pair-level strict accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -38.4 [-44.5, -27.4] | 0.000 | 0.000 | [-47.3, -26.8] | 236 / 23 / 50 |
| Q-HS | pair-level strict accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +2.7 [-2.8, +9.2] | 0.290 | 1.000 | [-2.8, +9.9] | 236 / 23 / 50 |
| Q-HS | pair-level strict accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +2.5 [-2.6, +8.3] | 0.313 | 1.000 | [-2.8, +9.3] | 236 / 23 / 50 |
| Q-RS | balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | +2.1 [-9.4, +12.0] | 0.703 | 1.000 | [-6.3, +11.3] | 207 / 22 / 42 |
| Q-RS | balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -1.2 [-12.2, +8.7] | 0.780 | 1.000 | [-8.4, +7.6] | 207 / 22 / 42 |
| Q-RS | balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -14.7 [-25.4, -3.9] | 0.006 | 0.222 | [-22.8, -7.0] | 207 / 22 / 42 |
| Q-RS | balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -10.9 [-22.8, +1.2] | 0.080 | 1.000 | [-18.9, -1.4] | 207 / 22 / 42 |
| Q-RS | balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +10.2 [+1.4, +17.8] | 0.026 | 0.823 | [+4.1, +16.5] | 207 / 22 / 42 |
| Q-RS | balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +6.8 [-1.2, +14.6] | 0.087 | 1.000 | [+1.2, +13.0] | 207 / 22 / 42 |
| Q-ST | balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -6.2 [-15.5, +3.6] | 0.235 | 1.000 | [-12.9, +0.9] | 160 / 23 / 50 |
| Q-ST | balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -16.6 [-26.9, -4.6] | 0.005 | 0.209 | [-25.0, -9.6] | 160 / 23 / 50 |
| Q-ST | balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -24.6 [-35.3, -11.6] | 0.001 | 0.023 | [-33.3, -14.6] | 160 / 23 / 50 |
| Q-ST | balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -19.0 [-30.1, -5.0] | 0.006 | 0.222 | [-27.7, -9.2] | 160 / 23 / 50 |
| Q-ST | balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | -2.1 [-10.7, +6.5] | 0.620 | 1.000 | [-8.3, +3.7] | 160 / 23 / 50 |
| Q-ST | balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | -2.7 [-11.3, +6.5] | 0.601 | 1.000 | [-9.1, +3.5] | 160 / 23 / 50 |
| Q-SH | pair-level strict accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -2.2 [-11.8, +8.0] | 0.702 | 1.000 | [-13.9, +8.4] | 90 / 20 / 32 |
| Q-SH | pair-level strict accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -34.8 [-44.5, -20.2] | 0.000 | 0.000 | [-46.9, -21.4] | 90 / 20 / 32 |
| Q-SH | pair-level strict accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -38.5 [-49.9, -24.4] | 0.000 | 0.000 | [-53.2, -24.6] | 90 / 20 / 32 |
| Q-SH | pair-level strict accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -27.4 [-37.8, -10.0] | 0.001 | 0.050 | [-43.8, -10.1] | 90 / 20 / 32 |
| Q-SH | pair-level strict accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +6.7 [-2.2, +15.5] | 0.119 | 1.000 | [-1.5, +16.9] | 90 / 20 / 32 |
| Q-SH | pair-level strict accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | +0.7 [-7.8, +10.9] | 0.671 | 1.000 | [-9.4, +11.1] | 90 / 20 / 32 |
| Q-WARM | pair-level strict accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -10.5 [-18.5, -1.6] | 0.015 | 0.524 | [-19.4, -3.1] | 98 / 20 / 38 |
| Q-WARM | pair-level strict accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -26.9 [-36.6, -10.1] | 0.002 | 0.064 | [-41.3, -10.8] | 98 / 20 / 38 |
| Q-WARM | pair-level strict accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -23.1 [-34.0, -7.0] | 0.003 | 0.118 | [-37.9, -6.7] | 98 / 20 / 38 |
| Q-WARM | pair-level strict accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -27.2 [-37.1, -10.3] | 0.001 | 0.049 | [-40.0, -13.0] | 98 / 20 / 38 |
| Q-WARM | pair-level strict accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +0.3 [-6.8, +8.3] | 0.836 | 1.000 | [-6.0, +6.9] | 98 / 20 / 38 |
| Q-WARM | pair-level strict accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | -3.1 [-10.0, +6.4] | 0.699 | 1.000 | [-11.9, +6.1] | 98 / 20 / 38 |

## Rank intervals (joint cluster bootstrap; main headlines only)

- S2-P: material type accuracy (363 units, 23 buildings, 50 walks): qwen36_27b_fp8 1–3, qwen36_35b_a3b_fp8 1–3, minicpmv47_35b_a3b_fp8 1–4, glm46v_flash 3–5, ovis25_9b 4–6, internvl35_14b 5–6, kimivl_a3b_thinking2506_freetext 7–7
- S2-D: balanced accuracy (109 units, 21 buildings, 39 walks): qwen36_35b_a3b_fp8 1–3, qwen36_27b_fp8 1–4, internvl35_14b 1–6, glm46v_flash 2–6, minicpmv47_35b_a3b_fp8 2–6, ovis25_9b 3–7, kimivl_a3b_thinking2506_freetext 6–7
- S2-A: balanced accuracy on the key-agreement subset (1,726 units, 22 buildings, 43 walks): minicpmv47_35b_a3b_fp8 1–2, qwen36_27b_fp8 1–2, qwen36_35b_a3b_fp8 3–3, internvl35_14b 4–5, glm46v_flash 4–5, kimivl_a3b_thinking2506_freetext 6–6, ovis25_9b 7–7
- S2-M: recall material type from own notes (M_note, every round) (381 units, 20 buildings, 36 walks): qwen36_27b_fp8 1–4, glm46v_flash 1–5, minicpmv47_35b_a3b_fp8 1–5, qwen36_35b_a3b_fp8 1–5, ovis25_9b 2–5, internvl35_14b 6–6, kimivl_a3b_thinking2506_freetext 7–7
- Q-GD: both fields right on the diverging items (18 units, 6 buildings, 9 walks): qwen36_27b_fp8 1–4, minicpmv47_35b_a3b_fp8 1–4, qwen36_35b_a3b_fp8 1–4, ovis25_9b 1–4, kimivl_a3b_thinking2506_freetext 5–6, glm46v_flash 5–7, internvl35_14b 6–7
- Q-HS: pair-level strict accuracy (236 units, 23 buildings, 50 walks): qwen36_27b_fp8 1–3, qwen36_35b_a3b_fp8 1–3, minicpmv47_35b_a3b_fp8 1–3, glm46v_flash 4–4, ovis25_9b 5–7, internvl35_14b 5–7, kimivl_a3b_thinking2506_freetext 5–7
- Q-RS: balanced accuracy (207 units, 22 buildings, 42 walks): qwen36_27b_fp8 1–2, qwen36_35b_a3b_fp8 1–3, glm46v_flash 1–5, minicpmv47_35b_a3b_fp8 3–5, internvl35_14b 3–5, ovis25_9b 6–7, kimivl_a3b_thinking2506_freetext 6–7
- Q-ST: balanced accuracy (160 units, 23 buildings, 50 walks): minicpmv47_35b_a3b_fp8 1–3, qwen36_27b_fp8 1–4, qwen36_35b_a3b_fp8 1–4, glm46v_flash 2–4, internvl35_14b 5–7, ovis25_9b 5–7, kimivl_a3b_thinking2506_freetext 5–7
- Q-SH: pair-level strict accuracy (90 units, 20 buildings, 32 walks): qwen36_27b_fp8 1–2, minicpmv47_35b_a3b_fp8 1–4, qwen36_35b_a3b_fp8 1–4, glm46v_flash 1–4, ovis25_9b 5–7, internvl35_14b 5–7, kimivl_a3b_thinking2506_freetext 5–7
- Q-WARM: pair-level strict accuracy (98 units, 20 buildings, 38 walks): minicpmv47_35b_a3b_fp8 1–3, qwen36_27b_fp8 1–3, qwen36_35b_a3b_fp8 1–4, glm46v_flash 3–5, kimivl_a3b_thinking2506_freetext 4–7, internvl35_14b 5–7, ovis25_9b 5–7

## Cut-off (max_tokens) rate per configuration and experiment

| configuration · experiment | rows | cut off |
|---|---|---|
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
| glm46v_flash | Q-PA | 1928 | 0.0 |
| glm46v_flash | Q-HS | 5532 | 0.0 |
| glm46v_flash | Q-ST | 1673 | 0.0 |
| glm46v_flash | Q-RS | 2622 | 0.0 |
| glm46v_flash | Q-WARM | 2376 | 0.0 |
| glm46v_flash | Q-SP | 852 | 0.0 |
| glm46v_flash | Q-SH | 2330 | 0.0 |
| glm46v_flash | Q-ES | 518 | 0.0 |
| glm46v_flash | Q-PO | 933 | 0.0 |
| glm46v_flash | Q-MR | 488 | 0.0 |
| glm46v_flash | Q-DS | 514 | 0.4 |
| glm46v_flash | Q-OS | 489 | 0.0 |
| glm46v_flash | Q-SU | 159 | 0.0 |
| glm46v_flash | Q-GD | 374 | 0.0 |
| glm46v_flash | Q-HOT | 12 | 0.0 |
| internvl35_14b | Q-PA | 1928 | 0.1 |
| internvl35_14b | Q-HS | 5532 | 0.0 |
| internvl35_14b | Q-ST | 1673 | 0.0 |
| internvl35_14b | Q-RS | 2622 | 0.0 |
| internvl35_14b | Q-WARM | 2376 | 0.4 |
| internvl35_14b | Q-SP | 852 | 0.0 |
| internvl35_14b | Q-SH | 2330 | 0.0 |
| internvl35_14b | Q-ES | 518 | 0.0 |
| internvl35_14b | Q-PO | 933 | 0.0 |
| internvl35_14b | Q-MR | 488 | 0.0 |
| internvl35_14b | Q-DS | 514 | 0.0 |
| internvl35_14b | Q-OS | 489 | 0.2 |
| internvl35_14b | Q-SU | 159 | 0.0 |
| internvl35_14b | Q-GD | 374 | 0.0 |
| internvl35_14b | Q-HOT | 12 | 0.0 |
| kimivl_a3b_thinking2506_freetext | Q-PA | 1808 | 0.3 |
| kimivl_a3b_thinking2506_freetext | Q-HS | 5208 | 1.3 |
| kimivl_a3b_thinking2506_freetext | Q-ST | 1580 | 1.7 |
| kimivl_a3b_thinking2506_freetext | Q-RS | 2442 | 0.1 |
| kimivl_a3b_thinking2506_freetext | Q-WARM | 2232 | 2.1 |
| kimivl_a3b_thinking2506_freetext | Q-SP | 798 | 0.4 |
| kimivl_a3b_thinking2506_freetext | Q-SH | 2180 | 2.2 |
| kimivl_a3b_thinking2506_freetext | Q-ES | 488 | 0.6 |
| kimivl_a3b_thinking2506_freetext | Q-PO | 894 | 1.8 |
| kimivl_a3b_thinking2506_freetext | Q-MR | 458 | 2.6 |
| kimivl_a3b_thinking2506_freetext | Q-DS | 484 | 0.6 |
| kimivl_a3b_thinking2506_freetext | Q-OS | 462 | 1.9 |
| kimivl_a3b_thinking2506_freetext | Q-SU | 150 | 2.0 |
| kimivl_a3b_thinking2506_freetext | Q-GD | 362 | 1.4 |
| kimivl_a3b_thinking2506_freetext | Q-HOT | 12 | 0.0 |
| minicpmv47_35b_a3b_fp8 | Q-PA | 1928 | 0.3 |
| minicpmv47_35b_a3b_fp8 | Q-HS | 5532 | 0.8 |
| minicpmv47_35b_a3b_fp8 | Q-ST | 1673 | 0.2 |
| minicpmv47_35b_a3b_fp8 | Q-RS | 2622 | 0.1 |
| minicpmv47_35b_a3b_fp8 | Q-WARM | 2376 | 0.7 |
| minicpmv47_35b_a3b_fp8 | Q-SP | 852 | 0.0 |
| minicpmv47_35b_a3b_fp8 | Q-SH | 2330 | 0.2 |
| minicpmv47_35b_a3b_fp8 | Q-ES | 518 | 0.4 |
| minicpmv47_35b_a3b_fp8 | Q-PO | 933 | 0.4 |
| minicpmv47_35b_a3b_fp8 | Q-MR | 488 | 0.0 |
| minicpmv47_35b_a3b_fp8 | Q-DS | 514 | 0.0 |
| minicpmv47_35b_a3b_fp8 | Q-OS | 489 | 0.0 |
| minicpmv47_35b_a3b_fp8 | Q-SU | 159 | 0.6 |
| minicpmv47_35b_a3b_fp8 | Q-GD | 374 | 0.8 |
| minicpmv47_35b_a3b_fp8 | Q-HOT | 12 | 0.0 |
| ovis25_9b | Q-PA | 1928 | 0.0 |
| ovis25_9b | Q-HS | 5532 | 0.0 |
| ovis25_9b | Q-ST | 1673 | 0.0 |
| ovis25_9b | Q-RS | 2622 | 0.0 |
| ovis25_9b | Q-WARM | 2376 | 0.0 |
| ovis25_9b | Q-SP | 852 | 0.0 |
| ovis25_9b | Q-SH | 2330 | 0.0 |
| ovis25_9b | Q-ES | 518 | 0.0 |
| ovis25_9b | Q-PO | 933 | 2.4 |
| ovis25_9b | Q-MR | 488 | 0.0 |
| ovis25_9b | Q-DS | 514 | 0.6 |
| ovis25_9b | Q-OS | 489 | 0.0 |
| ovis25_9b | Q-SU | 159 | 0.6 |
| ovis25_9b | Q-GD | 374 | 0.0 |
| ovis25_9b | Q-HOT | 12 | 0.0 |
| qwen36_27b_fp8 | Q-PA | 1928 | 0.2 |
| qwen36_27b_fp8 | Q-HS | 5532 | 0.0 |
| qwen36_27b_fp8 | Q-ST | 1673 | 0.0 |
| qwen36_27b_fp8 | Q-RS | 2622 | 0.0 |
| qwen36_27b_fp8 | Q-WARM | 2376 | 0.4 |
| qwen36_27b_fp8 | Q-SP | 852 | 0.0 |
| qwen36_27b_fp8 | Q-SH | 2330 | 0.0 |
| qwen36_27b_fp8 | Q-ES | 518 | 0.4 |
| qwen36_27b_fp8 | Q-PO | 933 | 0.0 |
| qwen36_27b_fp8 | Q-MR | 488 | 0.0 |
| qwen36_27b_fp8 | Q-DS | 514 | 0.0 |
| qwen36_27b_fp8 | Q-OS | 489 | 0.6 |
| qwen36_27b_fp8 | Q-SU | 159 | 0.0 |
| qwen36_27b_fp8 | Q-GD | 374 | 0.8 |
| qwen36_27b_fp8 | Q-HOT | 12 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-PA | 1928 | 0.8 |
| qwen36_35b_a3b_fp8 | Q-HS | 5532 | 0.5 |
| qwen36_35b_a3b_fp8 | Q-ST | 1673 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-RS | 2622 | 0.2 |
| qwen36_35b_a3b_fp8 | Q-WARM | 2376 | 0.8 |
| qwen36_35b_a3b_fp8 | Q-SP | 852 | 0.2 |
| qwen36_35b_a3b_fp8 | Q-SH | 2330 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-ES | 518 | 0.2 |
| qwen36_35b_a3b_fp8 | Q-PO | 933 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-MR | 488 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-DS | 514 | 0.2 |
| qwen36_35b_a3b_fp8 | Q-OS | 489 | 0.4 |
| qwen36_35b_a3b_fp8 | Q-SU | 159 | 0.0 |
| qwen36_35b_a3b_fp8 | Q-GD | 374 | 2.1 |
| qwen36_35b_a3b_fp8 | Q-HOT | 12 | 0.0 |

Everything else (subsets, keys, linked analyses, robustness, TsT audit, memory ladder and note audit) is in scores.json.

## Human-parity splits (exploratory)

Exploratory sensitivity rows from the human-parity audit: scoring only, no rerun; like-for-like subsets of what the annotator had. Not in the Holm list, the rank intervals, the comparisons or the BH list; every number above this section is unchanged by them.


### S2-A: by projected dot across the crossing

Dot across = the site drew the marker's projected dot in a frame on the other side of the crossing (they saw it there; the model sees the marker only on its own side).

| configuration | agreement bal., dot across | agreement bal., no dot across | annotator bal., dot across | annotator bal., no dot across |
|---|---|---|---|---|
| glm46v_flash | 57.5 [46.9, 66.6] | 60.0 [50.9, 67.3]† | 56.3 [47.4, 64.2] | 58.7 [50.8, 64.9] |
| internvl35_14b | 62.3 [52.8, 70.8] | 60.3 [51.9, 64.5]† | 61.7 [53.5, 67.9] | 61.1 [53.7, 64.6]† |
| kimivl_a3b_thinking2506_freetext | 54.4 [44.3, 61.6] | 48.3 [41.4, 52.8] | 53.4 [45.6, 59.5] | 50.9 [44.2, 55.3]† |
| minicpmv47_35b_a3b_fp8 | 88.5 [80.2, 93.4] | 85.7 [79.1, 90.9] | 80.2 [73.4, 84.7]† | 76.3 [71.7, 82.9]† |
| ovis25_9b | 37.7 [30.3, 45.7] | 36.9 [31.0, 43.6] | 40.7 [34.6, 46.7] | 40.2 [34.8, 44.9] |
| qwen36_27b_fp8 | 85.2 [78.5, 91.1] | 83.3 [75.2, 88.5]† | 76.7 [71.0, 82.5] | 73.1 [68.4, 79.3] |
| qwen36_35b_a3b_fp8 | 72.8 [65.1, 81.0] | 71.2 [64.1, 78.5] | 67.3 [60.5, 73.4] | 62.3 [56.7, 68.9] |

Counts (units / buildings / walks): agreement bal., dot across: 497 / 19 / 33 · agreement bal., no dot across: 1,229 / 22 / 43 · annotator bal., dot across: 775 / 21 / 35 · annotator bal., no dot across: 1,927 / 22 / 43

Majority baseline on the same cells (key only): agreement bal., dot across: not_hit 50.0 · agreement bal., no dot across: not_hit 50.0 · annotator bal., dot across: not_hit 50.0 · annotator bal., no dot across: not_hit 50.0

### S2-A: agreement subset without their 2026-11-15 recheck changes

Changed = cells whose answer they changed in the recheck (their recheck answers are the key); rechecked = every cell they were asked to recheck.

| configuration | agreement bal. | without changed cells | changed cells only (acc) | without any rechecked cell |
|---|---|---|---|---|
| glm46v_flash | 59.2 [50.8, 65.5]† | 59.2 [50.6, 65.5]† | 55.3 [35.5, 70.8] | 59.4 [50.9, 65.6]† |
| internvl35_14b | 60.8 [53.8, 64.9] | 61.4 [54.4, 65.4] | 41.2 [21.9, 63.0] | 61.6 [54.5, 65.7]† |
| kimivl_a3b_thinking2506_freetext | 49.9 [43.1, 53.7] | 50.4 [43.7, 54.3] | 27.2 [15.2, 47.2]† | 50.5 [43.6, 54.4] |
| minicpmv47_35b_a3b_fp8 | 86.4 [82.1, 91.5] | 86.7 [82.3, 91.9] | 77.2 [49.7, 88.0] | 87.3 [83.2, 92.5] |
| ovis25_9b | 37.1 [31.8, 42.7] | 37.6 [32.2, 43.5] | 18.4 [9.5, 38.3]† | 37.6 [32.2, 43.6] |
| qwen36_27b_fp8 | 83.9 [77.8, 89.1] | 83.8 [77.5, 89.0] | 88.6 [68.0, 96.8]† | 84.1 [78.0, 89.3] |
| qwen36_35b_a3b_fp8 | 71.7 [66.2, 78.7] | 71.8 [66.4, 79.2] | 66.7 [47.7, 80.1]† | 72.0 [66.7, 79.3] |

Counts (units / buildings / walks): agreement bal.: 1,726 / 22 / 43 · without changed cells: 1,688 / 22 / 43 · changed cells only (acc): 38 / 9 / 14 · without any rechecked cell: 1,673 / 22 / 43

Majority baseline on the same cells (key only): agreement bal.: not_hit 50.0 · without changed cells: not_hit 50.0 · changed cells only (acc): not_hit 60.5 · without any rechecked cell: not_hit 50.0

### S2-P: by projected dot across the crossing

As S2-A.

| configuration | type, dot across | type, no dot across | entry, dot across | entry, no dot across |
|---|---|---|---|---|
| glm46v_flash | 66.3 [54.7, 74.9] | 69.5 [62.7, 75.5] | 50.0 [39.8, 60.8] | 46.7 [38.0, 53.6] |
| internvl35_14b | 51.0 [39.5, 61.7] | 60.2 [51.9, 66.3] | 42.3 [32.1, 53.6] | 45.2 [34.7, 52.1] |
| kimivl_a3b_thinking2506_freetext | 36.5 [26.4, 48.1] | 40.5 [34.0, 49.3] | 27.9 [19.6, 39.1] | 27.4 [20.6, 35.0] |
| minicpmv47_35b_a3b_fp8 | 70.2 [55.8, 79.4] | 77.2 [70.1, 82.1] | 46.2 [35.3, 58.2] | 49.0 [39.7, 56.6] |
| ovis25_9b | 54.8 [44.3, 65.6] | 63.7 [56.2, 70.0] | 43.3 [33.0, 55.2] | 47.1 [36.8, 53.8] |
| qwen36_27b_fp8 | 74.0 [60.1, 82.9] | 80.3 [73.9, 85.1] | 51.0 [38.4, 62.4] | 48.3 [40.1, 55.5] |
| qwen36_35b_a3b_fp8 | 75.0 [64.0, 83.5] | 79.9 [71.2, 84.2] | 51.0 [39.9, 62.6] | 48.3 [39.0, 55.1] |

Counts (units / buildings / walks): type, dot across, entry, dot across: 104 / 21 / 39 · type, no dot across, entry, no dot across: 259 / 23 / 50

Majority baseline on the same cells (key only): type, dot across: plaster_gypsum 31.7 · type, no dot across: plaster_gypsum 39.4 · entry, dot across: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 30.8 · entry, no dot across: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 38.6

### S2-P: by key source

Their entry = the key is an entry they chose (incl. a substrate they named under paint); paint rule = a painted wall or ceiling with the substrate unseen, keyed by the gypsum / plaster union.

| configuration | type, their entry | type, paint rule | entry, their entry | entry, paint rule | middle, their entry | middle, paint rule |
|---|---|---|---|---|---|---|
| glm46v_flash | 58.0 [50.5, 65.2] | 87.1 [78.6, 92.2] | 25.1 [19.7, 33.6] | 87.1 [78.6, 92.2] | 26.0 [20.3, 34.4] | 87.1 [78.6, 92.2] |
| internvl35_14b | 37.7 [30.4, 46.2] | 92.4 [75.1, 94.5]† | 16.9 [12.5, 25.0] | 92.4 [75.1, 94.5]† | 17.3 [12.8, 25.1] | 92.4 [75.1, 94.5]† |
| kimivl_a3b_thinking2506_freetext | 39.8 [33.3, 48.0] | 38.6 [28.4, 47.9] | 21.2 [16.1, 29.5] | 38.6 [28.4, 47.9] | 22.1 [16.8, 30.3] | 38.6 [28.4, 47.9] |
| minicpmv47_35b_a3b_fp8 | 66.7 [58.6, 72.6] | 90.2 [77.8, 94.0]† | 26.0 [20.6, 33.0] | 87.1 [76.4, 92.3] | 26.4 [20.9, 33.4] | 87.1 [76.4, 92.3] |
| ovis25_9b | 46.3 [38.7, 54.1] | 87.1 [75.0, 91.3] | 22.9 [17.3, 30.3] | 86.4 [74.9, 90.9] | 23.8 [17.9, 31.1] | 86.4 [74.9, 90.9] |
| qwen36_27b_fp8 | 76.2 [68.6, 81.4] | 82.6 [68.4, 87.8] | 35.1 [28.9, 42.3] | 73.5 [62.1, 81.5] | 35.1 [28.9, 42.3] | 73.5 [62.1, 81.5] |
| qwen36_35b_a3b_fp8 | 72.7 [64.5, 78.7] | 88.6 [69.7, 91.3]† | 32.0 [25.5, 39.8] | 78.8 [67.3, 84.8] | 32.0 [25.5, 39.8] | 78.8 [67.3, 84.8] |

Counts (units / buildings / walks): type, their entry, entry, their entry, middle, their entry: 231 / 23 / 50 · type, paint rule, entry, paint rule, middle, paint rule: 132 / 22 / 49

Majority baseline on the same cells (key only): type, their entry: wood_bamboo 30.7 · type, paint rule: plaster_gypsum 100.0 · entry, their entry: engineered_wood 18.2 · entry, paint rule: gypsum_board|gypsum_plaster_juss|lime_surkhi_plaster|plaster_cement|plaster_lime|tadelakt 100.0 · middle, their entry: engineered_wood 18.2 · middle, paint rule: gypsum_or_plaster 100.0

### S2-B: channels without the d1 FULLY OPEN sunlight / rain cells

From-above FULLY OPEN sunlight and rain follow a labelling convention (their labels: sunlight passes in every walk whatever the cover, rain in 2 of 48); air and visible_light unchanged.

| configuration | rain bal. | rain bal., without d1 open | rain, d1 open only | sunlight bal. | sunlight bal., without d1 open | sunlight, d1 open only | air bal. | visible_light bal. |
|---|---|---|---|---|---|---|---|---|
| glm46v_flash | 82.8 [69.8, 88.0]† | 94.9 [80.8, 97.5]† | 24.6 [14.0, 40.2] | 75.6 [45.5, 79.7]† | 68.1 [37.9, 72.9]† | 94.4 [80.8, 97.9]† | 96.7 [86.3, 98.2]† | 71.2 [43.4, 80.7] |
| internvl35_14b | 76.7 [63.1, 84.7] | 82.2 [67.9, 88.7]† | 61.1 [44.2, 73.8] | 63.8 [36.6, 75.2]† | 56.8 [29.5, 69.1]† | 89.7 [74.1, 94.7]† | 86.7 [75.1, 90.6]† | 64.1 [44.4, 82.4] |
| kimivl_a3b_thinking2506_freetext | 55.5 [44.7, 66.8]† | 63.8 [53.5, 73.0]† | 38.9 [25.1, 54.3] | 63.1 [33.1, 69.4]† | 55.6 [26.3, 61.9]† | 74.6 [59.4, 86.1] | 83.7 [72.8, 88.6]† | 60.6 [32.7, 69.7]† |
| minicpmv47_35b_a3b_fp8 | 84.2 [71.9, 88.4]† | 97.2 [84.1, 98.5]† | 19.0 [10.5, 34.8]† | 82.8 [53.4, 89.9]† | 81.5 [51.2, 89.1]† | 84.1 [68.5, 91.6]† | 99.0 [88.0, 99.5]† | 80.8 [56.1, 92.8] |
| ovis25_9b | 51.8 [40.4, 63.9] | 62.9 [51.0, 73.7] | 19.0 [10.6, 35.2] | 57.0 [29.3, 67.3]† | 49.7 [22.7, 60.8]† | 72.2 [56.2, 83.4] | 76.5 [65.6, 83.9]† | 55.2 [30.0, 68.3] |
| qwen36_27b_fp8 | 95.2 [83.4, 97.7]† | 97.8 [84.7, 98.9]† | 90.5 [75.1, 95.5]† | 67.1 [38.8, 77.3] | 75.0 [46.0, 85.2] | 5.6 [2.6, 20.8]† | 95.5 [85.2, 97.4]† | 79.2 [55.5, 92.9] |
| qwen36_35b_a3b_fp8 | 93.6 [82.3, 96.9]† | 96.4 [83.8, 98.2]† | 88.1 [72.5, 94.1] | 67.8 [39.6, 78.1] | 76.1 [47.2, 86.3] | 4.8 [2.4, 20.0]† | 97.0 [87.2, 98.5]† | 76.4 [54.3, 92.7] |

Counts (units / buildings / walks): rain bal., sunlight bal., air bal., visible_light bal.: 168 / 22 / 42 · rain bal., without d1 open, sunlight bal., without d1 open: 126 / 22 / 42 · rain, d1 open only, sunlight, d1 open only: 42 / 22 / 42

Majority baseline on the same cells (key only): rain bal.: False 50.0 · rain bal., without d1 open: False 50.0 · rain, d1 open only: False 95.2 · sunlight bal.: True 50.0 · sunlight bal., without d1 open: True 50.0 · sunlight, d1 open only: True 100.0 · air bal.: True 50.0 · visible_light bal.: True 50.0

### Q-PA: channels without the d1 FULLY OPEN cells

As S2-B (Q-PA asks rain only from above, FULLY OPEN).

| configuration | rain bal. | rain bal., without d1 open | rain, d1 open only | sunlight bal. | sunlight bal., without d1 open | visible_light bal. |
|---|---|---|---|---|---|---|
| glm46v_flash | 74.8 [58.2, 84.8]† | 60.3 [39.7, 86.5] | 65.9 [49.3, 78.5] | 53.2 [21.6, 62.4]† | 53.2 [21.6, 62.4]† | 53.4 [25.8, 58.6]† |
| internvl35_14b | 49.6 [42.0, 56.9]† | 49.1 [42.0, 79.6]† | 5.6 [2.4, 20.7]† | 50.0 [20.1, 57.3]† | 50.0 [20.1, 57.3]† | 40.8 [17.0, 56.4] |
| kimivl_a3b_thinking2506_freetext | 61.4 [44.9, 73.7] | 69.2 [36.9, 87.9] | 50.8 [34.6, 64.8] | 48.7 [17.5, 62.0]† | 48.7 [17.5, 62.0]† | 53.0 [24.2, 62.7]† |
| minicpmv47_35b_a3b_fp8 | 53.5 [44.5, 61.7]† | 50.0 [43.9, 80.1]† | 11.9 [6.4, 28.6]† | 75.6 [36.9, 86.4]† | 75.6 [36.9, 86.4]† | 81.4 [53.2, 93.7] |
| ovis25_9b | 50.2 [39.3, 60.4]† | 51.7 [39.2, 82.6]† | 11.9 [6.3, 28.0]† | 54.8 [22.4, 64.3]† | 54.8 [22.4, 64.3]† | 51.7 [23.2, 59.4]† |
| qwen36_27b_fp8 | 89.8 [74.7, 94.9]† | 50.0 [43.9, 80.1]† | 86.5 [71.0, 93.1]† | 81.7 [48.7, 95.8] | 81.7 [48.7, 95.8] | 84.4 [57.0, 96.3] |
| qwen36_35b_a3b_fp8 | 91.0 [75.7, 95.7]† | 50.0 [43.9, 80.1]† | 88.9 [73.1, 94.3]† | 85.7 [50.1, 96.0]† | 85.7 [50.1, 96.0]† | 87.0 [59.0, 96.6] |

Counts (units / buildings / walks): rain bal., visible_light bal.: 84 / 22 / 42 · rain bal., without d1 open, rain, d1 open only: 42 / 22 / 42 · sunlight bal., sunlight bal., without d1 open: 34 / 19 / 34

Majority baseline on the same cells (key only): rain bal.: no 50.0 · rain bal., without d1 open: yes 50.0 · rain, d1 open only: no 95.2 · sunlight bal.: yes 50.0 · sunlight bal., without d1 open: yes 50.0 · visible_light bal.: yes 50.0

### S2-V

S2-V is not comparable to the annotator: they saw the projected dot in 119 of their 137 visible frames (all walks; 107 of 124 on this split); Q-RS is the parity measure.

