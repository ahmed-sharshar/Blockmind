# BLOCKMIND final scores

Split: **test** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 and agreement in scores.json).


## S1-A

| configuration | material | material bal. | acc answered | coverage | lam.+plastic | original key | eyes-off | reflectance bal. | reflective recall |
|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 83.9 [80.0, 85.7] | 56.9 [44.7, 76.2]† | 84.1 [80.1, 85.8] | 99.8 | 83.9 [80.0, 85.7] | 83.7 [80.0, 85.7] | 86.1 [81.2, 88.7] | 83.7 [79.6, 86.5] | 79.7 [74.1, 83.5] |
| claude-sonnet-5-5 | 83.9 [80.0, 85.8] | 54.4 [43.0, 73.6]† | 84.1 [80.1, 85.9] | 99.8 | 83.9 [80.0, 85.8] | 83.3 [79.7, 85.5] | 85.1 [80.7, 87.7] | 81.1 [76.8, 84.2] | 70.6 [64.5, 75.5] |
| gemini-4-hydrogen | 83.6 [80.5, 85.5] | 56.7 [44.1, 75.8]† | 84.8 [81.5, 86.5] | 98.7 | 83.6 [80.5, 85.5] | 83.2 [80.2, 85.3] | 84.9 [81.3, 87.5] | 76.5 [72.1, 79.8] | 61.7 [55.2, 66.9] |
| gemini-4-neon | 84.8 [81.2, 86.5] | 57.3 [45.1, 76.4]† | 85.4 [81.7, 87.0] | 99.3 | 84.8 [81.2, 86.5] | 84.5 [81.1, 86.3] | 86.2 [82.6, 88.7] | 78.2 [74.0, 81.5] | 66.4 [60.3, 71.5] |
| glm46v_flash | 76.0 [72.4, 78.0] | 48.2 [36.3, 68.0]† | 76.0 [72.4, 78.0] | 99.9 | 76.0 [72.4, 78.0] | 74.3 [71.3, 76.9] | 75.6 [71.4, 78.8] | 71.1 [66.8, 74.3] | 45.3 [38.3, 50.9] |
| glm46v_flash_think | 79.3 [75.9, 81.5] | 50.5 [38.9, 71.0]† | 79.5 [76.1, 81.7] | 99.8 | 79.3 [75.9, 81.5] | 78.2 [75.1, 80.8] | 79.1 [74.8, 82.2] | 73.3 [68.7, 76.3] | 51.1 [43.8, 56.2] |
| gpt-6.2-astra | 85.5 [82.2, 87.3] | 58.2 [46.2, 77.2]† | 85.8 [82.4, 87.5] | 99.7 | 85.5 [82.2, 87.3] | 85.5 [82.2, 87.4] | 86.9 [83.1, 89.4] | 83.8 [80.2, 86.6] | 74.7 [69.3, 79.0] |
| gpt-6.2-sol | 84.8 [81.3, 86.8] | 59.5 [45.9, 77.8]† | 85.1 [81.6, 87.0] | 99.6 | 84.8 [81.3, 86.8] | 84.6 [81.2, 86.7] | 85.5 [81.8, 88.1] | 80.8 [76.3, 83.9] | 69.7 [63.1, 74.5] |
| gpt-6.3-astra | 84.7 [81.3, 86.7] | 57.4 [45.3, 76.6]† | 85.2 [81.7, 87.0] | 99.4 | 84.7 [81.3, 86.7] | 84.4 [81.1, 86.5] | 85.8 [81.8, 88.6] | 81.7 [78.0, 84.7] | 70.3 [64.8, 75.1] |
| internvl35_14b | 69.1 [65.6, 72.1] | 40.3 [31.2, 61.9]† | 69.4 [66.0, 72.4] | 99.4 | 69.2 [65.7, 72.2] | 67.0 [63.9, 70.8] | 68.9 [64.3, 72.9] | 60.7 [57.1, 63.7] | 23.1 [17.7, 28.6] |
| internvl35_14b_think | 73.0 [69.8, 76.0] | 43.2 [33.3, 64.8]† | 73.6 [70.5, 76.5] | 99.1 | 73.0 [69.8, 76.0] | 71.2 [68.1, 74.9] | 73.1 [68.6, 76.9] | 62.9 [59.3, 66.0] | 28.6 [23.2, 34.2] |
| kimivl_a3b_instruct_freetext | 53.3 [50.1, 56.8] | 29.2 [22.5, 50.4]† | 53.3 [50.1, 56.8] | 100.0 | 53.3 [50.1, 56.8] | 53.0 [49.9, 56.8] | 53.5 [49.4, 58.3] | 65.5 [58.9, 69.2]† | 48.3 [39.7, 53.3] |
| kimivl_a3b_thinking2506_freetext | 61.4 [58.1, 64.2] | 34.8 [26.1, 56.0]† | 61.5 [58.3, 64.4] | 99.8 | 61.4 [58.2, 64.3] | 60.2 [57.2, 63.5] | 62.8 [59.0, 67.5] | 69.7 [64.9, 73.5] | 59.4 [53.2, 64.8] |
| llavaov15_8b | 51.6 [48.5, 54.5] | 23.1 [16.0, 43.9]† | 51.6 [48.6, 54.5] | 99.9 | 51.6 [48.5, 54.5] | 49.1 [46.6, 52.6] | 52.0 [48.0, 57.1] | 59.1 [54.4, 62.1] | 24.7 [18.8, 29.3] |
| minicpmv47_35b_a3b_fp8 | 76.7 [72.7, 78.6] | 50.5 [38.1, 70.8]† | 76.9 [73.1, 78.8] | 99.7 | 76.7 [72.7, 78.6] | 75.4 [71.8, 77.8] | 76.5 [72.4, 79.6] | 77.6 [73.0, 81.5] | 62.2 [55.2, 68.7] |
| minicpmv47_35b_a3b_fp8_think | 78.0 [74.2, 79.8] | 52.2 [40.0, 72.1]† | 78.2 [74.5, 80.0] | 99.7 | 78.0 [74.2, 79.8] | 76.8 [73.4, 79.0] | 79.3 [75.1, 82.1] | 77.9 [73.1, 81.6] | 64.7 [57.5, 70.5] |
| molmo2_8b | 62.8 [59.0, 65.3] | 38.7 [28.9, 58.7]† | 62.8 [59.0, 65.3] | 100.0 | 62.9 [59.0, 65.4] | 60.4 [57.0, 63.6] | 65.5 [60.6, 69.3] | 73.8 [68.1, 77.3] | 63.1 [54.5, 67.1] |
| ovis25_9b | 71.5 [68.3, 74.1] | 39.6 [29.7, 60.7]† | 71.5 [68.3, 74.1] | 100.0 | 71.5 [68.3, 74.1] | 69.6 [66.7, 72.9] | 70.8 [66.4, 74.3] | 71.5 [66.2, 74.6] | 48.1 [39.5, 53.0] |
| ovis25_9b_think | 77.6 [74.4, 79.8] | 49.2 [37.9, 69.7]† | 77.7 [74.5, 79.9] | 99.9 | 77.6 [74.4, 79.8] | 76.4 [73.4, 78.9] | 78.6 [74.1, 81.5] | 77.7 [73.3, 80.9] | 62.5 [55.7, 67.5] |
| qwen36_27b_fp8 | 82.1 [78.0, 84.4] | 52.8 [40.5, 72.9]† | 82.2 [78.2, 84.5] | 99.9 | 82.1 [78.0, 84.4] | 81.2 [77.4, 83.9] | 83.2 [79.0, 85.9] | 71.9 [67.4, 75.8] | 51.4 [44.7, 57.8] |
| qwen36_27b_fp8_think | 80.0 [76.7, 82.1] | 52.4 [41.1, 73.0]† | 80.4 [77.2, 82.5] | 99.4 | 80.0 [76.9, 82.2] | 79.4 [76.2, 81.8] | 80.9 [76.3, 83.8] | 78.0 [73.8, 81.6] | 66.4 [60.4, 71.8] |
| qwen36_35b_a3b_fp8 | 80.4 [77.4, 82.4] | 52.5 [40.7, 72.7]† | 80.4 [77.4, 82.4] | 100.0 | 80.4 [77.4, 82.4] | 79.3 [76.4, 81.6] | 80.4 [76.6, 83.2] | 80.6 [75.4, 83.4] | 66.9 [58.5, 71.6] |
| qwen36_35b_a3b_fp8_think | 80.7 [77.5, 82.6] | 53.2 [42.0, 73.1]† | 81.0 [77.8, 82.9] | 99.6 | 80.7 [77.5, 82.6] | 79.9 [76.9, 82.1] | 81.7 [77.8, 84.3] | 81.1 [77.0, 84.3] | 70.8 [64.9, 75.9] |

Counts (units / buildings): material, material bal., acc answered, coverage, lam.+plastic: 1,748 / 84 · original key: 1,612 / 84 · eyes-off: 733 / 68 · reflectance bal.: 1,787 / 84 · reflective recall: 360 / 79

Baselines on the same cells (key only): material: majority (plaster or drywall) 38.9, balanced 7.7; frequency guessing 22.4, balanced 7.7 · reflectance: majority (non_reflective) 79.9, balanced 50.0; frequency guessing 67.8, balanced 50.0

## S1-A2

| configuration | material | material bal. | acc answered | coverage | lam.+plastic | original key | eyes-off | reflectance bal. | reflective recall |
|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 83.2 [74.9, 88.0] | 77.6 [43.5, 90.7]† | 83.6 [75.0, 88.4] | 99.5 | 83.2 [74.9, 88.0] | 78.7 [69.0, 86.2] | 73.3 [47.0, 90.7] | 88.6 [74.9, 93.8]† | 90.0 [70.0, 95.9] |
| claude-sonnet-5-5 | 84.7 [76.4, 90.1] | 79.5 [44.6, 91.8]† | 85.1 [76.7, 90.3] | 99.5 | 84.7 [76.4, 90.1] | 79.5 [70.1, 87.3] | 73.3 [47.0, 90.7] | 85.5 [70.9, 92.0] | 80.0 [60.2, 89.9] |
| gemini-4-hydrogen | 85.1 [78.5, 89.9] | 80.2 [46.2, 93.3]† | 87.3 [80.6, 91.5] | 97.5 | 85.1 [78.5, 89.9] | 80.3 [71.9, 87.9] | 80.0 [53.3, 94.6] | 78.5 [65.1, 88.0] | 66.7 [48.1, 82.0] |
| gemini-4-neon | 88.6 [80.6, 92.7] | 82.2 [48.2, 93.5]† | 89.9 [80.6, 93.9] | 98.5 | 88.6 [80.6, 92.7] | 84.3 [74.6, 90.5] | 80.0 [53.3, 94.6] | 79.7 [65.6, 88.7] | 70.0 [51.4, 84.4] |
| glm46v_flash | 76.7 [69.4, 83.0] | 62.6 [36.0, 85.1]† | 76.7 [69.4, 83.0] | 100.0 | 76.7 [69.4, 83.0] | 65.4 [56.8, 76.0] | 66.7 [41.6, 86.3] | 75.7 [60.8, 85.6] | 56.7 [38.8, 75.0] |
| glm46v_flash_think | 78.2 [70.3, 85.0] | 64.4 [37.2, 85.0]† | 78.2 [70.3, 85.0] | 100.0 | 78.2 [70.3, 85.0] | 67.7 [59.3, 79.6] | 80.0 [52.5, 92.4] | 74.3 [61.1, 85.1] | 56.7 [39.0, 75.5] |
| gpt-6.2-astra | 85.6 [78.2, 90.3] | 76.7 [45.9, 91.2]† | 86.1 [78.4, 90.7] | 99.5 | 85.6 [78.2, 90.3] | 81.1 [72.2, 87.8] | 73.3 [47.0, 90.7] | 81.3 [68.3, 90.2] | 73.3 [55.0, 87.2] |
| gpt-6.2-sol | 86.6 [78.6, 91.8] | 82.2 [46.9, 93.3]† | 87.1 [78.5, 92.4] | 99.5 | 86.6 [78.6, 91.8] | 81.9 [72.7, 90.1] | 86.7 [58.9, 95.7] | 81.9 [68.6, 90.5] | 73.3 [55.0, 87.2] |
| gpt-6.3-astra | 86.6 [79.7, 90.9] | 75.8 [45.5, 90.8]† | 87.1 [80.1, 91.2] | 99.5 | 86.6 [79.7, 90.9] | 81.1 [72.1, 87.6] | 73.3 [47.0, 90.7] | 80.2 [66.3, 89.3] | 70.0 [51.7, 84.5] |
| internvl35_14b | 59.4 [50.6, 66.6] | 37.5 [21.7, 70.5]† | 60.0 [51.0, 67.3] | 99.0 | 59.4 [50.6, 66.6] | 36.2 [27.4, 48.6] | 60.0 [34.6, 84.0] | 56.1 [46.9, 68.6] | 13.3 [5.6, 38.2] |
| internvl35_14b_think | 67.3 [58.8, 74.6] | 43.9 [27.5, 76.3]† | 67.3 [58.8, 74.6] | 100.0 | 67.3 [58.8, 74.6] | 52.0 [42.9, 64.8] | 60.0 [35.3, 81.5] | 57.0 [48.2, 68.3] | 16.7 [7.3, 38.4] |
| kimivl_a3b_instruct_freetext | 55.9 [48.2, 64.7] | 42.7 [25.9, 72.6]† | 55.9 [48.2, 64.7] | 100.0 | 55.9 [48.2, 64.7] | 50.4 [41.7, 62.5] | 80.0 [53.3, 94.6] | 73.4 [57.7, 86.5] | 63.3 [47.5, 84.5] |
| kimivl_a3b_thinking2506_freetext | 60.4 [50.2, 68.0] | 47.6 [24.3, 76.1]† | 62.2 [52.5, 69.5] | 97.0 | 60.4 [50.2, 68.0] | 45.7 [36.7, 57.2] | 73.3 [44.8, 90.4] | 66.0 [52.4, 79.3] | 50.0 [32.9, 72.3] |
| llavaov15_8b | 53.0 [44.7, 60.8] | 29.2 [16.0, 65.2]† | 53.0 [44.7, 60.8] | 100.0 | 53.0 [44.7, 60.8] | 31.5 [24.7, 46.4] | 40.0 [21.4, 69.8] | 59.9 [48.6, 72.0] | 26.7 [15.3, 48.5] |
| minicpmv47_35b_a3b_fp8 | 73.8 [66.2, 80.5] | 63.4 [34.4, 82.8]† | 73.8 [66.2, 80.5] | 100.0 | 73.8 [66.2, 80.5] | 59.8 [51.1, 71.6] | 80.0 [52.5, 92.4] | 78.5 [65.4, 89.4] | 66.7 [49.2, 85.3] |
| minicpmv47_35b_a3b_fp8_think | 76.2 [68.3, 81.8] | 56.3 [35.6, 83.7]† | 76.6 [68.6, 82.1] | 99.5 | 76.2 [68.3, 81.8] | 65.4 [56.2, 74.1] | 86.7 [60.5, 97.8] | 79.4 [65.2, 89.0] | 70.0 [51.9, 86.0] |
| molmo2_8b | 57.9 [47.8, 67.5] | 52.0 [25.2, 75.6]† | 57.9 [47.8, 67.5] | 100.0 | 57.9 [47.8, 67.5] | 40.9 [31.5, 54.8] | 66.7 [40.3, 86.1] | 73.9 [57.4, 83.3] | 73.3 [49.9, 86.3] |
| ovis25_9b | 70.8 [62.3, 77.1] | 61.1 [32.6, 82.0]† | 70.8 [62.3, 77.1] | 100.0 | 70.8 [62.3, 77.1] | 55.9 [46.7, 66.4] | 80.0 [52.5, 92.4] | 84.3 [67.4, 91.2] | 76.7 [54.9, 88.0] |
| ovis25_9b_think | 74.3 [66.5, 80.7] | 69.6 [36.9, 85.2]† | 74.3 [66.5, 80.7] | 100.0 | 74.3 [66.5, 80.7] | 62.2 [53.6, 73.2] | 80.0 [52.5, 92.4] | 82.7 [68.1, 91.3] | 76.7 [57.2, 89.7] |
| qwen36_27b_fp8 | 81.7 [74.3, 86.7] | 70.1 [40.8, 87.3]† | 81.7 [74.3, 86.7] | 100.0 | 81.7 [74.3, 86.7] | 73.2 [64.2, 81.4] | 86.7 [58.9, 95.7] | 75.8 [63.3, 86.1] | 63.3 [45.8, 79.9] |
| qwen36_27b_fp8_think | 81.2 [72.8, 86.2] | 69.3 [39.6, 86.3]† | 81.6 [73.1, 86.5] | 99.5 | 81.2 [72.8, 86.2] | 73.2 [63.3, 80.9] | 86.7 [58.9, 95.7] | 73.1 [60.5, 84.5] | 60.0 [42.7, 78.8] |
| qwen36_35b_a3b_fp8 | 78.7 [71.6, 85.5] | 62.3 [38.4, 86.5]† | 78.7 [71.6, 85.5] | 100.0 | 78.7 [71.6, 85.5] | 67.7 [59.1, 79.3] | 86.7 [58.9, 95.7] | 84.7 [70.6, 91.8] | 80.0 [61.1, 90.9] |
| qwen36_35b_a3b_fp8_think | 79.7 [72.1, 85.2] | 70.4 [40.3, 87.5]† | 81.3 [73.4, 86.4] | 98.0 | 79.7 [72.1, 85.2] | 73.2 [63.9, 81.2] | 93.3 [66.1, 98.3] | 74.7 [61.8, 85.6] | 60.0 [42.4, 78.3] |

Counts (units / buildings): material, material bal., acc answered, coverage, lam.+plastic: 202 / 23 · original key: 127 / 23 · eyes-off: 15 / 10 · reflectance bal.: 218 / 23 · reflective recall: 30 / 17

Baselines on the same cells (key only): material: majority (plaster or drywall) 38.1, balanced 11.1; frequency guessing 22.6, balanced 10.9 · reflectance: majority (non_reflective) 86.2, balanced 50.0; frequency guessing 76.3, balanced 50.1

## S1-P

| configuration | thermal (clear-cut) | thermal bal. | thermal all | coverage | porosity bal. | in range |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 88.5 [83.0, 92.1] | 90.1 [73.3, 94.0]† | 95.4 [93.3, 96.4] | 100.0 | 80.8 [74.5, 85.1] | 88.5 [85.0, 90.8] |
| claude-sonnet-5-5 | 82.1 [75.0, 86.1] | 84.4 [67.1, 89.7]† | 93.0 [90.7, 94.3] | 100.0 | 77.7 [72.1, 82.8] | 83.1 [79.2, 85.3] |
| gemini-4-hydrogen | 87.8 [83.2, 91.8] | 84.8 [70.6, 92.2]† | 94.7 [93.1, 95.9] | 99.6 | 80.9 [75.5, 85.3] | 85.7 [83.1, 88.2] |
| gemini-4-neon | 89.6 [84.8, 92.9] | 90.7 [74.9, 94.7]† | 95.7 [94.3, 96.7] | 100.0 | 83.6 [77.5, 87.7] | 88.6 [86.2, 90.9] |
| glm46v_flash | 46.2 [32.0, 48.8]† | 49.6 [34.8, 57.0] | 75.9 [72.7, 78.6] | 100.0 | 48.8 [40.4, 53.1] | 62.5 [60.1, 67.0]† |
| glm46v_flash_think | 59.9 [50.5, 65.6] | 62.5 [45.5, 71.6] | 86.4 [84.1, 88.3] | 100.0 | 76.4 [69.2, 81.1] | 74.3 [70.6, 77.2] |
| gpt-6.2-astra | 92.1 [87.7, 95.0] | 92.1 [77.0, 95.9]† | 95.4 [93.4, 96.6] | 100.0 | 81.0 [74.9, 86.5] | 89.0 [86.3, 91.4] |
| gpt-6.2-sol | 91.4 [86.9, 94.4] | 91.8 [76.1, 95.5]† | 95.3 [93.2, 96.4] | 100.0 | 80.7 [74.6, 86.2] | 87.9 [84.7, 90.1] |
| gpt-6.3-astra | 91.4 [85.7, 94.2] | 91.7 [75.3, 95.3]† | 95.5 [93.3, 96.5] | 100.0 | 82.2 [75.7, 87.0] | 89.1 [85.7, 91.2] |
| internvl35_14b | 10.0 [6.1, 14.8] | 34.0 [27.6, 38.6]† | 81.7 [77.5, 83.9] | 100.0 | 31.3 [27.6, 36.0] | 61.7 [58.2, 65.5] |
| internvl35_14b_think | 20.4 [15.2, 25.9] | 41.2 [32.2, 47.8]† | 81.7 [78.8, 84.1] | 100.0 | 40.2 [35.5, 47.5] | 62.8 [59.4, 66.3] |
| kimivl_a3b_instruct_freetext | 9.0 [5.0, 13.2] | 33.3 [27.2, 36.9]† | 81.6 [77.1, 83.7] | 100.0 | 1.7 [0.9, 6.3]† | 27.0 [24.7, 30.5] |
| kimivl_a3b_thinking2506_freetext | 31.2 [26.0, 38.4] | 42.8 [31.9, 55.8] | 75.7 [73.2, 78.3] | 97.1 | 58.1 [48.7, 64.1] | 46.3 [43.5, 49.2] |
| llavaov15_8b | 42.7 [28.9, 45.9]† | 51.9 [38.0, 57.8]† | 73.2 [69.0, 75.7] | 100.0 | 46.8 [41.3, 49.4]† | 42.9 [39.3, 47.1] |
| minicpmv47_35b_a3b_fp8 | 51.3 [34.9, 53.0]† | 54.9 [40.3, 60.9] | 80.1 [75.8, 81.8] | 100.0 | 59.3 [52.7, 66.6] | 35.8 [33.1, 38.9] |
| minicpmv47_35b_a3b_fp8_think | 56.3 [45.4, 60.8] | 63.5 [48.1, 69.3]† | 78.5 [75.2, 80.6] | 100.0 | 71.3 [63.6, 76.1] | 64.2 [61.2, 67.0] |
| molmo2_8b | 53.0 [38.2, 55.9]† | 39.3 [30.9, 49.4] | 43.9 [40.6, 47.2] | 100.0 | 50.0 [48.5, 52.2]† | 13.1 [10.2, 16.4] |
| ovis25_9b | 37.6 [28.2, 44.1] | 48.0 [34.5, 56.1] | 76.0 [71.9, 78.1] | 100.0 | 49.3 [42.3, 52.4]† | 46.8 [41.7, 49.7] |
| ovis25_9b_think | 49.8 [40.8, 55.5] | 58.0 [43.3, 65.2] | 72.3 [69.2, 74.6] | 100.0 | 48.2 [40.7, 55.2] | 47.6 [44.0, 50.4] |
| qwen36_27b_fp8 | 14.7 [8.6, 18.5]† | 37.0 [29.0, 41.2]† | 81.8 [77.4, 83.7] | 100.0 | 63.7 [58.8, 72.9] | 70.8 [67.5, 74.9] |
| qwen36_27b_fp8_think | 63.8 [50.4, 67.5]† | 66.4 [48.9, 72.8]† | 88.1 [85.0, 89.8] | 95.7 | 60.9 [52.0, 66.4] | 77.9 [74.3, 80.8] |
| qwen36_35b_a3b_fp8 | 64.9 [52.7, 69.2] | 66.8 [52.3, 73.6]† | 48.6 [45.4, 51.8] | 100.0 | 61.3 [54.2, 68.5] | 31.8 [29.2, 35.1] |
| qwen36_35b_a3b_fp8_think | 63.8 [47.8, 65.4]† | 67.7 [53.4, 72.3]† | 86.9 [83.9, 88.5] | 96.8 | 68.6 [62.2, 74.6] | 77.8 [74.3, 80.3] |

Counts (units / buildings): thermal (clear-cut), thermal bal., coverage: 279 / 70 · thermal all: 1,379 / 82 · porosity bal.: 567 / 78 · in range: 1,352–1,379 / 82 (by configuration)

Baselines on the same cells (key only): thermal_mass: majority (high) 54.1, balanced 33.3; frequency guessing 43.9, balanced 33.4 · porosity: majority (non-porous) 68.8, balanced 50.0; frequency guessing 57.1, balanced 50.0

## S1-P2

| configuration | thermal (clear-cut) | thermal bal. | thermal all | coverage | porosity bal. | in range |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 83.9 [70.8, 93.2] | 88.5 [52.4, 95.4]† | 93.1 [86.2, 96.2] | 100.0 | 80.8 [65.5, 89.3]† | 78.2 [66.3, 84.0] |
| claude-sonnet-5-5 | 78.6 [64.8, 89.3] | 80.1 [45.7, 93.0]† | 89.1 [82.6, 93.1] | 100.0 | 74.2 [57.7, 84.9] | 75.7 [66.7, 82.1] |
| gemini-4-hydrogen | 85.7 [71.6, 92.7] | 87.4 [52.2, 94.5]† | 92.6 [85.7, 95.4] | 100.0 | 80.6 [64.1, 89.8]† | 76.2 [67.2, 81.9] |
| gemini-4-neon | 85.7 [72.8, 93.6] | 89.3 [53.3, 95.6]† | 93.6 [87.3, 96.4] | 100.0 | 84.5 [70.1, 91.6]† | 79.2 [67.2, 84.8] |
| glm46v_flash | 55.4 [36.9, 68.1] | 36.1 [20.1, 66.0]† | 65.3 [55.9, 74.5] | 100.0 | 57.6 [43.1, 68.4] | 47.5 [39.1, 55.4] |
| glm46v_flash_think | 57.1 [40.5, 70.3] | 46.6 [26.3, 71.8]† | 81.7 [74.4, 86.7] | 100.0 | 79.5 [63.0, 88.8] | 70.8 [61.9, 77.7] |
| gpt-6.2-astra | 89.3 [74.2, 94.7] | 91.0 [52.1, 96.1]† | 92.1 [85.8, 95.0] | 100.0 | 81.7 [65.4, 89.6]† | 78.7 [67.3, 83.5] |
| gpt-6.2-sol | 87.5 [73.2, 94.1] | 90.2 [51.8, 95.6]† | 93.6 [87.0, 96.4] | 100.0 | 79.8 [63.2, 88.4]† | 78.2 [67.4, 84.1] |
| gpt-6.3-astra | 91.1 [77.6, 95.6] | 91.9 [55.3, 96.7]† | 94.1 [87.7, 96.4] | 100.0 | 79.8 [63.0, 88.4]† | 78.7 [68.2, 84.0] |
| internvl35_14b | 21.4 [12.7, 41.9] | 33.3 [23.4, 54.9]† | 78.2 [71.1, 84.2] | 100.0 | 37.9 [30.7, 49.4]† | 54.0 [42.9, 60.7] |
| internvl35_14b_think | 26.8 [17.3, 47.8] | 35.9 [24.6, 59.6]† | 79.7 [72.8, 85.6] | 100.0 | 36.7 [26.6, 50.4] | 57.4 [49.0, 64.6] |
| kimivl_a3b_instruct_freetext | 21.4 [12.7, 41.9] | 33.3 [23.4, 54.9]† | 78.2 [71.1, 84.2] | 100.0 | 7.1 [2.7, 21.4]† | 18.8 [14.8, 30.0] |
| kimivl_a3b_thinking2506_freetext | 42.9 [28.8, 57.5] | 39.8 [18.9, 68.3] | 74.8 [67.1, 81.0] | 100.0 | 69.2 [49.5, 79.4]† | 48.0 [39.6, 56.9] |
| llavaov15_8b | 48.2 [36.1, 65.9] | 46.2 [32.2, 70.2]† | 79.2 [72.7, 86.0] | 100.0 | 47.0 [38.2, 55.1]† | 59.4 [51.0, 66.9] |
| minicpmv47_35b_a3b_fp8 | 76.8 [58.9, 85.7] | 61.8 [34.9, 84.0] | 84.2 [75.7, 88.5] | 100.0 | 55.2 [42.0, 66.7] | 29.2 [23.7, 39.6] |
| minicpmv47_35b_a3b_fp8_think | 73.2 [57.3, 83.9] | 60.1 [34.3, 82.2] | 80.2 [73.4, 86.2] | 98.2 | 72.7 [58.7, 83.3] | 61.9 [54.1, 69.7] |
| molmo2_8b | 71.4 [49.4, 82.0] | 36.1 [29.0, 64.7]† | 38.6 [31.8, 48.8] | 100.0 | 50.0 [43.9, 56.5]† | 21.3 [15.4, 29.8] |
| ovis25_9b | 55.4 [41.0, 69.6] | 41.9 [24.4, 70.1]† | 73.3 [65.8, 79.8] | 100.0 | 54.4 [39.9, 64.4]† | 47.5 [39.4, 55.8] |
| ovis25_9b_think | 42.9 [29.6, 57.2] | 39.7 [21.5, 65.4]† | 74.3 [66.3, 80.0] | 100.0 | 42.2 [28.4, 59.4] | 48.0 [40.5, 55.5] |
| qwen36_27b_fp8 | 30.4 [17.3, 47.3] | 43.4 [25.7, 65.0] | 80.7 [73.4, 86.0] | 100.0 | 50.5 [39.0, 62.8] | 50.5 [40.9, 60.5] |
| qwen36_27b_fp8_think | 76.8 [55.4, 84.4] | 61.8 [31.8, 81.5] | 89.1 [79.5, 92.4] | 100.0 | 68.8 [52.1, 78.8] | 70.8 [61.1, 77.0] |
| qwen36_35b_a3b_fp8 | 83.9 [68.4, 91.1] | 71.0 [40.7, 88.9] | 59.4 [52.9, 70.1] | 100.0 | 49.0 [37.7, 62.7] | 33.7 [27.1, 43.3] |
| qwen36_35b_a3b_fp8_think | 73.2 [58.2, 83.7] | 65.9 [35.8, 85.9] | 84.7 [77.4, 89.1] | 96.4 | 69.8 [53.8, 80.8] | 73.7 [63.4, 79.6] |

Counts (units / buildings): thermal (clear-cut), thermal bal., coverage: 56 / 20 · thermal all: 202 / 23 · porosity bal.: 113 / 22 · in range: 194–202 / 23 (by configuration)

Baselines on the same cells (key only): thermal_mass: majority (high) 69.6, balanced 33.3; frequency guessing 53.9, balanced 33.5 · porosity: majority (non-porous) 58.4, balanced 50.0; frequency guessing 51.2, balanced 49.8

## Pre-specified comparisons (each configuration vs the reference; Holm)

| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |
|---|---|---|---|---|---|---|---|---|
| S1-A | material accuracy (15 options) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +5.9 [+3.9, +8.5] | 0.000 | 0.000 | [+3.4, +8.4] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +5.9 [+4.0, +8.5] | 0.000 | 0.000 | [+3.4, +8.6] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +5.7 [+4.0, +8.0] | 0.000 | 0.000 | [+3.3, +8.1] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +6.9 [+5.0, +9.2] | 0.000 | 0.000 | [+4.4, +9.3] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -2.0 [-4.2, +0.3] | 0.078 | 1.000 | [-4.7, +0.7] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | +1.4 [-0.4, +3.9] | 0.139 | 1.000 | [-1.1, +3.9] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +7.6 [+5.7, +9.7] | 0.000 | 0.000 | [+5.2, +9.9] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +6.8 [+5.1, +9.3] | 0.000 | 0.000 | [+4.4, +9.3] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +6.7 [+5.0, +9.2] | 0.000 | 0.000 | [+4.3, +9.2] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -8.9 [-10.7, -5.6] | 0.000 | 0.000 | [-12.2, -5.7] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -5.0 [-6.6, -1.5] | 0.002 | 0.084 | [-8.2, -1.7] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -24.7 [-27.1, -21.1] | 0.000 | 0.000 | [-28.4, -20.8] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -16.6 [-18.7, -13.7] | 0.000 | 0.000 | [-20.0, -13.4] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -26.4 [-29.2, -22.8] | 0.000 | 0.000 | [-29.9, -22.7] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -1.3 [-2.6, +0.1] | 0.072 | 1.000 | [-3.1, +0.4] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -15.2 [-17.6, -12.3] | 0.000 | 0.000 | [-18.5, -12.0] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -6.5 [-8.5, -3.6] | 0.000 | 0.000 | [-9.6, -3.4] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -0.3 [-2.1, +2.0] | 0.882 | 1.000 | [-2.8, +2.1] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | +4.1 [+2.5, +6.4] | 0.000 | 0.001 | [+1.8, +6.5] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +2.0 [+0.3, +4.2] | 0.022 | 0.709 | [-0.6, +4.5] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +2.5 [+0.7, +4.6] | 0.012 | 0.431 | [+0.1, +4.8] | 1,748 / 84 |
| S1-A | material accuracy (15 options) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +2.7 [+0.7, +4.6] | 0.007 | 0.280 | [+0.5, +5.2] | 1,748 / 84 |
| S1-A | reflectance balanced accuracy | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +5.9 [+0.8, +9.5] | 0.021 | 0.709 | [+1.5, +10.2] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +3.2 [-1.0, +6.8] | 0.146 | 1.000 | [-1.3, +7.5] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | -1.4 [-6.7, +2.7] | 0.373 | 1.000 | [-6.3, +3.4] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +0.3 [-5.1, +4.7] | 0.915 | 1.000 | [-4.8, +5.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -6.7 [-10.4, -2.5] | 0.003 | 0.132 | [-11.3, -2.6] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | -4.6 [-8.3, -0.7] | 0.021 | 0.697 | [-8.7, -1.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +5.9 [+1.4, +9.5] | 0.007 | 0.280 | [+1.6, +9.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +2.9 [-1.7, +7.6] | 0.182 | 1.000 | [-2.3, +7.8] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +3.8 [-0.5, +8.0] | 0.090 | 1.000 | [-0.7, +8.2] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -17.2 [-21.2, -12.8] | 0.000 | 0.000 | [-21.9, -13.1] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -15.0 [-19.1, -10.9] | 0.000 | 0.000 | [-19.7, -10.8] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -12.4 [-17.0, -7.1] | 0.000 | 0.000 | [-17.2, -8.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -8.2 [-13.2, -3.6] | 0.002 | 0.078 | [-12.7, -4.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -18.8 [-23.6, -14.4] | 0.000 | 0.000 | [-23.6, -13.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -0.2 [-2.6, +3.1] | 0.918 | 1.000 | [-3.2, +2.7] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -4.1 [-8.6, +0.1] | 0.055 | 1.000 | [-8.8, +0.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -6.3 [-11.1, -2.8] | 0.002 | 0.078 | [-10.9, -1.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -0.2 [-4.6, +3.6] | 0.816 | 1.000 | [-4.7, +4.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -6.0 [-9.8, -1.8] | 0.004 | 0.193 | [-10.5, -1.5] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +0.1 [-3.8, +4.1] | 0.968 | 1.000 | [-4.5, +4.6] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +2.7 [-1.4, +5.6] | 0.233 | 1.000 | [-1.0, +6.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +3.2 [-0.8, +6.6] | 0.129 | 1.000 | [-0.4, +7.0] | 1,787 / 84 |
| S1-P | thermal band balanced accuracy (clear-cut) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +26.6 [+12.4, +37.5] | 0.000 | 0.000 | [+19.4, +32.3] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +20.9 [+6.1, +33.3] | 0.006 | 0.252 | [+13.2, +27.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +21.3 [+8.5, +34.0] | 0.002 | 0.078 | [+13.2, +30.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +27.1 [+12.7, +37.9] | 0.001 | 0.029 | [+20.3, +33.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -13.9 [-29.6, +1.3] | 0.079 | 1.000 | [-26.9, -3.7] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | -1.0 [-15.0, +14.0] | 0.994 | 1.000 | [-11.6, +7.8] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +28.6 [+15.0, +39.0] | 0.000 | 0.000 | [+21.7, +34.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +28.2 [+14.2, +39.0] | 0.000 | 0.000 | [+21.3, +34.2] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +28.1 [+13.9, +38.8] | 0.000 | 0.000 | [+21.0, +33.6] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -29.5 [-38.6, -14.1] | 0.001 | 0.029 | [-34.8, -22.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -22.3 [-31.9, -5.3] | 0.008 | 0.304 | [-28.7, -14.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -30.2 [-39.3, -14.7] | 0.001 | 0.029 | [-35.6, -23.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -20.7 [-30.8, -2.3] | 0.026 | 0.795 | [-29.9, -10.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -11.7 [-25.2, +2.6] | 0.122 | 1.000 | [-20.8, -3.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -8.6 [-20.9, +4.1] | 0.185 | 1.000 | [-18.7, -0.9] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -24.2 [-33.6, -5.6] | 0.009 | 0.324 | [-33.2, -14.7] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -15.6 [-27.5, -1.6] | 0.029 | 0.841 | [-24.8, -7.9] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -5.5 [-19.4, +7.7] | 0.385 | 1.000 | [-13.3, +2.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -26.6 [-36.6, -11.2] | 0.001 | 0.029 | [-32.7, -18.3] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +2.9 [-10.9, +15.0] | 0.677 | 1.000 | [-5.8, +10.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +3.3 [-9.6, +15.7] | 0.552 | 1.000 | [-6.1, +11.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +4.2 [-6.9, +15.3] | 0.421 | 1.000 | [-1.5, +10.1] | 279 / 70 |
| S1-P | porosity balanced accuracy (clear-cut) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +9.5 [+3.5, +18.0] | 0.003 | 0.113 | [+3.6, +15.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +6.4 [+0.5, +14.7] | 0.036 | 1.000 | [+0.7, +12.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +9.6 [+4.3, +18.8] | 0.002 | 0.094 | [+4.5, +15.4] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +12.3 [+6.7, +20.3] | 0.000 | 0.000 | [+6.9, +18.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -22.5 [-30.3, -13.6] | 0.000 | 0.000 | [-29.5, -15.1] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | +5.1 [-2.6, +12.7] | 0.182 | 1.000 | [-1.1, +11.4] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +9.7 [+4.2, +18.5] | 0.002 | 0.094 | [+4.3, +15.7] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +9.4 [+3.9, +18.2] | 0.002 | 0.078 | [+3.8, +15.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +10.9 [+5.3, +19.9] | 0.001 | 0.029 | [+5.4, +17.1] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -40.0 [-46.0, -31.0] | 0.000 | 0.000 | [-45.8, -33.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -31.1 [-36.7, -20.6] | 0.000 | 0.000 | [-37.5, -23.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -69.6 [-73.8, -60.1] | 0.000 | 0.000 | [-74.6, -64.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -13.2 [-21.3, -3.8] | 0.008 | 0.304 | [-21.0, -4.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -24.5 [-29.2, -14.9] | 0.000 | 0.000 | [-30.3, -18.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -12.0 [-18.3, -1.7] | 0.024 | 0.729 | [-19.3, -3.5] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -21.3 [-25.7, -12.7] | 0.000 | 0.000 | [-26.1, -15.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -22.0 [-28.6, -12.9] | 0.000 | 0.000 | [-27.6, -15.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -23.1 [-30.8, -13.9] | 0.000 | 0.000 | [-30.2, -15.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -7.6 [-12.1, +5.1] | 0.386 | 1.000 | [-15.1, +1.3] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | -10.4 [-17.9, -2.8] | 0.006 | 0.252 | [-16.7, -4.3] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -10.0 [-16.2, +0.8] | 0.073 | 1.000 | [-18.0, -2.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | -2.7 [-8.4, +5.2] | 0.655 | 1.000 | [-8.6, +3.4] | 567 / 78 |

## Rank intervals (joint cluster bootstrap; main headlines only)

- S1-A: material accuracy (15 options) (1,748 units, 84 buildings): gpt-6.2-astra 1–3, gemini-4-neon 1–6, gpt-6.2-sol 1–6, gpt-6.3-astra 1–6, claude-fable-5-2 2–8, claude-sonnet-5-5 2–8, gemini-4-hydrogen 4–8, qwen36_27b_fp8 5–10, qwen36_35b_a3b_fp8_think 8–12, qwen36_35b_a3b_fp8 8–12, qwen36_27b_fp8_think 9–13, glm46v_flash_think 9–14, minicpmv47_35b_a3b_fp8_think 11–15, ovis25_9b_think 11–16, minicpmv47_35b_a3b_fp8 13–16, glm46v_flash 13–16, internvl35_14b_think 16–18, ovis25_9b 17–19, internvl35_14b 18–19, molmo2_8b 20–21, kimivl_a3b_thinking2506_freetext 20–21, kimivl_a3b_instruct_freetext 22–23, llavaov15_8b 22–23
- S1-A: reflectance balanced accuracy (1,787 units, 84 buildings): claude-fable-5-2 1–5, gpt-6.2-astra 1–4, gpt-6.3-astra 2–8, claude-sonnet-5-5 2–10, qwen36_35b_a3b_fp8_think 1–9, gpt-6.2-sol 2–10, qwen36_35b_a3b_fp8 2–11, gemini-4-neon 5–13, minicpmv47_35b_a3b_fp8 5–14, minicpmv47_35b_a3b_fp8_think 5–13, qwen36_27b_fp8_think 5–13, ovis25_9b_think 5–14, gemini-4-hydrogen 8–15, molmo2_8b 11–18, glm46v_flash_think 13–18, glm46v_flash 14–19, ovis25_9b 14–19, qwen36_27b_fp8 14–19, kimivl_a3b_thinking2506_freetext 15–19, kimivl_a3b_instruct_freetext 20–21, internvl35_14b_think 20–22, internvl35_14b 21–23, llavaov15_8b 21–23
- S1-P: thermal band balanced accuracy (clear-cut) (279 units, 70 buildings): gpt-6.2-astra 1–4, gpt-6.2-sol 1–5, gpt-6.3-astra 1–5, gemini-4-neon 1–6, claude-fable-5-2 2–6, gemini-4-hydrogen 3–7, claude-sonnet-5-5 6–7, qwen36_35b_a3b_fp8 8–12, qwen36_35b_a3b_fp8_think 8–11, qwen36_27b_fp8_think 8–12, minicpmv47_35b_a3b_fp8_think 9–13, glm46v_flash_think 8–15, ovis25_9b_think 11–16, minicpmv47_35b_a3b_fp8 12–17, llavaov15_8b 13–18, glm46v_flash 13–20, ovis25_9b 14–20, kimivl_a3b_thinking2506_freetext 15–23, internvl35_14b_think 17–20, molmo2_8b 17–23, qwen36_27b_fp8 18–21, internvl35_14b 21–22, kimivl_a3b_instruct_freetext 22–23
- S1-P: porosity balanced accuracy (clear-cut) (567 units, 78 buildings): gemini-4-neon 1–3, gpt-6.3-astra 1–5, gemini-4-hydrogen 1–7, gpt-6.2-astra 2–7, claude-fable-5-2 2–7, gpt-6.2-sol 2–7, claude-sonnet-5-5 5–8, glm46v_flash_think 3–9, minicpmv47_35b_a3b_fp8_think 8–11, qwen36_35b_a3b_fp8_think 9–12, qwen36_27b_fp8 9–14, qwen36_27b_fp8_think 11–15, qwen36_35b_a3b_fp8 11–15, minicpmv47_35b_a3b_fp8 11–15, kimivl_a3b_thinking2506_freetext 11–15, molmo2_8b 16–19, glm46v_flash 16–20, ovis25_9b 16–19, ovis25_9b_think 16–20, llavaov15_8b 17–20, internvl35_14b_think 20–21, internvl35_14b 22–22, kimivl_a3b_instruct_freetext 23–23

## Cut-off (max_tokens) rate per configuration and experiment

| configuration · experiment | rows | cut off |
|---|---|---|
| claude-fable-5-2 | S1-A | 4166 | 0.0 |
| claude-fable-5-2 | S1-P | 10106 | 0.0 |
| claude-fable-5-2 | S1-A2 | 386 | 0.0 |
| claude-fable-5-2 | S1-P2 | 428 | 0.0 |
| claude-sonnet-5-5 | S1-A | 4166 | 0.0 |
| claude-sonnet-5-5 | S1-P | 10106 | 0.0 |
| claude-sonnet-5-5 | S1-A2 | 386 | 0.0 |
| claude-sonnet-5-5 | S1-P2 | 428 | 0.0 |
| gemini-4-hydrogen | S1-A | 4166 | 0.0 |
| gemini-4-hydrogen | S1-P | 10106 | 0.0 |
| gemini-4-hydrogen | S1-A2 | 386 | 0.0 |
| gemini-4-hydrogen | S1-P2 | 428 | 0.0 |
| gemini-4-neon | S1-A | 4166 | 0.0 |
| gemini-4-neon | S1-P | 10106 | 0.0 |
| gemini-4-neon | S1-A2 | 386 | 0.0 |
| gemini-4-neon | S1-P2 | 428 | 0.0 |
| glm46v_flash | S1-A | 4166 | 0.0 |
| glm46v_flash | S1-P | 10106 | 0.0 |
| glm46v_flash | S1-A2 | 386 | 0.0 |
| glm46v_flash | S1-P2 | 428 | 0.0 |
| glm46v_flash_think | S1-A | 4166 | 0.0 |
| glm46v_flash_think | S1-P | 10106 | 0.0 |
| glm46v_flash_think | S1-A2 | 386 | 0.0 |
| glm46v_flash_think | S1-P2 | 428 | 0.0 |
| gpt-6.2-astra | S1-A | 4166 | 0.0 |
| gpt-6.2-astra | S1-P | 10106 | 0.0 |
| gpt-6.2-astra | S1-A2 | 386 | 0.0 |
| gpt-6.2-astra | S1-P2 | 428 | 0.0 |
| gpt-6.2-sol | S1-A | 4166 | 0.0 |
| gpt-6.2-sol | S1-P | 10106 | 0.0 |
| gpt-6.2-sol | S1-A2 | 386 | 0.0 |
| gpt-6.2-sol | S1-P2 | 428 | 0.0 |
| gpt-6.3-astra | S1-A | 4166 | 0.0 |
| gpt-6.3-astra | S1-P | 10106 | 0.0 |
| gpt-6.3-astra | S1-A2 | 386 | 0.0 |
| gpt-6.3-astra | S1-P2 | 428 | 0.0 |
| internvl35_14b | S1-A | 4166 | 0.0 |
| internvl35_14b | S1-P | 10106 | 0.0 |
| internvl35_14b | S1-A2 | 386 | 0.0 |
| internvl35_14b | S1-P2 | 428 | 0.0 |
| internvl35_14b_think | S1-A | 4166 | 0.1 |
| internvl35_14b_think | S1-P | 10106 | 0.0 |
| internvl35_14b_think | S1-A2 | 386 | 0.0 |
| internvl35_14b_think | S1-P2 | 428 | 0.0 |
| kimivl_a3b_instruct_freetext | S1-A | 4166 | 0.0 |
| kimivl_a3b_instruct_freetext | S1-P | 10106 | 0.0 |
| kimivl_a3b_instruct_freetext | S1-A2 | 386 | 0.0 |
| kimivl_a3b_instruct_freetext | S1-P2 | 428 | 0.0 |
| kimivl_a3b_thinking2506_freetext | S1-A | 4166 | 0.2 |
| kimivl_a3b_thinking2506_freetext | S1-P | 10106 | 0.0 |
| kimivl_a3b_thinking2506_freetext | S1-A2 | 386 | 0.5 |
| kimivl_a3b_thinking2506_freetext | S1-P2 | 428 | 0.2 |
| llavaov15_8b | S1-A | 4166 | 0.0 |
| llavaov15_8b | S1-P | 10106 | 0.0 |
| llavaov15_8b | S1-A2 | 386 | 0.0 |
| llavaov15_8b | S1-P2 | 428 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S1-A | 4166 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S1-P | 10106 | 0.1 |
| minicpmv47_35b_a3b_fp8 | S1-A2 | 386 | 0.0 |
| minicpmv47_35b_a3b_fp8 | S1-P2 | 428 | 0.0 |
| minicpmv47_35b_a3b_fp8_think | S1-A | 4166 | 0.0 |
| minicpmv47_35b_a3b_fp8_think | S1-P | 10106 | 0.0 |
| minicpmv47_35b_a3b_fp8_think | S1-A2 | 386 | 0.0 |
| minicpmv47_35b_a3b_fp8_think | S1-P2 | 428 | 0.0 |
| molmo2_8b | S1-A | 4166 | 0.0 |
| molmo2_8b | S1-P | 10106 | 0.0 |
| molmo2_8b | S1-A2 | 386 | 0.0 |
| molmo2_8b | S1-P2 | 428 | 0.0 |
| ovis25_9b | S1-A | 4166 | 0.0 |
| ovis25_9b | S1-P | 10106 | 0.0 |
| ovis25_9b | S1-A2 | 386 | 0.0 |
| ovis25_9b | S1-P2 | 428 | 0.0 |
| ovis25_9b_think | S1-A | 4166 | 0.0 |
| ovis25_9b_think | S1-P | 10106 | 0.0 |
| ovis25_9b_think | S1-A2 | 386 | 0.0 |
| ovis25_9b_think | S1-P2 | 428 | 0.0 |
| qwen36_27b_fp8 | S1-A | 4166 | 0.0 |
| qwen36_27b_fp8 | S1-P | 10106 | 0.1 |
| qwen36_27b_fp8 | S1-A2 | 386 | 0.0 |
| qwen36_27b_fp8 | S1-P2 | 428 | 0.0 |
| qwen36_27b_fp8_think | S1-A | 4166 | 0.3 |
| qwen36_27b_fp8_think | S1-P | 10106 | 0.6 |
| qwen36_27b_fp8_think | S1-A2 | 386 | 0.3 |
| qwen36_27b_fp8_think | S1-P2 | 428 | 0.7 |
| qwen36_35b_a3b_fp8 | S1-A | 4166 | 0.1 |
| qwen36_35b_a3b_fp8 | S1-P | 10106 | 0.0 |
| qwen36_35b_a3b_fp8 | S1-A2 | 386 | 0.0 |
| qwen36_35b_a3b_fp8 | S1-P2 | 428 | 0.0 |
| qwen36_35b_a3b_fp8_think | S1-A | 4166 | 0.3 |
| qwen36_35b_a3b_fp8_think | S1-P | 10106 | 0.5 |
| qwen36_35b_a3b_fp8_think | S1-A2 | 386 | 1.8 |
| qwen36_35b_a3b_fp8_think | S1-P2 | 428 | 3.0 |

## S1-A with the object named (robustness subset) (exploratory)

Their object name added to the prompt (as they knew it); main = the same points with no name. Plain accuracy on the same cells (not balanced).

| configuration | field | cells | main | arm | arm - main |
|---|---|---|---|---|---|
| claude-fable-5-2 | material | 194 | 83.0 | 85.1 | 2.1 [-0.7, 6.1] |
| claude-sonnet-5-5 | material | 194 | 82.5 | 84.5 | 2.1 [-0.6, 5.5] |
| gemini-4-hydrogen | material | 194 | 85.6 | 86.6 | 1.0 [-2.2, 5.2] |
| gemini-4-neon | material | 194 | 84.5 | 87.1 | 2.6 [-0.3, 6.4] |
| glm46v_flash | material | 194 | 74.7 | 77.8 | 3.1 [-0.0, 9.9] |
| glm46v_flash_think | material | 194 | 79.4 | 82.5 | 3.1 [-1.2, 8.7] |
| gpt-6.2-astra | material | 194 | 85.1 | 85.6 | 0.5 [-3.1, 4.6] |
| gpt-6.2-sol | material | 194 | 85.1 | 86.1 | 1.0 [-2.4, 5.0] |
| gpt-6.3-astra | material | 194 | 84.5 | 86.6 | 2.1 [0.0, 6.1] |
| internvl35_14b | material | 194 | 67.5 | 72.2 | 4.6 [1.1, 9.5] |
| internvl35_14b_think | material | 194 | 74.2 | 76.8 | 2.6 [-2.0, 7.6] |
| kimivl_a3b_instruct_freetext | material | 194 | 50.5 | 63.9 | 13.4 [7.1, 20.8] |
| kimivl_a3b_thinking2506_freetext | material | 194 | 57.7 | 69.1 | 11.3 [4.4, 18.0] |
| llavaov15_8b | material | 194 | 47.9 | 61.3 | 13.4 [7.5, 19.6] |
| minicpmv47_35b_a3b_fp8 | material | 194 | 76.3 | 80.9 | 4.6 [-0.0, 10.9] |
| minicpmv47_35b_a3b_fp8_think | material | 194 | 76.8 | 80.9 | 4.1 [-0.6, 9.7] |
| molmo2_8b | material | 194 | 61.9 | 74.7 | 12.9 [7.2, 19.2] |
| ovis25_9b | material | 194 | 72.2 | 78.9 | 6.7 [2.1, 11.8] |
| ovis25_9b_think | material | 194 | 75.3 | 80.9 | 5.7 [0.5, 11.1] |
| qwen36_27b_fp8 | material | 194 | 82.5 | 85.1 | 2.6 [0.3, 8.6]† |
| qwen36_27b_fp8_think | material | 194 | 83.0 | 82.0 | -1.0 [-5.5, 3.9] |
| qwen36_35b_a3b_fp8 | material | 194 | 77.8 | 84.0 | 6.2 [1.3, 12.4] |
| qwen36_35b_a3b_fp8_think | material | 194 | 80.9 | 79.9 | -1.0 [-5.9, 3.5] |
| claude-fable-5-2 | reflectance | 198 | 84.8 | 84.8 | 0.0 [-4.7, 3.4] |
| claude-sonnet-5-5 | reflectance | 198 | 84.8 | 84.8 | 0.0 [-3.7, 3.7] |
| gemini-4-hydrogen | reflectance | 198 | 86.9 | 87.4 | 0.5 [-2.8, 4.5] |
| gemini-4-neon | reflectance | 198 | 86.4 | 84.8 | -1.5 [-5.5, 2.5] |
| glm46v_flash | reflectance | 198 | 85.4 | 86.9 | 1.5 [-1.9, 5.4] |
| glm46v_flash_think | reflectance | 198 | 86.4 | 86.4 | 0.0 [-4.2, 4.2] |
| gpt-6.2-astra | reflectance | 198 | 89.4 | 88.4 | -1.0 [-5.4, 2.3] |
| gpt-6.2-sol | reflectance | 198 | 87.9 | 87.4 | -0.5 [-4.2, 2.9] |
| gpt-6.3-astra | reflectance | 198 | 89.4 | 87.4 | -2.0 [-7.9, 0.8]† |
| internvl35_14b | reflectance | 198 | 80.3 | 82.8 | 2.5 [-0.7, 6.7] |
| internvl35_14b_think | reflectance | 198 | 81.3 | 83.3 | 2.0 [-2.2, 6.3] |
| kimivl_a3b_instruct_freetext | reflectance | 198 | 77.8 | 79.8 | 2.0 [-3.1, 7.7] |
| kimivl_a3b_thinking2506_freetext | reflectance | 198 | 76.8 | 79.8 | 3.0 [-3.3, 10.0] |
| llavaov15_8b | reflectance | 198 | 78.8 | 82.3 | 3.5 [-0.8, 8.5] |
| minicpmv47_35b_a3b_fp8 | reflectance | 198 | 87.9 | 88.4 | 0.5 [-4.4, 4.5] |
| minicpmv47_35b_a3b_fp8_think | reflectance | 198 | 86.4 | 84.8 | -1.5 [-7.1, 3.4] |
| molmo2_8b | reflectance | 198 | 80.8 | 84.3 | 3.5 [-2.1, 8.8] |
| ovis25_9b | reflectance | 198 | 84.8 | 88.9 | 4.0 [-0.3, 8.8] |
| ovis25_9b_think | reflectance | 198 | 84.8 | 86.4 | 1.5 [-3.4, 6.4] |
| qwen36_27b_fp8 | reflectance | 198 | 82.3 | 83.8 | 1.5 [-1.9, 5.5] |
| qwen36_27b_fp8_think | reflectance | 198 | 82.8 | 84.8 | 2.0 [-2.4, 7.6] |
| qwen36_35b_a3b_fp8 | reflectance | 198 | 85.4 | 86.9 | 1.5 [-2.1, 6.0] |
| qwen36_35b_a3b_fp8_think | reflectance | 198 | 85.4 | 86.9 | 1.5 [-2.9, 6.3] |

## S1-P from the material name alone (no photograph) (exploratory)

Their material label as text, mean of 3 samples; main = the same points from the photograph. Plain accuracy on the same cells (not balanced).

| configuration | field | cells | main | arm | arm - main |
|---|---|---|---|---|---|
| claude-fable-5-2 | porosity | 596 | 72.8 | 79.0 | 6.2 [3.3, 9.4] |
| claude-sonnet-5-5 | porosity | 596 | 69.6 | 76.6 | 6.9 [2.0, 10.1] |
| gemini-4-hydrogen | porosity | 596 | 72.8 | 82.3 | 9.5 [3.4, 12.2]† |
| gemini-4-neon | porosity | 596 | 75.8 | 82.2 | 6.3 [2.0, 9.0] |
| glm46v_flash | porosity | 596 | 59.2 | 94.5 | 35.2 [29.5, 40.8] |
| glm46v_flash_think | porosity | 596 | 73.3 | 89.5 | 16.2 [12.0, 20.0] |
| gpt-6.2-astra | porosity | 596 | 73.5 | 74.7 | 1.2 [-3.1, 4.8] |
| gpt-6.2-sol | porosity | 596 | 73.7 | 72.2 | -1.5 [-4.9, 2.9] |
| gpt-6.3-astra | porosity | 596 | 74.5 | 79.2 | 4.7 [1.7, 7.6] |
| internvl35_14b | porosity | 596 | 40.8 | 87.1 | 46.3 [42.7, 53.8] |
| internvl35_14b_think | porosity | 596 | 49.5 | 88.0 | 38.5 [33.7, 43.6] |
| kimivl_a3b_instruct_freetext | porosity | 596 | 2.0 | 41.3 | 39.3 [33.3, 43.5] |
| kimivl_a3b_thinking2506_freetext | porosity | 596 | 53.5 | 70.5 | 16.9 [10.5, 22.1] |
| llavaov15_8b | porosity | 596 | 61.9 | 67.8 | 5.9 [3.1, 10.0] |
| minicpmv47_35b_a3b_fp8 | porosity | 596 | 66.4 | 70.9 | 4.5 [-0.5, 10.9] |
| minicpmv47_35b_a3b_fp8_think | porosity | 596 | 65.8 | 72.1 | 6.3 [0.7, 11.4] |
| molmo2_8b | porosity | 596 | 65.6 | 53.2 | -12.4 [-18.2, -6.7] |
| ovis25_9b | porosity | 596 | 62.2 | 82.1 | 19.9 [16.5, 28.1]† |
| ovis25_9b_think | porosity | 596 | 45.8 | 89.4 | 43.6 [37.2, 47.9]† |
| qwen36_27b_fp8 | porosity | 596 | 69.1 | 71.0 | 1.8 [-3.0, 8.2] |
| qwen36_27b_fp8_think | porosity | 596 | 55.5 | 80.8 | 25.2 [20.0, 28.9] |
| qwen36_35b_a3b_fp8 | porosity | 596 | 67.1 | 74.9 | 7.8 [2.3, 14.6] |
| qwen36_35b_a3b_fp8_think | porosity | 596 | 64.1 | 94.1 | 30.0 [24.9, 34.2] |
| claude-fable-5-2 | thermal_mass | 1,379 | 95.4 | 90.1 | -5.2 [-2.1, 3.5]†‡ |
| claude-sonnet-5-5 | thermal_mass | 1,379 | 93.0 | 95.9 | 2.9 [1.6, 5.4]† |
| gemini-4-hydrogen | thermal_mass | 1,379 | 94.7 | 90.0 | -4.7 [-1.9, 3.6]†‡ |
| gemini-4-neon | thermal_mass | 1,379 | 95.7 | 90.2 | -5.5 [-2.6, 2.8]†‡ |
| glm46v_flash | thermal_mass | 1,379 | 75.9 | 72.1 | -3.7 [-8.0, -0.5] |
| glm46v_flash_think | thermal_mass | 1,379 | 86.4 | 45.0 | -41.4 [-45.2, -36.9] |
| gpt-6.2-astra | thermal_mass | 1,379 | 95.4 | 89.8 | -5.6 [-3.2, 2.1]†‡ |
| gpt-6.2-sol | thermal_mass | 1,379 | 95.3 | 89.7 | -5.6 [-3.1, 2.2]†‡ |
| gpt-6.3-astra | thermal_mass | 1,379 | 95.5 | 90.2 | -5.3 [-2.4, 3.0]†‡ |
| internvl35_14b | thermal_mass | 1,379 | 81.7 | 85.7 | 4.0 [0.5, 4.6]† |
| internvl35_14b_think | thermal_mass | 1,379 | 81.7 | 86.7 | 5.0 [3.5, 6.6] |
| kimivl_a3b_instruct_freetext | thermal_mass | 1,379 | 81.6 | 81.6 | 0.0 [-2.3, 2.2]† |
| kimivl_a3b_thinking2506_freetext | thermal_mass | 1,379 | 75.7 | 77.1 | 1.4 [-0.5, 6.6]† |
| llavaov15_8b | thermal_mass | 1,379 | 73.2 | 78.8 | 5.6 [1.9, 11.1] |
| minicpmv47_35b_a3b_fp8 | thermal_mass | 1,379 | 80.1 | 92.0 | 11.9 [9.9, 14.1] |
| minicpmv47_35b_a3b_fp8_think | thermal_mass | 1,379 | 78.5 | 80.3 | 1.8 [-1.1, 4.3] |
| molmo2_8b | thermal_mass | 1,379 | 43.9 | 84.3 | 40.4 [35.1, 44.9] |
| ovis25_9b | thermal_mass | 1,379 | 76.0 | 79.9 | 3.9 [0.6, 9.3] |
| ovis25_9b_think | thermal_mass | 1,379 | 72.3 | 60.3 | -12.0 [-15.7, -8.9] |
| qwen36_27b_fp8 | thermal_mass | 1,379 | 81.8 | 76.1 | -5.7 [-10.1, -2.7] |
| qwen36_27b_fp8_think | thermal_mass | 1,379 | 88.1 | 84.8 | -3.3 [-1.8, 3.9]†‡ |
| qwen36_35b_a3b_fp8 | thermal_mass | 1,379 | 48.6 | 82.4 | 33.8 [31.2, 39.1]† |
| qwen36_35b_a3b_fp8_think | thermal_mass | 1,379 | 86.9 | 88.1 | 1.3 [1.1, 6.0]† |
| claude-fable-5-2 | thermal_mass (clear-cut) | 279 | 88.5 | 99.6 | 11.1 [7.1, 16.5] |
| claude-sonnet-5-5 | thermal_mass (clear-cut) | 279 | 82.1 | 95.8 | 13.7 [9.4, 19.3] |
| gemini-4-hydrogen | thermal_mass (clear-cut) | 279 | 87.8 | 98.8 | 11.0 [6.0, 14.8] |
| gemini-4-neon | thermal_mass (clear-cut) | 279 | 89.6 | 100.0 | 10.4 [6.5, 14.8] |
| glm46v_flash | thermal_mass (clear-cut) | 279 | 46.2 | 48.3 | 2.0 [-2.0, 8.8] |
| glm46v_flash_think | thermal_mass (clear-cut) | 279 | 59.9 | 72.3 | 12.4 [4.8, 18.2] |
| gpt-6.2-astra | thermal_mass (clear-cut) | 279 | 92.1 | 98.2 | 6.1 [2.0, 9.8] |
| gpt-6.2-sol | thermal_mass (clear-cut) | 279 | 91.4 | 97.4 | 6.0 [1.6, 9.3] |
| gpt-6.3-astra | thermal_mass (clear-cut) | 279 | 91.4 | 100.0 | 8.6 [5.3, 14.0] |
| internvl35_14b | thermal_mass (clear-cut) | 279 | 10.0 | 36.9 | 26.9 [19.6, 36.5] |
| internvl35_14b_think | thermal_mass (clear-cut) | 279 | 20.4 | 34.5 | 14.1 [8.0, 20.4] |
| kimivl_a3b_instruct_freetext | thermal_mass (clear-cut) | 279 | 9.0 | 9.0 | 0.0 [-3.0, 2.9]† |
| kimivl_a3b_thinking2506_freetext | thermal_mass (clear-cut) | 279 | 31.2 | 48.4 | 17.2 [5.6, 22.8]† |
| llavaov15_8b | thermal_mass (clear-cut) | 279 | 42.7 | 81.4 | 38.7 [31.6, 51.9]† |
| minicpmv47_35b_a3b_fp8 | thermal_mass (clear-cut) | 279 | 51.3 | 60.2 | 9.0 [4.2, 13.7] |
| minicpmv47_35b_a3b_fp8_think | thermal_mass (clear-cut) | 279 | 56.3 | 62.8 | 6.6 [-0.9, 13.0] |
| molmo2_8b | thermal_mass (clear-cut) | 279 | 53.0 | 22.6 | -30.5 [-37.7, -16.9] |
| ovis25_9b | thermal_mass (clear-cut) | 279 | 37.6 | 81.1 | 43.5 [35.3, 55.3] |
| ovis25_9b_think | thermal_mass (clear-cut) | 279 | 49.8 | 73.6 | 23.8 [16.9, 29.7] |
| qwen36_27b_fp8 | thermal_mass (clear-cut) | 279 | 14.7 | 45.5 | 30.8 [20.6, 37.4] |
| qwen36_27b_fp8_think | thermal_mass (clear-cut) | 279 | 63.8 | 73.4 | 9.6 [3.7, 15.3] |
| qwen36_35b_a3b_fp8 | thermal_mass (clear-cut) | 279 | 64.9 | 62.4 | -2.5 [-8.2, 2.0] |
| qwen36_35b_a3b_fp8_think | thermal_mass (clear-cut) | 279 | 63.8 | 73.6 | 9.8 [5.2, 15.4] |
| claude-fable-5-2 | porosity (clear-cut) | 567 | 75.3 | 81.8 | 6.5 [3.5, 9.9] |
| claude-sonnet-5-5 | porosity (clear-cut) | 567 | 71.6 | 79.5 | 7.9 [2.8, 11.2] |
| gemini-4-hydrogen | porosity (clear-cut) | 567 | 75.7 | 85.5 | 9.8 [3.6, 12.7]† |
| gemini-4-neon | porosity (clear-cut) | 567 | 78.5 | 85.0 | 6.5 [2.0, 9.4] |
| glm46v_flash | porosity (clear-cut) | 567 | 61.6 | 97.9 | 36.3 [30.6, 42.5] |
| glm46v_flash_think | porosity (clear-cut) | 567 | 76.7 | 93.7 | 17.0 [12.8, 20.9] |
| gpt-6.2-astra | porosity (clear-cut) | 567 | 76.4 | 77.2 | 0.9 [-3.8, 4.5] |
| gpt-6.2-sol | porosity (clear-cut) | 567 | 75.8 | 74.1 | -1.8 [-5.2, 2.9] |
| gpt-6.3-astra | porosity (clear-cut) | 567 | 77.2 | 82.0 | 4.8 [1.6, 7.8] |
| internvl35_14b | porosity (clear-cut) | 567 | 42.7 | 87.8 | 45.1 [41.8, 53.7] |
| internvl35_14b_think | porosity (clear-cut) | 567 | 51.3 | 89.5 | 38.2 [33.3, 43.8] |
| kimivl_a3b_instruct_freetext | porosity (clear-cut) | 567 | 2.1 | 43.4 | 41.3 [34.9, 45.3] |
| kimivl_a3b_thinking2506_freetext | porosity (clear-cut) | 567 | 55.0 | 73.1 | 18.1 [11.2, 23.4] |
| llavaov15_8b | porosity (clear-cut) | 567 | 64.4 | 67.5 | 3.2 [0.4, 7.2] |
| minicpmv47_35b_a3b_fp8 | porosity (clear-cut) | 567 | 67.2 | 70.7 | 3.5 [-1.4, 10.3] |
| minicpmv47_35b_a3b_fp8_think | porosity (clear-cut) | 567 | 66.7 | 72.3 | 5.6 [-0.0, 10.9] |
| molmo2_8b | porosity (clear-cut) | 567 | 68.8 | 52.4 | -16.4 [-24.8, -12.9] |
| ovis25_9b | porosity (clear-cut) | 567 | 65.1 | 84.4 | 19.3 [15.7, 27.7] |
| ovis25_9b_think | porosity (clear-cut) | 567 | 45.7 | 91.5 | 45.8 [39.3, 49.9]† |
| qwen36_27b_fp8 | porosity (clear-cut) | 567 | 70.2 | 70.9 | 0.7 [-4.6, 7.0] |
| qwen36_27b_fp8_think | porosity (clear-cut) | 567 | 56.8 | 82.5 | 25.7 [20.2, 29.5] |
| qwen36_35b_a3b_fp8 | porosity (clear-cut) | 567 | 68.8 | 75.6 | 6.8 [1.9, 14.3] |
| qwen36_35b_a3b_fp8_think | porosity (clear-cut) | 567 | 64.9 | 95.2 | 30.3 [25.0, 34.6] |

Everything else (subsets, keys, linked analyses, robustness, TsT audit, memory ladder and note audit) is in scores.json.

## Human-parity splits (exploratory)

Exploratory sensitivity rows from the human-parity audit: scoring only, no rerun; like-for-like subsets of what the annotator had. Not in the Holm list, the rank intervals, the comparisons or the BH list; every number above this section is unchanged by them.


### S1-A: reflectance without glass-keyed points

Non-glass = key material not glass and their raw label naming no glass or mirror.

| configuration | refl. bal. | refl. bal., non-glass | reflective recall | reflective recall, non-glass |
|---|---|---|---|---|
| claude-fable-5-2 | 83.7 [79.6, 86.5] | 84.7 [78.4, 88.6] | 79.7 [74.1, 83.5] | 81.4 [71.4, 87.3] |
| claude-sonnet-5-5 | 81.1 [76.8, 84.2] | 81.3 [74.6, 85.9] | 70.6 [64.5, 75.5] | 70.5 [59.8, 78.4] |
| gemini-4-hydrogen | 76.5 [72.1, 79.8] | 84.6 [77.5, 88.0] | 61.7 [55.2, 66.9] | 77.5 [65.8, 83.0] |
| gemini-4-neon | 78.2 [74.0, 81.5] | 85.1 [78.3, 88.8] | 66.4 [60.3, 71.5] | 79.8 [68.8, 85.8] |
| glm46v_flash | 71.1 [66.8, 74.3] | 66.1 [60.2, 71.3] | 45.3 [38.3, 50.9] | 34.9 [24.6, 44.7] |
| glm46v_flash_think | 73.3 [68.7, 76.3] | 75.4 [67.4, 79.8] | 51.1 [43.8, 56.2] | 55.0 [40.8, 62.9] |
| gpt-6.2-astra | 83.8 [80.2, 86.6] | 81.5 [75.0, 85.7] | 74.7 [69.3, 79.0] | 69.8 [58.7, 76.8] |
| gpt-6.2-sol | 80.8 [76.3, 83.9] | 84.9 [77.9, 88.5] | 69.7 [63.1, 74.5] | 77.5 [65.8, 83.4] |
| gpt-6.3-astra | 81.7 [78.0, 84.7] | 82.0 [75.6, 86.2] | 70.3 [64.8, 75.1] | 70.5 [59.7, 77.7] |
| internvl35_14b | 60.7 [57.1, 63.7] | 64.0 [57.8, 68.4] | 23.1 [17.7, 28.6] | 29.5 [19.1, 38.0] |
| internvl35_14b_think | 62.9 [59.3, 66.0] | 67.3 [60.5, 71.6] | 28.6 [23.2, 34.2] | 37.2 [25.4, 45.2] |
| kimivl_a3b_instruct_freetext | 65.5 [58.9, 69.2]† | 65.8 [57.7, 71.2] | 48.3 [39.7, 53.3] | 48.8 [37.4, 57.4] |
| kimivl_a3b_thinking2506_freetext | 69.7 [64.9, 73.5] | 71.1 [64.0, 76.7] | 59.4 [53.2, 64.8] | 62.0 [51.2, 71.0] |
| llavaov15_8b | 59.1 [54.4, 62.1] | 60.0 [53.8, 64.9] | 24.7 [18.8, 29.3] | 26.4 [17.5, 34.8] |
| minicpmv47_35b_a3b_fp8 | 77.6 [73.0, 81.5] | 75.9 [69.2, 81.9] | 62.2 [55.2, 68.7] | 58.1 [47.1, 69.0] |
| minicpmv47_35b_a3b_fp8_think | 77.9 [73.1, 81.6] | 78.0 [71.0, 83.5] | 64.7 [57.5, 70.5] | 64.3 [52.9, 73.9] |
| molmo2_8b | 73.8 [68.1, 77.3] | 66.1 [58.6, 72.7] | 63.1 [54.5, 67.1] | 47.3 [35.0, 57.3] |
| ovis25_9b | 71.5 [66.2, 74.6] | 69.4 [62.3, 74.9] | 48.1 [39.5, 53.0] | 43.4 [31.2, 53.2] |
| ovis25_9b_think | 77.7 [73.3, 80.9] | 76.8 [70.1, 81.7] | 62.5 [55.7, 67.5] | 60.5 [49.0, 68.8] |
| qwen36_27b_fp8 | 71.9 [67.4, 75.8] | 77.8 [70.5, 83.2] | 51.4 [44.7, 57.8] | 62.8 [50.8, 72.3] |
| qwen36_27b_fp8_think | 78.0 [73.8, 81.6] | 82.3 [75.1, 87.2] | 66.4 [60.4, 71.8] | 74.4 [62.6, 82.5] |
| qwen36_35b_a3b_fp8 | 80.6 [75.4, 83.4] | 76.4 [69.2, 81.5] | 66.9 [58.5, 71.6] | 58.1 [45.7, 67.5] |
| qwen36_35b_a3b_fp8_think | 81.1 [77.0, 84.3] | 82.7 [75.8, 87.5] | 70.8 [64.9, 75.9] | 73.6 [62.3, 81.9] |

Counts (units / buildings): refl. bal.: 1,787 / 84 · refl. bal., non-glass: 1,544 / 83 · reflective recall: 360 / 79 · reflective recall, non-glass: 129 / 51

Majority baseline on the same cells (key only): refl. bal.: non_reflective 50.0 · refl. bal., non-glass: non_reflective 50.0

### S1-A2: reflectance without glass-keyed points

As S1-A, on the two-photo points.

| configuration | refl. bal. | refl. bal., non-glass | reflective recall | reflective recall, non-glass |
|---|---|---|---|---|
| claude-fable-5-2 | 88.6 [74.9, 93.8]† | 93.8 [64.9, 95.7]† | 90.0 [70.0, 95.9] | 100.0 [50.5, 99.5]†‡ |
| claude-sonnet-5-5 | 85.5 [70.9, 92.0] | 95.4 [65.8, 96.8]† | 80.0 [60.2, 89.9] | 100.0 [50.5, 99.5]†‡ |
| gemini-4-hydrogen | 78.5 [65.1, 88.0] | 95.2 [66.0, 96.8]† | 66.7 [48.1, 82.0] | 100.0 [50.5, 99.5]†‡ |
| gemini-4-neon | 79.7 [65.6, 88.7] | 94.6 [64.8, 96.3]† | 70.0 [51.4, 84.4] | 100.0 [50.5, 99.5]†‡ |
| glm46v_flash | 75.7 [60.8, 85.6] | 87.3 [56.7, 95.7] | 56.7 [38.8, 75.0] | 80.0 [30.9, 95.2] |
| glm46v_flash_think | 74.3 [61.1, 85.1] | 96.0 [66.5, 97.2]† | 56.7 [39.0, 75.5] | 100.0 [50.5, 99.5]†‡ |
| gpt-6.2-astra | 81.3 [68.3, 90.2] | 94.9 [65.9, 96.6]† | 73.3 [55.0, 87.2] | 100.0 [50.5, 99.5]†‡ |
| gpt-6.2-sol | 81.9 [68.6, 90.5] | 95.4 [66.2, 96.9]† | 73.3 [55.0, 87.2] | 100.0 [50.5, 99.5]†‡ |
| gpt-6.3-astra | 80.2 [66.3, 89.3] | 95.4 [65.5, 97.0]† | 70.0 [51.7, 84.5] | 100.0 [50.5, 99.5]†‡ |
| internvl35_14b | 56.1 [46.9, 68.6] | 69.5 [50.8, 91.3] | 13.3 [5.6, 38.2] | 40.0 [13.4, 83.6] |
| internvl35_14b_think | 57.0 [48.2, 68.3] | 78.7 [57.5, 96.1] | 16.7 [7.3, 38.4] | 60.0 [26.1, 93.9] |
| kimivl_a3b_instruct_freetext | 73.4 [57.7, 86.5] | 91.7 [58.9, 94.0]† | 63.3 [47.5, 84.5] | 100.0 [50.5, 99.5]†‡ |
| kimivl_a3b_thinking2506_freetext | 66.0 [52.4, 79.3] | 80.9 [53.6, 91.0] | 50.0 [32.9, 72.3] | 80.0 [35.9, 95.7] |
| llavaov15_8b | 59.9 [48.6, 72.0] | 76.5 [52.0, 91.8] | 26.7 [15.3, 48.5] | 60.0 [22.3, 88.2] |
| minicpmv47_35b_a3b_fp8 | 78.5 [65.4, 89.4] | 95.2 [65.8, 96.6]† | 66.7 [49.2, 85.3] | 100.0 [50.5, 99.5]†‡ |
| minicpmv47_35b_a3b_fp8_think | 79.4 [65.2, 89.0] | 94.6 [64.5, 96.0]† | 70.0 [51.9, 86.0] | 100.0 [50.5, 99.5]†‡ |
| molmo2_8b | 73.9 [57.4, 83.3] | 67.4 [40.9, 83.5] | 73.3 [49.9, 86.3] | 60.0 [16.4, 86.6] |
| ovis25_9b | 84.3 [67.4, 91.2] | 96.0 [64.9, 97.0]† | 76.7 [54.9, 88.0] | 100.0 [50.5, 99.5]†‡ |
| ovis25_9b_think | 82.7 [68.1, 91.3] | 94.6 [64.8, 96.4]† | 76.7 [57.2, 89.7] | 100.0 [50.5, 99.5]†‡ |
| qwen36_27b_fp8 | 75.8 [63.3, 86.1] | 84.4 [58.4, 94.1] | 63.3 [45.8, 79.9] | 80.0 [35.9, 95.7] |
| qwen36_27b_fp8_think | 73.1 [60.5, 84.5] | 83.3 [57.2, 93.1] | 60.0 [42.7, 78.8] | 80.0 [35.9, 95.7] |
| qwen36_35b_a3b_fp8 | 84.7 [70.6, 91.8] | 84.9 [58.0, 94.3] | 80.0 [61.1, 90.9] | 80.0 [35.9, 95.7] |
| qwen36_35b_a3b_fp8_think | 74.7 [61.8, 85.6] | 94.9 [65.8, 96.4]† | 60.0 [42.4, 78.3] | 100.0 [50.5, 99.5]†‡ |

Counts (units / buildings): refl. bal.: 218 / 23 · refl. bal., non-glass: 191 / 23 · reflective recall: 30 / 17 · reflective recall, non-glass: 5 / 4

Majority baseline on the same cells (key only): refl. bal.: non_reflective 50.0 · refl. bal., non-glass: non_reflective 50.0

### S1-P: without the plaster-or-drywall points

Plaster-or-drywall points are keyed by the painted-wall union (borderline: either band accepted); the heat-capacity number is scored against the union's range.

| configuration | thermal all | thermal all, without union | thermal, union only | in range | in range, without union | in range, union only |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 95.4 [93.3, 96.4] | 94.3 [91.3, 95.7] | 96.5 [90.7, 97.3]† | 88.5 [85.0, 90.8] | 81.3 [77.2, 85.5] | 96.0 [89.9, 96.8]† |
| claude-sonnet-5-5 | 93.0 [90.7, 94.3] | 91.6 [88.3, 93.3] | 94.6 [87.3, 95.7]† | 83.1 [79.2, 85.3] | 72.5 [67.3, 76.0] | 94.0 [87.0, 95.5]† |
| gemini-4-hydrogen | 94.7 [93.1, 95.9] | 93.1 [90.4, 94.9] | 96.3 [92.1, 97.3]† | 85.7 [83.1, 88.2] | 76.4 [72.5, 80.5] | 95.3 [90.6, 96.7]† |
| gemini-4-neon | 95.7 [94.3, 96.7] | 94.7 [92.4, 96.1] | 96.8 [93.9, 97.8] | 88.6 [86.2, 90.9] | 81.4 [77.9, 85.7] | 96.0 [92.6, 97.2] |
| glm46v_flash | 75.9 [72.7, 78.6] | 73.1 [68.3, 76.4] | 78.7 [73.9, 83.3] | 62.5 [60.1, 67.0]† | 48.9 [45.5, 54.0] | 76.5 [71.9, 81.7] |
| glm46v_flash_think | 86.4 [84.1, 88.3] | 80.4 [75.6, 83.6] | 92.5 [88.2, 94.1] | 74.3 [70.6, 77.2] | 58.5 [53.2, 62.7] | 90.6 [85.9, 92.8] |
| gpt-6.2-astra | 95.4 [93.4, 96.6] | 96.0 [93.4, 97.3] | 94.9 [89.7, 96.1]† | 89.0 [86.3, 91.4] | 83.4 [80.2, 87.5] | 94.7 [89.5, 96.0]† |
| gpt-6.2-sol | 95.3 [93.2, 96.4] | 95.4 [92.7, 96.8] | 95.1 [89.3, 96.3]† | 87.9 [84.7, 90.1] | 80.8 [76.4, 84.7] | 95.1 [89.1, 96.2]† |
| gpt-6.3-astra | 95.5 [93.3, 96.5] | 95.6 [92.7, 96.8] | 95.4 [90.9, 96.6]† | 89.1 [85.7, 91.2] | 83.4 [79.8, 87.2] | 95.0 [89.8, 96.1]† |
| internvl35_14b | 81.7 [77.5, 83.9] | 64.1 [56.8, 67.9] | 99.9 [96.5, 99.9]† | 61.7 [58.2, 65.5] | 24.7 [20.6, 30.9] | 99.7 [96.2, 99.8]† |
| internvl35_14b_think | 81.7 [78.8, 84.1] | 64.4 [59.1, 68.5] | 99.6 [95.5, 99.7]† | 62.8 [59.4, 66.3] | 28.5 [24.2, 33.9] | 98.1 [94.0, 98.8]† |
| kimivl_a3b_instruct_freetext | 81.6 [77.1, 83.7] | 63.7 [56.1, 67.4] | 100.0 [97.1, 100.0]†‡ | 27.0 [24.7, 30.5] | 53.2 [49.7, 60.2] | 0.0 [0.0, 2.9]†‡ |
| kimivl_a3b_thinking2506_freetext | 75.7 [73.2, 78.3] | 63.7 [59.6, 68.1] | 88.1 [85.0, 90.5] | 46.3 [43.5, 49.2] | 28.9 [25.5, 33.1] | 64.2 [59.9, 68.1] |
| llavaov15_8b | 73.2 [69.0, 75.7] | 74.7 [69.0, 78.2] | 71.6 [64.7, 75.4] | 42.9 [39.3, 47.1] | 31.9 [27.8, 36.3] | 54.3 [47.8, 60.3] |
| minicpmv47_35b_a3b_fp8 | 80.1 [75.8, 81.8] | 79.1 [72.5, 81.6] | 81.0 [74.9, 83.6] | 35.8 [33.1, 38.9] | 51.4 [47.4, 57.0] | 19.7 [16.5, 23.5] |
| minicpmv47_35b_a3b_fp8_think | 78.5 [75.2, 80.6] | 81.7 [75.7, 84.0] | 75.1 [71.2, 78.4] | 64.2 [61.2, 67.0] | 55.1 [50.3, 59.1] | 73.7 [69.8, 77.1] |
| molmo2_8b | 43.9 [40.6, 47.2] | 74.7 [70.5, 79.2] | 12.2 [9.4, 15.6] | 13.1 [10.2, 16.4] | 24.7 [19.6, 30.1] | 1.0 [0.5, 3.2]† |
| ovis25_9b | 76.0 [71.9, 78.1] | 73.4 [68.5, 77.2] | 78.7 [70.0, 80.7]† | 46.8 [41.7, 49.7] | 39.3 [34.9, 44.7] | 54.6 [45.4, 56.9]† |
| ovis25_9b_think | 72.3 [69.2, 74.6] | 76.3 [71.8, 79.5] | 68.2 [63.3, 71.5] | 47.6 [44.0, 50.4] | 43.8 [39.2, 47.5] | 51.6 [46.2, 55.5] |
| qwen36_27b_fp8 | 81.8 [77.4, 83.7] | 64.5 [57.7, 67.9] | 99.6 [95.2, 99.7]† | 70.8 [67.5, 74.9] | 56.5 [52.5, 62.1] | 85.6 [80.8, 89.0] |
| qwen36_27b_fp8_think | 88.1 [85.0, 89.8] | 84.4 [77.8, 86.6]† | 91.9 [87.5, 93.8] | 77.9 [74.3, 80.8] | 65.3 [59.9, 69.5] | 90.6 [85.8, 93.1] |
| qwen36_35b_a3b_fp8 | 48.6 [45.4, 51.8] | 83.5 [78.0, 86.3] | 12.6 [10.7, 18.0] | 31.8 [29.2, 35.1] | 51.2 [46.6, 56.8] | 11.9 [10.2, 17.3] |
| qwen36_35b_a3b_fp8_think | 86.9 [83.9, 88.5] | 83.8 [76.6, 85.4]† | 90.0 [85.5, 92.6] | 77.8 [74.3, 80.3] | 66.3 [61.1, 69.8] | 89.5 [85.3, 92.2] |

Counts (units / buildings): thermal all: 1,379 / 82 · thermal all, without union: 699 / 82 · thermal, union only: 680 / 73 · in range: 1,352–1,379 / 82 (by configuration) · in range, without union: 683–699 / 82 (by configuration) · in range, union only: 667–680 / 73 (by configuration)

Majority baseline on the same cells (key only): thermal all: low|medium 52.9 · thermal all, without union: medium|high 53.1 · thermal, union only: low|medium 100.0

### S1-P2: without the plaster-or-drywall points

As S1-P, on the two-photo points.

| configuration | thermal all | thermal all, without union | thermal, union only | in range | in range, without union | in range, union only |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 93.1 [86.2, 96.2] | 92.0 [83.2, 96.2] | 94.8 [75.7, 97.0]† | 78.2 [66.3, 84.0] | 68.0 [57.5, 78.2] | 94.8 [75.7, 97.0]† |
| claude-sonnet-5-5 | 89.1 [82.6, 93.1] | 88.8 [80.2, 94.0] | 89.6 [70.3, 94.6]† | 75.7 [66.7, 82.1] | 68.0 [58.3, 77.7] | 88.3 [69.2, 94.2] |
| gemini-4-hydrogen | 92.6 [85.7, 95.4] | 92.8 [84.6, 96.1] | 92.2 [75.7, 95.5]† | 76.2 [67.2, 81.9] | 70.4 [60.4, 79.5] | 85.7 [70.7, 91.2] |
| gemini-4-neon | 93.6 [87.3, 96.4] | 93.6 [85.4, 97.1] | 93.5 [76.1, 96.3]† | 79.2 [67.2, 84.8] | 70.4 [59.4, 80.7] | 93.5 [76.1, 96.3]† |
| glm46v_flash | 65.3 [55.9, 74.5] | 65.6 [53.1, 75.3] | 64.9 [48.7, 76.5] | 47.5 [39.1, 55.4] | 32.8 [24.7, 43.3] | 71.4 [54.2, 81.4] |
| glm46v_flash_think | 81.7 [74.4, 86.7] | 80.0 [70.7, 86.7] | 84.4 [62.2, 89.3]† | 70.8 [61.9, 77.7] | 64.0 [54.5, 74.5] | 81.8 [61.7, 87.6]† |
| gpt-6.2-astra | 92.1 [85.8, 95.0] | 93.6 [85.1, 96.7] | 89.6 [75.5, 93.9]† | 78.7 [67.3, 83.5] | 72.8 [60.8, 81.3] | 88.3 [73.2, 92.8]† |
| gpt-6.2-sol | 93.6 [87.0, 96.4] | 93.6 [85.0, 97.1] | 93.5 [78.3, 96.5]† | 78.2 [67.4, 84.1] | 68.8 [58.4, 78.9] | 93.5 [78.3, 96.5]† |
| gpt-6.3-astra | 94.1 [87.7, 96.4] | 95.2 [87.4, 97.5]† | 92.2 [75.7, 95.5]† | 78.7 [68.2, 84.0] | 70.4 [59.7, 79.2] | 92.2 [75.7, 95.5]† |
| internvl35_14b | 78.2 [71.1, 84.2] | 64.8 [55.4, 75.4] | 100.0 [87.2, 99.9]†‡ | 54.0 [42.9, 60.7] | 25.6 [18.2, 36.4] | 100.0 [87.2, 99.9]†‡ |
| internvl35_14b_think | 79.7 [72.8, 85.6] | 67.2 [58.1, 77.6] | 100.0 [87.2, 99.9]†‡ | 57.4 [49.0, 64.6] | 31.2 [23.8, 43.1] | 100.0 [87.2, 99.9]†‡ |
| kimivl_a3b_instruct_freetext | 78.2 [71.1, 84.2] | 64.8 [55.4, 75.4] | 100.0 [87.2, 99.9]†‡ | 18.8 [14.8, 30.0] | 30.4 [23.4, 42.4] | 0.0 [0.1, 12.8]†‡ |
| kimivl_a3b_thinking2506_freetext | 74.8 [67.1, 81.0] | 67.2 [57.0, 76.0] | 87.0 [73.4, 92.6] | 48.0 [39.6, 56.9] | 35.8 [27.2, 48.0] | 68.5 [54.2, 81.4] |
| llavaov15_8b | 79.2 [72.7, 86.0] | 75.2 [66.7, 84.0] | 85.7 [70.6, 92.5] | 59.4 [51.0, 66.9] | 44.0 [35.0, 55.2] | 84.4 [69.5, 92.0] |
| minicpmv47_35b_a3b_fp8 | 84.2 [75.7, 88.5] | 84.8 [75.0, 90.5] | 83.1 [65.8, 88.9] | 29.2 [23.7, 39.6] | 36.8 [28.8, 49.9] | 16.9 [10.6, 33.3] |
| minicpmv47_35b_a3b_fp8_think | 80.2 [73.4, 86.2] | 87.2 [78.3, 92.6] | 68.8 [54.7, 78.5] | 61.9 [54.1, 69.7] | 57.6 [48.5, 67.8] | 68.8 [54.7, 78.5] |
| molmo2_8b | 38.6 [31.8, 48.8] | 62.4 [50.7, 72.2] | 0.0 [0.1, 12.8]†‡ | 21.3 [15.4, 29.8] | 34.4 [24.3, 45.4] | 0.0 [0.1, 12.8]†‡ |
| ovis25_9b | 73.3 [65.8, 79.8] | 73.6 [64.0, 81.0] | 72.7 [58.4, 81.8] | 47.5 [39.4, 55.8] | 48.0 [38.1, 58.1] | 46.8 [33.7, 59.4] |
| ovis25_9b_think | 74.3 [66.3, 80.0] | 72.0 [62.5, 79.5] | 77.9 [59.0, 84.9] | 48.0 [40.5, 55.5] | 42.4 [34.2, 53.4] | 57.1 [40.0, 67.2] |
| qwen36_27b_fp8 | 80.7 [73.4, 86.0] | 68.8 [59.0, 77.9] | 100.0 [87.2, 99.9]†‡ | 50.5 [40.9, 60.5] | 40.8 [31.2, 54.1] | 66.2 [52.1, 77.5] |
| qwen36_27b_fp8_think | 89.1 [79.5, 92.4] | 89.6 [79.7, 93.5] | 88.3 [67.1, 91.9]† | 70.8 [61.1, 77.0] | 65.6 [55.4, 74.4] | 79.2 [60.8, 85.6] |
| qwen36_35b_a3b_fp8 | 59.4 [52.9, 70.1] | 87.2 [78.7, 92.8] | 14.3 [8.5, 28.1] | 33.7 [27.1, 43.3] | 46.4 [35.9, 58.2] | 13.0 [7.6, 26.7] |
| qwen36_35b_a3b_fp8_think | 84.7 [77.4, 89.1] | 85.6 [76.1, 91.1] | 83.1 [67.1, 89.1] | 73.7 [63.4, 79.6] | 65.8 [55.1, 75.0] | 86.5 [69.6, 91.5]† |

Counts (units / buildings): thermal all: 202 / 23 · thermal all, without union: 125 / 23 · thermal, union only: 77 / 17 · in range: 194–202 / 23 (by configuration) · in range, without union: 120–125 / 23 (by configuration) · in range, union only: 73–77 / 17 (by configuration)

Majority baseline on the same cells (key only): thermal all: low|medium 53.5 · thermal all, without union: high 31.2 · thermal, union only: low|medium 100.0

