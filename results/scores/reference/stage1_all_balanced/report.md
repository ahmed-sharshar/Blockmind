# BLOCKMIND final scores

Split: **test** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 and agreement in scores.json).


## S1-A

| configuration | material | material bal. | acc answered | coverage | lam.+plastic | original key | eyes-off | reflectance bal. | reflective recall |
|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 56.9 [44.7, 76.2]† | 56.9 [44.7, 76.2]† | 84.1 [80.1, 85.8] | 99.8 | 60.9 [48.2, 78.3]† | 58.3 [45.0, 77.0]† | 66.4 [44.7, 83.9]† | 83.7 [79.6, 86.5] | 79.7 [74.1, 83.5] |
| claude-sonnet-5-5 | 54.4 [43.0, 73.6]† | 54.4 [43.0, 73.6]† | 84.1 [80.1, 85.9] | 99.8 | 59.0 [46.5, 76.3]† | 55.7 [43.2, 74.4]† | 58.9 [41.1, 80.7]† | 81.1 [76.8, 84.2] | 70.6 [64.5, 75.5] |
| gemini-4-hydrogen | 56.7 [44.1, 75.8]† | 56.7 [44.1, 75.8]† | 84.8 [81.5, 86.5] | 98.7 | 60.7 [47.6, 77.8]† | 58.1 [44.5, 76.6]† | 61.2 [41.1, 82.0]† | 76.5 [72.1, 79.8] | 61.7 [55.2, 66.9] |
| gemini-4-neon | 57.3 [45.1, 76.4]† | 57.3 [45.1, 76.4]† | 85.4 [81.7, 87.0] | 99.3 | 61.2 [48.7, 78.4]† | 58.6 [45.4, 77.1]† | 61.8 [42.0, 82.4]† | 78.2 [74.0, 81.5] | 66.4 [60.3, 71.5] |
| glm46v_flash | 48.2 [36.3, 68.0]† | 48.2 [36.3, 68.0]† | 76.0 [72.4, 78.0] | 99.9 | 50.6 [38.8, 68.7]† | 47.6 [35.8, 68.2]† | 51.1 [33.4, 75.4]† | 71.1 [66.8, 74.3] | 45.3 [38.3, 50.9] |
| glm46v_flash_think | 50.5 [38.9, 71.0]† | 50.5 [38.9, 71.0]† | 79.5 [76.1, 81.7] | 99.8 | 53.9 [41.9, 72.6]† | 51.1 [38.7, 71.5]† | 56.5 [37.2, 78.8]† | 73.3 [68.7, 76.3] | 51.1 [43.8, 56.2] |
| gpt-6.2-astra | 58.2 [46.2, 77.2]† | 58.2 [46.2, 77.2]† | 85.8 [82.4, 87.5] | 99.7 | 62.3 [49.8, 79.3]† | 59.6 [46.5, 78.0]† | 65.0 [44.3, 83.4]† | 83.8 [80.2, 86.6] | 74.7 [69.3, 79.0] |
| gpt-6.2-sol | 59.5 [45.9, 77.8]† | 59.5 [45.9, 77.8]† | 85.1 [81.6, 87.0] | 99.6 | 62.8 [49.2, 79.6]† | 60.8 [46.2, 78.6]† | 63.1 [41.7, 83.0] | 80.8 [76.3, 83.9] | 69.7 [63.1, 74.5] |
| gpt-6.3-astra | 57.4 [45.3, 76.6]† | 57.4 [45.3, 76.6]† | 85.2 [81.7, 87.0] | 99.4 | 61.3 [48.9, 78.7]† | 58.7 [45.7, 77.4]† | 62.7 [42.9, 82.9]† | 81.7 [78.0, 84.7] | 70.3 [64.8, 75.1] |
| internvl35_14b | 40.3 [31.2, 61.9]† | 40.3 [31.2, 61.9]† | 69.4 [66.0, 72.4] | 99.4 | 40.9 [32.4, 61.8]† | 41.2 [31.4, 62.7]† | 49.4 [31.7, 70.2]† | 60.7 [57.1, 63.7] | 23.1 [17.7, 28.6] |
| internvl35_14b_think | 43.2 [33.3, 64.8]† | 43.2 [33.3, 64.8]† | 73.6 [70.5, 76.5] | 99.1 | 43.6 [34.4, 64.4]† | 44.2 [33.5, 65.5]† | 53.5 [34.3, 73.8]† | 62.9 [59.3, 66.0] | 28.6 [23.2, 34.2] |
| kimivl_a3b_instruct_freetext | 29.2 [22.5, 50.4]† | 29.2 [22.5, 50.4]† | 53.3 [50.1, 56.8] | 100.0 | 31.6 [24.4, 51.1]† | 30.0 [22.7, 51.1]† | 27.1 [20.5, 57.6]† | 65.5 [58.9, 69.2]† | 48.3 [39.7, 53.3] |
| kimivl_a3b_thinking2506_freetext | 34.8 [26.1, 56.0]† | 34.8 [26.1, 56.0]† | 61.5 [58.3, 64.4] | 99.8 | 37.9 [28.3, 57.5]† | 35.7 [26.4, 56.8]† | 42.5 [28.8, 68.0]† | 69.7 [64.9, 73.5] | 59.4 [53.2, 64.8] |
| llavaov15_8b | 23.1 [16.0, 43.9]† | 23.1 [16.0, 43.9]† | 51.6 [48.6, 54.5] | 99.9 | 24.2 [17.1, 43.2]† | 23.6 [16.1, 44.7]† | 28.1 [16.8, 54.5]† | 59.1 [54.4, 62.1] | 24.7 [18.8, 29.3] |
| minicpmv47_35b_a3b_fp8 | 50.5 [38.1, 70.8]† | 50.5 [38.1, 70.8]† | 76.9 [73.1, 78.8] | 99.7 | 53.1 [40.7, 71.8]† | 52.2 [38.6, 71.6]† | 55.6 [36.6, 78.1]† | 77.6 [73.0, 81.5] | 62.2 [55.2, 68.7] |
| minicpmv47_35b_a3b_fp8_think | 52.2 [40.0, 72.1]† | 52.2 [40.0, 72.1]† | 78.2 [74.5, 80.0] | 99.7 | 55.8 [43.2, 73.8]† | 53.5 [40.4, 72.9]† | 62.8 [41.9, 81.2]† | 77.9 [73.1, 81.6] | 64.7 [57.5, 70.5] |
| molmo2_8b | 38.7 [28.9, 58.7]† | 38.7 [28.9, 58.7]† | 62.8 [59.0, 65.3] | 100.0 | 41.6 [31.4, 59.7]† | 38.1 [28.2, 58.6]† | 43.5 [27.6, 68.7]† | 73.8 [68.1, 77.3] | 63.1 [54.5, 67.1] |
| ovis25_9b | 39.6 [29.7, 60.7]† | 39.6 [29.7, 60.7]† | 71.5 [68.3, 74.1] | 100.0 | 39.7 [30.8, 60.3]† | 40.9 [30.0, 61.5]† | 42.3 [27.6, 68.1]† | 71.5 [66.2, 74.6] | 48.1 [39.5, 53.0] |
| ovis25_9b_think | 49.2 [37.9, 69.7]† | 49.2 [37.9, 69.7]† | 77.7 [74.5, 79.9] | 99.9 | 51.7 [40.5, 70.6]† | 50.2 [37.9, 70.3]† | 61.6 [40.3, 79.9]† | 77.7 [73.3, 80.9] | 62.5 [55.7, 67.5] |
| qwen36_27b_fp8 | 52.8 [40.5, 72.9]† | 52.8 [40.5, 72.9]† | 82.2 [78.2, 84.5] | 99.9 | 55.6 [43.3, 74.0]† | 53.8 [40.8, 73.7]† | 64.1 [41.6, 82.6]† | 71.9 [67.4, 75.8] | 51.4 [44.7, 57.8] |
| qwen36_27b_fp8_think | 52.4 [41.1, 73.0]† | 52.4 [41.1, 73.0]† | 80.4 [77.2, 82.5] | 99.4 | 56.2 [44.5, 75.3]† | 53.7 [41.4, 73.8]† | 63.7 [42.3, 82.0]† | 78.0 [73.8, 81.6] | 66.4 [60.4, 71.8] |
| qwen36_35b_a3b_fp8 | 52.5 [40.7, 72.7]† | 52.5 [40.7, 72.7]† | 80.4 [77.4, 82.4] | 100.0 | 55.2 [43.5, 73.8]† | 54.1 [41.2, 73.4]† | 57.0 [38.4, 79.1]† | 80.6 [75.4, 83.4] | 66.9 [58.5, 71.6] |
| qwen36_35b_a3b_fp8_think | 53.2 [42.0, 73.1]† | 53.2 [42.0, 73.1]† | 81.0 [77.8, 82.9] | 99.6 | 56.8 [45.3, 74.9]† | 54.1 [42.3, 73.9]† | 63.8 [43.2, 82.2]† | 81.1 [77.0, 84.3] | 70.8 [64.9, 75.9] |

Counts (units / buildings): material, material bal., acc answered, coverage, lam.+plastic: 1,748 / 84 · original key: 1,612 / 84 · eyes-off: 733 / 68 · reflectance bal.: 1,787 / 84 · reflective recall: 360 / 79

Baselines on the same cells (key only): material: majority (plaster or drywall) 7.7, balanced 7.7; frequency guessing 7.7, balanced 7.7 · reflectance: majority (non_reflective) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0

## S1-A2

| configuration | material | material bal. | acc answered | coverage | lam.+plastic | original key | eyes-off | reflectance bal. | reflective recall |
|---|---|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 77.6 [43.5, 90.7]† | 77.6 [43.5, 90.7]† | 83.6 [75.0, 88.4] | 99.5 | 77.6 [43.5, 90.7]† | 73.2 [36.2, 90.4]† | 62.0 [22.5, 92.3]† | 88.6 [74.9, 93.8]† | 90.0 [70.0, 95.9] |
| claude-sonnet-5-5 | 79.5 [44.6, 91.8]† | 79.5 [44.6, 91.8]† | 85.1 [76.7, 90.3] | 99.5 | 79.5 [44.6, 91.8]† | 74.8 [36.9, 91.3]† | 62.0 [22.5, 92.3]† | 85.5 [70.9, 92.0] | 80.0 [60.2, 89.9] |
| gemini-4-hydrogen | 80.2 [46.2, 93.3]† | 80.2 [46.2, 93.3]† | 87.3 [80.6, 91.5] | 97.5 | 80.2 [46.2, 93.3]† | 75.5 [38.5, 92.7]† | 66.0 [25.2, 93.8]† | 78.5 [65.1, 88.0] | 66.7 [48.1, 82.0] |
| gemini-4-neon | 82.2 [48.2, 93.5]† | 82.2 [48.2, 93.5]† | 89.9 [80.6, 93.9] | 98.5 | 82.2 [48.2, 93.5]† | 77.2 [40.1, 92.8]† | 66.0 [25.2, 93.8]† | 79.7 [65.6, 88.7] | 70.0 [51.4, 84.4] |
| glm46v_flash | 62.6 [36.0, 85.1]† | 62.6 [36.0, 85.1]† | 76.7 [69.4, 83.0] | 100.0 | 62.6 [36.0, 85.1]† | 57.6 [28.2, 84.4]† | 55.3 [19.8, 91.1] | 75.7 [60.8, 85.6] | 56.7 [38.8, 75.0] |
| glm46v_flash_think | 64.4 [37.2, 85.0]† | 64.4 [37.2, 85.0]† | 78.2 [70.3, 85.0] | 100.0 | 64.4 [37.2, 85.0]† | 59.5 [29.5, 84.3]† | 66.0 [25.2, 93.8]† | 74.3 [61.1, 85.1] | 56.7 [39.0, 75.5] |
| gpt-6.2-astra | 76.7 [45.9, 91.2]† | 76.7 [45.9, 91.2]† | 86.1 [78.4, 90.7] | 99.5 | 76.7 [45.9, 91.2]† | 72.0 [38.3, 90.7]† | 62.0 [22.5, 92.3]† | 81.3 [68.3, 90.2] | 73.3 [55.0, 87.2] |
| gpt-6.2-sol | 82.2 [46.9, 93.3]† | 82.2 [46.9, 93.3]† | 87.1 [78.5, 92.4] | 99.5 | 82.2 [46.9, 93.3]† | 71.9 [38.5, 90.5]† | 76.0 [29.2, 95.5]† | 81.9 [68.6, 90.5] | 73.3 [55.0, 87.2] |
| gpt-6.3-astra | 75.8 [45.5, 90.8]† | 75.8 [45.5, 90.8]† | 87.1 [80.1, 91.2] | 99.5 | 75.8 [45.5, 90.8]† | 70.8 [37.4, 90.1]† | 62.0 [22.5, 92.3]† | 80.2 [66.3, 89.3] | 70.0 [51.7, 84.5] |
| internvl35_14b | 37.5 [21.7, 70.5]† | 37.5 [21.7, 70.5]† | 60.0 [51.0, 67.3] | 99.0 | 37.5 [21.7, 70.5]† | 37.7 [15.7, 70.5]† | 47.0 [16.8, 87.4]† | 56.1 [46.9, 68.6] | 13.3 [5.6, 38.2] |
| internvl35_14b_think | 43.9 [27.5, 76.3]† | 43.9 [27.5, 76.3]† | 67.3 [58.8, 74.6] | 100.0 | 43.9 [27.5, 76.3]† | 44.6 [22.2, 76.6]† | 45.3 [18.1, 87.1]† | 57.0 [48.2, 68.3] | 16.7 [7.3, 38.4] |
| kimivl_a3b_instruct_freetext | 42.7 [25.9, 72.6]† | 42.7 [25.9, 72.6]† | 55.9 [48.2, 64.7] | 100.0 | 42.7 [25.9, 72.6]† | 46.5 [23.9, 75.2]† | 66.0 [25.2, 93.8]† | 73.4 [57.7, 86.5] | 63.3 [47.5, 84.5] |
| kimivl_a3b_thinking2506_freetext | 47.6 [24.3, 76.1]† | 47.6 [24.3, 76.1]† | 62.2 [52.5, 69.5] | 97.0 | 47.6 [24.3, 76.1]† | 49.2 [20.7, 77.1]† | 61.0 [21.3, 92.9]† | 66.0 [52.4, 79.3] | 50.0 [32.9, 72.3] |
| llavaov15_8b | 29.2 [16.0, 65.2]† | 29.2 [16.0, 65.2]† | 53.0 [44.7, 60.8] | 100.0 | 29.2 [16.0, 65.2]† | 24.9 [10.2, 65.2]† | 28.7 [9.3, 83.5]† | 59.9 [48.6, 72.0] | 26.7 [15.3, 48.5] |
| minicpmv47_35b_a3b_fp8 | 63.4 [34.4, 82.8]† | 63.4 [34.4, 82.8]† | 73.8 [66.2, 80.5] | 100.0 | 63.4 [34.4, 82.8]† | 58.2 [26.9, 82.1]† | 72.0 [26.4, 94.0]† | 78.5 [65.4, 89.4] | 66.7 [49.2, 85.3] |
| minicpmv47_35b_a3b_fp8_think | 56.3 [35.6, 83.7]† | 56.3 [35.6, 83.7]† | 76.6 [68.6, 82.1] | 99.5 | 56.3 [35.6, 83.7]† | 51.5 [28.4, 83.2]† | 86.0 [28.1, 96.8]† | 79.4 [65.2, 89.0] | 70.0 [51.9, 86.0] |
| molmo2_8b | 52.0 [25.2, 75.6]† | 52.0 [25.2, 75.6]† | 57.9 [47.8, 67.5] | 100.0 | 52.0 [25.2, 75.6]† | 48.0 [18.9, 75.4]† | 71.3 [20.6, 91.9]† | 73.9 [57.4, 83.3] | 73.3 [49.9, 86.3] |
| ovis25_9b | 61.1 [32.6, 82.0]† | 61.1 [32.6, 82.0]† | 70.8 [62.3, 77.1] | 100.0 | 61.1 [32.6, 82.0]† | 61.5 [27.1, 82.1]† | 66.0 [25.2, 93.8]† | 84.3 [67.4, 91.2] | 76.7 [54.9, 88.0] |
| ovis25_9b_think | 69.6 [36.9, 85.2]† | 69.6 [36.9, 85.2]† | 74.3 [66.5, 80.7] | 100.0 | 69.6 [36.9, 85.2]† | 70.2 [32.0, 85.5]† | 72.0 [26.4, 94.0]† | 82.7 [68.1, 91.3] | 76.7 [57.2, 89.7] |
| qwen36_27b_fp8 | 70.1 [40.8, 87.3]† | 70.1 [40.8, 87.3]† | 81.7 [74.3, 86.7] | 100.0 | 70.1 [40.8, 87.3]† | 65.1 [33.6, 86.7]† | 76.0 [29.2, 95.5]† | 75.8 [63.3, 86.1] | 63.3 [45.8, 79.9] |
| qwen36_27b_fp8_think | 69.3 [39.6, 86.3]† | 69.3 [39.6, 86.3]† | 81.6 [73.1, 86.5] | 99.5 | 69.3 [39.6, 86.3]† | 64.4 [32.0, 85.7]† | 76.0 [29.2, 95.5]† | 73.1 [60.5, 84.5] | 60.0 [42.7, 78.8] |
| qwen36_35b_a3b_fp8 | 62.3 [38.4, 86.5]† | 62.3 [38.4, 86.5]† | 78.7 [71.6, 85.5] | 100.0 | 62.3 [38.4, 86.5]† | 57.1 [30.4, 85.7] | 76.0 [29.2, 95.5]† | 84.7 [70.6, 91.8] | 80.0 [61.1, 90.9] |
| qwen36_35b_a3b_fp8_think | 70.4 [40.3, 87.5]† | 70.4 [40.3, 87.5]† | 81.3 [73.4, 86.4] | 98.0 | 70.4 [40.3, 87.5]† | 66.0 [33.1, 87.2]† | 96.0 [32.0, 98.5]† | 74.7 [61.8, 85.6] | 60.0 [42.4, 78.3] |

Counts (units / buildings): material, material bal., acc answered, coverage, lam.+plastic: 202 / 23 · original key: 127 / 23 · eyes-off: 15 / 10 · reflectance bal.: 218 / 23 · reflective recall: 30 / 17

Baselines on the same cells (key only): material: majority (plaster or drywall) 11.1, balanced 11.1; frequency guessing 10.9, balanced 10.9 · reflectance: majority (non_reflective) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1

## S1-P

| configuration | thermal (clear-cut) | thermal bal. | thermal all | coverage | porosity bal. | in range |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 90.1 [73.3, 94.0]† | 90.1 [73.3, 94.0]† | 93.0 [81.1, 95.6]† | 100.0 | 80.8 [74.5, 85.1] | 85.6 [78.5, 89.5]† |
| claude-sonnet-5-5 | 84.4 [67.1, 89.7]† | 84.4 [67.1, 89.7]† | 89.2 [76.6, 92.8]† | 100.0 | 77.7 [72.1, 82.8] | 69.8 [61.3, 74.6] |
| gemini-4-hydrogen | 84.8 [70.6, 92.2]† | 84.8 [70.6, 92.2]† | 89.5 [79.4, 94.3]† | 99.6 | 80.9 [75.5, 85.3] | 79.4 [71.9, 84.2] |
| gemini-4-neon | 90.7 [74.9, 94.7]† | 90.7 [74.9, 94.7]† | 93.4 [82.7, 96.1]† | 100.0 | 83.6 [77.5, 87.7] | 83.3 [76.9, 87.9] |
| glm46v_flash | 49.6 [34.8, 57.0] | 49.6 [34.8, 57.0] | 64.0 [53.3, 69.8] | 100.0 | 48.8 [40.4, 53.1] | 43.3 [41.0, 49.8]† |
| glm46v_flash_think | 62.5 [45.5, 71.6] | 62.5 [45.5, 71.6] | 74.8 [62.9, 80.9]† | 100.0 | 76.4 [69.2, 81.1] | 50.6 [47.4, 55.5]† |
| gpt-6.2-astra | 92.1 [77.0, 95.9]† | 92.1 [77.0, 95.9]† | 94.1 [83.2, 96.6]† | 100.0 | 81.0 [74.9, 86.5] | 82.8 [76.1, 87.3] |
| gpt-6.2-sol | 91.8 [76.1, 95.5]† | 91.8 [76.1, 95.5]† | 93.8 [82.4, 96.3]† | 100.0 | 80.7 [74.6, 86.2] | 78.5 [70.3, 83.2] |
| gpt-6.3-astra | 91.7 [75.3, 95.3]† | 91.7 [75.3, 95.3]† | 93.8 [82.5, 96.3]† | 100.0 | 82.2 [75.7, 87.0] | 85.0 [77.9, 89.0] |
| internvl35_14b | 34.0 [27.6, 38.6]† | 34.0 [27.6, 38.6]† | 60.4 [55.1, 63.1]† | 100.0 | 31.3 [27.6, 36.0] | 33.4 [32.3, 37.1]† |
| internvl35_14b_think | 41.2 [32.2, 47.8]† | 41.2 [32.2, 47.8]† | 63.3 [56.6, 67.8]† | 100.0 | 40.2 [35.5, 47.5] | 35.0 [33.4, 38.6]† |
| kimivl_a3b_instruct_freetext | 33.3 [27.2, 36.9]† | 33.3 [27.2, 36.9]† | 60.0 [55.0, 62.1]† | 100.0 | 1.7 [0.9, 6.3]† | 25.5 [23.3, 32.2]† |
| kimivl_a3b_thinking2506_freetext | 42.8 [31.9, 55.8] | 42.8 [31.9, 55.8] | 60.2 [52.1, 69.1] | 97.1 | 58.1 [48.7, 64.1] | 30.4 [26.8, 36.6]† |
| llavaov15_8b | 51.9 [38.0, 57.8]† | 51.9 [38.0, 57.8]† | 65.4 [54.9, 69.6]† | 100.0 | 46.8 [41.3, 49.4]† | 27.5 [23.3, 33.2]† |
| minicpmv47_35b_a3b_fp8 | 54.9 [40.3, 60.9] | 54.9 [40.3, 60.9] | 69.1 [58.4, 73.1]† | 100.0 | 59.3 [52.7, 66.6] | 30.0 [27.1, 34.9]† |
| minicpmv47_35b_a3b_fp8_think | 63.5 [48.1, 69.3]† | 63.5 [48.1, 69.3]† | 73.2 [62.4, 77.4]† | 100.0 | 71.3 [63.6, 76.1] | 46.3 [42.4, 52.0] |
| molmo2_8b | 39.3 [30.9, 49.4] | 39.3 [30.9, 49.4] | 46.0 [39.7, 52.5] | 100.0 | 50.0 [48.5, 52.2]† | 13.8 [10.4, 17.9] |
| ovis25_9b | 48.0 [34.5, 56.1] | 48.0 [34.5, 56.1] | 64.4 [53.9, 69.6]† | 100.0 | 49.3 [42.3, 52.4]† | 31.7 [27.2, 36.7] |
| ovis25_9b_think | 58.0 [43.3, 65.2] | 58.0 [43.3, 65.2] | 67.7 [57.1, 72.9]† | 100.0 | 48.2 [40.7, 55.2] | 32.8 [29.0, 37.6] |
| qwen36_27b_fp8 | 37.0 [29.0, 41.2]† | 37.0 [29.0, 41.2]† | 61.6 [55.1, 64.4]† | 100.0 | 63.7 [58.8, 72.9] | 50.0 [46.9, 55.1]† |
| qwen36_27b_fp8_think | 66.4 [48.9, 72.8]† | 66.4 [48.9, 72.8]† | 78.0 [65.8, 82.2]† | 95.7 | 60.9 [52.0, 66.4] | 56.3 [51.0, 62.2] |
| qwen36_35b_a3b_fp8 | 66.8 [52.3, 73.6]† | 66.8 [52.3, 73.6]† | 63.2 [53.1, 68.2]† | 100.0 | 61.3 [54.2, 68.5] | 27.7 [24.7, 33.4]† |
| qwen36_35b_a3b_fp8_think | 67.7 [53.4, 72.3]† | 67.7 [53.4, 72.3]† | 78.2 [67.9, 81.6]† | 96.8 | 68.6 [62.2, 74.6] | 55.7 [51.4, 60.8] |

Counts (units / buildings): thermal (clear-cut), thermal bal., coverage: 279 / 70 · thermal all: 1,379 / 82 · porosity bal.: 567 / 78 · in range: 1,352–1,379 / 82 (by configuration)

Baselines on the same cells (key only): thermal_mass: majority (high) 33.3, balanced 33.3; frequency guessing 33.4, balanced 33.4 · porosity: majority (non-porous) 50.0, balanced 50.0; frequency guessing 50.0, balanced 50.0

## S1-P2

| configuration | thermal (clear-cut) | thermal bal. | thermal all | coverage | porosity bal. | in range |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 88.5 [52.4, 95.4]† | 88.5 [52.4, 95.4]† | 92.2 [65.1, 96.6]† | 100.0 | 80.8 [65.5, 89.3]† | 74.1 [49.8, 85.7] |
| claude-sonnet-5-5 | 80.1 [45.7, 93.0]† | 80.1 [45.7, 93.0]† | 86.2 [59.7, 94.6]† | 100.0 | 74.2 [57.7, 84.9] | 55.2 [42.1, 76.3] |
| gemini-4-hydrogen | 87.4 [52.2, 94.5]† | 87.4 [52.2, 94.5]† | 91.1 [64.8, 95.8]† | 100.0 | 80.6 [64.1, 89.8]† | 65.0 [48.0, 84.6] |
| gemini-4-neon | 89.3 [53.3, 95.6]† | 89.3 [53.3, 95.6]† | 92.7 [65.9, 96.7]† | 100.0 | 84.5 [70.1, 91.6]† | 75.0 [51.0, 86.7] |
| glm46v_flash | 36.1 [20.1, 66.0]† | 36.1 [20.1, 66.0]† | 52.0 [34.9, 73.3]† | 100.0 | 57.6 [43.1, 68.4] | 31.8 [23.8, 53.5]† |
| glm46v_flash_think | 46.6 [26.3, 71.8]† | 46.6 [26.3, 71.8]† | 65.2 [46.9, 81.3]† | 100.0 | 79.5 [63.0, 88.8] | 47.0 [38.6, 67.6]† |
| gpt-6.2-astra | 91.0 [52.1, 96.1]† | 91.0 [52.1, 96.1]† | 92.8 [64.6, 96.5]† | 100.0 | 81.7 [65.4, 89.6]† | 67.1 [48.6, 83.5] |
| gpt-6.2-sol | 90.2 [51.8, 95.6]† | 90.2 [51.8, 95.6]† | 93.0 [65.2, 96.7]† | 100.0 | 79.8 [63.2, 88.4]† | 57.1 [43.5, 77.5] |
| gpt-6.3-astra | 91.9 [55.3, 96.7]† | 91.9 [55.3, 96.7]† | 93.8 [66.7, 97.1]† | 100.0 | 79.8 [63.0, 88.4]† | 66.4 [45.5, 81.2] |
| internvl35_14b | 33.3 [23.4, 54.9]† | 33.3 [23.4, 54.9]† | 60.0 [49.3, 72.9]† | 100.0 | 37.9 [30.7, 49.4]† | 29.9 [22.5, 50.8]† |
| internvl35_14b_think | 35.9 [24.6, 59.6]† | 35.9 [24.6, 59.6]† | 61.5 [50.0, 75.7]† | 100.0 | 36.7 [26.6, 50.4] | 31.4 [27.9, 50.2]† |
| kimivl_a3b_instruct_freetext | 33.3 [23.4, 54.9]† | 33.3 [23.4, 54.9]† | 60.0 [49.3, 72.9]† | 100.0 | 7.1 [2.7, 21.4]† | 16.6 [13.2, 42.5]† |
| kimivl_a3b_thinking2506_freetext | 39.8 [18.9, 68.3] | 39.8 [18.9, 68.3] | 58.3 [40.1, 78.0] | 100.0 | 69.2 [49.5, 79.4]† | 33.8 [23.4, 56.0]† |
| llavaov15_8b | 46.2 [32.2, 70.2]† | 46.2 [32.2, 70.2]† | 65.3 [52.0, 80.8]† | 100.0 | 47.0 [38.2, 55.1]† | 35.8 [29.4, 57.0]† |
| minicpmv47_35b_a3b_fp8 | 61.8 [34.9, 84.0] | 61.8 [34.9, 84.0] | 73.6 [52.1, 87.9]† | 100.0 | 55.2 [42.0, 66.7] | 23.3 [17.6, 46.1]† |
| minicpmv47_35b_a3b_fp8_think | 60.1 [34.3, 82.2] | 60.1 [34.3, 82.2] | 71.4 [51.2, 86.1]† | 98.2 | 72.7 [58.7, 83.3] | 45.1 [34.3, 65.7] |
| molmo2_8b | 36.1 [29.0, 64.7]† | 36.1 [29.0, 64.7]† | 41.7 [34.9, 60.8]† | 100.0 | 50.0 [43.9, 56.5]† | 19.5 [14.4, 41.2]† |
| ovis25_9b | 41.9 [24.4, 70.1]† | 41.9 [24.4, 70.1]† | 59.8 [44.2, 78.1]† | 100.0 | 54.4 [39.9, 64.4]† | 32.7 [24.9, 54.3]† |
| ovis25_9b_think | 39.7 [21.5, 65.4]† | 39.7 [21.5, 65.4]† | 60.1 [43.3, 76.5]† | 100.0 | 42.2 [28.4, 59.4] | 29.9 [23.1, 52.2]† |
| qwen36_27b_fp8 | 43.4 [25.7, 65.0] | 43.4 [25.7, 65.0] | 66.1 [50.6, 79.0]† | 100.0 | 50.5 [39.0, 62.8] | 35.3 [26.5, 57.2]† |
| qwen36_27b_fp8_think | 61.8 [31.8, 81.5] | 61.8 [31.8, 81.5] | 75.4 [51.9, 87.7]† | 100.0 | 68.8 [52.1, 78.8] | 46.6 [38.1, 66.3]† |
| qwen36_35b_a3b_fp8 | 71.0 [40.7, 88.9] | 71.0 [40.7, 88.9] | 69.1 [46.8, 82.8]† | 100.0 | 49.0 [37.7, 62.7] | 26.3 [19.6, 48.4]† |
| qwen36_35b_a3b_fp8_think | 65.9 [35.8, 85.9] | 65.9 [35.8, 85.9] | 76.2 [52.3, 89.5] | 96.4 | 69.8 [53.8, 80.8] | 53.4 [39.9, 74.2] |

Counts (units / buildings): thermal (clear-cut), thermal bal., coverage: 56 / 20 · thermal all: 202 / 23 · porosity bal.: 113 / 22 · in range: 194–202 / 23 (by configuration)

Baselines on the same cells (key only): thermal_mass: majority (high) 33.3, balanced 33.3; frequency guessing 33.5, balanced 33.5 · porosity: majority (non-porous) 50.0, balanced 50.0; frequency guessing 49.8, balanced 49.8

## Pre-specified comparisons (each configuration vs the reference; Holm)

| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |
|---|---|---|---|---|---|---|---|---|
| S1-A | material balanced accuracy (15 options) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +4.7 [-14.5, +24.1] | 0.575 | 1.000 | [-0.4, +9.8] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +2.2 [-16.5, +21.7] | 0.750 | 1.000 | [-3.3, +7.3] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +4.5 [-14.1, +22.7] | 0.591 | 1.000 | [+0.2, +8.6] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +5.1 [-13.6, +23.4] | 0.548 | 1.000 | [+0.8, +9.4] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -4.0 [-23.7, +15.5] | 0.639 | 1.000 | [-9.9, +3.2] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | -1.7 [-19.7, +17.2] | 0.863 | 1.000 | [-6.0, +2.9] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +6.0 [-12.8, +24.2] | 0.500 | 1.000 | [+2.0, +10.3] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +7.3 [-11.6, +25.8] | 0.423 | 1.000 | [+2.6, +12.1] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +5.2 [-13.3, +23.6] | 0.529 | 1.000 | [+1.1, +9.3] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -11.9 [-29.9, +8.8] | 0.275 | 1.000 | [-17.7, -4.4] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -9.0 [-27.7, +11.2] | 0.401 | 1.000 | [-14.9, -1.3] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -23.1 [-40.5, -0.5] | 0.045 | 1.000 | [-29.2, -17.9] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -17.5 [-36.3, +4.1] | 0.111 | 1.000 | [-24.0, -11.6] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -29.1 [-47.8, -5.8] | 0.015 | 0.740 | [-36.6, -22.3] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -1.7 [-19.5, +15.6] | 0.819 | 1.000 | [-5.7, +3.4] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -13.5 [-33.3, +6.8] | 0.182 | 1.000 | [-19.6, -6.9] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -12.6 [-30.7, +8.6] | 0.246 | 1.000 | [-18.1, -6.4] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -3.0 [-20.5, +17.3] | 0.854 | 1.000 | [-8.6, +3.1] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | +0.6 [-18.2, +19.6] | 0.917 | 1.000 | [-4.2, +6.2] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +0.2 [-16.9, +19.1] | 0.881 | 1.000 | [-3.6, +4.2] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +0.3 [-17.8, +19.2] | 0.940 | 1.000 | [-4.4, +6.8] | 1,748 / 84 |
| S1-A | material balanced accuracy (15 options) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +0.9 [-17.3, +18.3] | 0.912 | 1.000 | [-3.2, +4.9] | 1,748 / 84 |
| S1-A | reflectance balanced accuracy | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +5.9 [+0.8, +9.5] | 0.021 | 1.000 | [+1.5, +10.2] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +3.2 [-1.0, +6.8] | 0.146 | 1.000 | [-1.3, +7.5] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | -1.4 [-6.7, +2.7] | 0.373 | 1.000 | [-6.3, +3.4] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +0.3 [-5.1, +4.7] | 0.915 | 1.000 | [-4.8, +5.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -6.7 [-10.4, -2.5] | 0.003 | 0.177 | [-11.3, -2.6] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | -4.6 [-8.3, -0.7] | 0.021 | 1.000 | [-8.7, -1.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +5.9 [+1.4, +9.5] | 0.007 | 0.385 | [+1.6, +9.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +2.9 [-1.7, +7.6] | 0.182 | 1.000 | [-2.3, +7.8] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +3.8 [-0.5, +8.0] | 0.090 | 1.000 | [-0.7, +8.2] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -17.2 [-21.2, -12.8] | 0.000 | 0.000 | [-21.9, -13.1] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -15.0 [-19.1, -10.9] | 0.000 | 0.000 | [-19.7, -10.8] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -12.4 [-17.0, -7.1] | 0.000 | 0.000 | [-17.2, -8.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -8.2 [-13.2, -3.6] | 0.002 | 0.099 | [-12.7, -4.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -18.8 [-23.6, -14.4] | 0.000 | 0.000 | [-23.6, -13.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -0.2 [-2.6, +3.1] | 0.918 | 1.000 | [-3.2, +2.7] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -4.1 [-8.6, +0.1] | 0.055 | 1.000 | [-8.8, +0.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -6.3 [-11.1, -2.8] | 0.002 | 0.099 | [-10.9, -1.9] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -0.2 [-4.6, +3.6] | 0.816 | 1.000 | [-4.7, +4.0] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -6.0 [-9.8, -1.8] | 0.004 | 0.261 | [-10.5, -1.5] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +0.1 [-3.8, +4.1] | 0.968 | 1.000 | [-4.5, +4.6] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +2.7 [-1.4, +5.6] | 0.233 | 1.000 | [-1.0, +6.3] | 1,787 / 84 |
| S1-A | reflectance balanced accuracy | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +3.2 [-0.8, +6.6] | 0.129 | 1.000 | [-0.4, +7.0] | 1,787 / 84 |
| S1-P | thermal band balanced accuracy (clear-cut) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +26.6 [+12.4, +37.5] | 0.000 | 0.000 | [+19.4, +32.3] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +20.9 [+6.1, +33.3] | 0.006 | 0.342 | [+13.2, +27.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +21.3 [+8.5, +34.0] | 0.002 | 0.099 | [+13.2, +30.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +27.1 [+12.7, +37.9] | 0.001 | 0.036 | [+20.3, +33.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -13.9 [-29.6, +1.3] | 0.079 | 1.000 | [-26.9, -3.7] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | -1.0 [-15.0, +14.0] | 0.994 | 1.000 | [-11.6, +7.8] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +28.6 [+15.0, +39.0] | 0.000 | 0.000 | [+21.7, +34.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +28.2 [+14.2, +39.0] | 0.000 | 0.000 | [+21.3, +34.2] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +28.1 [+13.9, +38.8] | 0.000 | 0.000 | [+21.0, +33.6] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -29.5 [-38.6, -14.1] | 0.001 | 0.036 | [-34.8, -22.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -22.3 [-31.9, -5.3] | 0.008 | 0.432 | [-28.7, -14.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -30.2 [-39.3, -14.7] | 0.001 | 0.036 | [-35.6, -23.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -20.7 [-30.8, -2.3] | 0.026 | 1.000 | [-29.9, -10.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -11.7 [-25.2, +2.6] | 0.122 | 1.000 | [-20.8, -3.4] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -8.6 [-20.9, +4.1] | 0.185 | 1.000 | [-18.7, -0.9] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -24.2 [-33.6, -5.6] | 0.009 | 0.468 | [-33.2, -14.7] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -15.6 [-27.5, -1.6] | 0.029 | 1.000 | [-24.8, -7.9] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -5.5 [-19.4, +7.7] | 0.385 | 1.000 | [-13.3, +2.0] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -26.6 [-36.6, -11.2] | 0.001 | 0.036 | [-32.7, -18.3] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | +2.9 [-10.9, +15.0] | 0.677 | 1.000 | [-5.8, +10.1] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | +3.3 [-9.6, +15.7] | 0.552 | 1.000 | [-6.1, +11.5] | 279 / 70 |
| S1-P | thermal band balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | +4.2 [-6.9, +15.3] | 0.421 | 1.000 | [-1.5, +10.1] | 279 / 70 |
| S1-P | porosity balanced accuracy (clear-cut) | claude-fable-5-2 | minicpmv47_35b_a3b_fp8_think | +9.5 [+3.5, +18.0] | 0.003 | 0.150 | [+3.6, +15.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8_think | +6.4 [+0.5, +14.7] | 0.036 | 1.000 | [+0.7, +12.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8_think | +9.6 [+4.3, +18.8] | 0.002 | 0.124 | [+4.5, +15.4] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gemini-4-neon | minicpmv47_35b_a3b_fp8_think | +12.3 [+6.7, +20.3] | 0.000 | 0.000 | [+6.9, +18.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | glm46v_flash | minicpmv47_35b_a3b_fp8_think | -22.5 [-30.3, -13.6] | 0.000 | 0.000 | [-29.5, -15.1] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | glm46v_flash_think | minicpmv47_35b_a3b_fp8_think | +5.1 [-2.6, +12.7] | 0.182 | 1.000 | [-1.1, +11.4] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.2-astra | minicpmv47_35b_a3b_fp8_think | +9.7 [+4.2, +18.5] | 0.002 | 0.124 | [+4.3, +15.7] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.2-sol | minicpmv47_35b_a3b_fp8_think | +9.4 [+3.9, +18.2] | 0.002 | 0.099 | [+3.8, +15.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | gpt-6.3-astra | minicpmv47_35b_a3b_fp8_think | +10.9 [+5.3, +19.9] | 0.001 | 0.036 | [+5.4, +17.1] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | internvl35_14b | minicpmv47_35b_a3b_fp8_think | -40.0 [-46.0, -31.0] | 0.000 | 0.000 | [-45.8, -33.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | internvl35_14b_think | minicpmv47_35b_a3b_fp8_think | -31.1 [-36.7, -20.6] | 0.000 | 0.000 | [-37.5, -23.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | kimivl_a3b_instruct_freetext | minicpmv47_35b_a3b_fp8_think | -69.6 [-73.8, -60.1] | 0.000 | 0.000 | [-74.6, -64.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8_think | -13.2 [-21.3, -3.8] | 0.008 | 0.432 | [-21.0, -4.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | llavaov15_8b | minicpmv47_35b_a3b_fp8_think | -24.5 [-29.2, -14.9] | 0.000 | 0.000 | [-30.3, -18.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | minicpmv47_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -12.0 [-18.3, -1.7] | 0.024 | 1.000 | [-19.3, -3.5] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | molmo2_8b | minicpmv47_35b_a3b_fp8_think | -21.3 [-25.7, -12.7] | 0.000 | 0.000 | [-26.1, -15.9] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | ovis25_9b | minicpmv47_35b_a3b_fp8_think | -22.0 [-28.6, -12.9] | 0.000 | 0.000 | [-27.6, -15.8] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | ovis25_9b_think | minicpmv47_35b_a3b_fp8_think | -23.1 [-30.8, -13.9] | 0.000 | 0.000 | [-30.2, -15.6] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8_think | -7.6 [-12.1, +5.1] | 0.386 | 1.000 | [-15.1, +1.3] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_27b_fp8_think | minicpmv47_35b_a3b_fp8_think | -10.4 [-17.9, -2.8] | 0.006 | 0.342 | [-16.7, -4.3] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8_think | -10.0 [-16.2, +0.8] | 0.073 | 1.000 | [-18.0, -2.0] | 567 / 78 |
| S1-P | porosity balanced accuracy (clear-cut) | qwen36_35b_a3b_fp8_think | minicpmv47_35b_a3b_fp8_think | -2.7 [-8.4, +5.2] | 0.655 | 1.000 | [-8.6, +3.4] | 567 / 78 |

## Rank intervals (joint cluster bootstrap; main headlines only)

- S1-A: material balanced accuracy (15 options) (1,748 units, 84 buildings): gpt-6.2-sol 1–5, gpt-6.2-astra 1–6, gemini-4-neon 1–7, gpt-6.3-astra 1–7, claude-fable-5-2 1–9, gemini-4-hydrogen 2–8, claude-sonnet-5-5 4–14, qwen36_35b_a3b_fp8_think 5–14, qwen36_27b_fp8 2–15, qwen36_27b_fp8_think 7–14, qwen36_35b_a3b_fp8 3–15, minicpmv47_35b_a3b_fp8_think 6–15, minicpmv47_35b_a3b_fp8 8–16, glm46v_flash_think 8–16, ovis25_9b_think 8–17, glm46v_flash 9–17, internvl35_14b_think 15–19, internvl35_14b 17–21, ovis25_9b 17–21, molmo2_8b 17–21, kimivl_a3b_thinking2506_freetext 19–21, kimivl_a3b_instruct_freetext 22–22, llavaov15_8b 23–23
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
| claude-fable-5-2 | material | 194 | 57.2 | 61.5 | 4.4 [-33.2, 36.8]† |
| claude-sonnet-5-5 | material | 194 | 58.9 | 58.2 | -0.7 [-34.3, 34.5]† |
| gemini-4-hydrogen | material | 194 | 61.3 | 61.6 | 0.4 [-34.1, 34.9]† |
| gemini-4-neon | material | 194 | 59.4 | 61.9 | 2.5 [-32.9, 37.1]† |
| glm46v_flash | material | 194 | 52.7 | 51.5 | -1.2 [-34.7, 37.4]† |
| glm46v_flash_think | material | 194 | 54.7 | 56.3 | 1.6 [-34.1, 37.7]† |
| gpt-6.2-astra | material | 194 | 57.3 | 55.8 | -1.5 [-35.7, 34.4]† |
| gpt-6.2-sol | material | 194 | 61.3 | 56.7 | -4.6 [-36.8, 34.1]† |
| gpt-6.3-astra | material | 194 | 55.4 | 59.9 | 4.5 [-32.7, 36.8]† |
| internvl35_14b | material | 194 | 41.8 | 47.6 | 5.8 [-32.6, 39.0]† |
| internvl35_14b_think | material | 194 | 52.4 | 50.8 | -1.5 [-35.5, 37.4]† |
| kimivl_a3b_instruct_freetext | material | 194 | 30.4 | 37.6 | 7.2 [-33.1, 44.0]† |
| kimivl_a3b_thinking2506_freetext | material | 194 | 28.8 | 45.5 | 16.8 [-28.8, 48.0]† |
| llavaov15_8b | material | 194 | 19.9 | 27.1 | 7.2 [-31.1, 42.6]† |
| minicpmv47_35b_a3b_fp8 | material | 194 | 53.8 | 57.6 | 3.8 [-33.6, 38.9]† |
| minicpmv47_35b_a3b_fp8_think | material | 194 | 55.7 | 56.1 | 0.4 [-35.8, 40.0]† |
| molmo2_8b | material | 194 | 46.8 | 58.2 | 11.4 [-30.8, 45.4]† |
| ovis25_9b | material | 194 | 45.1 | 46.6 | 1.5 [-32.8, 39.6]† |
| ovis25_9b_think | material | 194 | 50.2 | 52.9 | 2.7 [-33.5, 39.6]† |
| qwen36_27b_fp8 | material | 194 | 53.1 | 58.2 | 5.1 [-31.9, 38.4]† |
| qwen36_27b_fp8_think | material | 194 | 58.7 | 50.9 | -7.8 [-40.2, 33.0]† |
| qwen36_35b_a3b_fp8 | material | 194 | 53.9 | 57.3 | 3.3 [-33.6, 39.3]† |
| qwen36_35b_a3b_fp8_think | material | 194 | 58.1 | 50.3 | -7.8 [-39.9, 33.7]† |
| claude-fable-5-2 | reflectance | 198 | 81.1 | 81.9 | 0.8 [-7.4, 8.8] |
| claude-sonnet-5-5 | reflectance | 198 | 76.9 | 76.9 | 0.0 [-8.3, 8.2] |
| gemini-4-hydrogen | reflectance | 198 | 78.2 | 77.7 | -0.5 [-7.3, 6.8] |
| gemini-4-neon | reflectance | 198 | 78.7 | 74.4 | -4.3 [-12.1, 2.3] |
| glm46v_flash | reflectance | 198 | 71.3 | 72.3 | 1.0 [-6.5, 9.7] |
| glm46v_flash_think | reflectance | 198 | 72.8 | 72.8 | 0.0 [-8.9, 9.6] |
| gpt-6.2-astra | reflectance | 198 | 82.3 | 80.0 | -2.3 [-10.3, 5.1] |
| gpt-6.2-sol | reflectance | 198 | 80.5 | 79.3 | -1.2 [-7.6, 5.1]† |
| gpt-6.3-astra | reflectance | 198 | 81.5 | 77.7 | -3.8 [-12.1, 2.7] |
| internvl35_14b | reflectance | 198 | 58.9 | 63.0 | 4.1 [-2.7, 12.0] |
| internvl35_14b_think | reflectance | 198 | 61.2 | 65.8 | 4.7 [-5.5, 13.5] |
| kimivl_a3b_instruct_freetext | reflectance | 198 | 70.7 | 69.5 | -1.2 [-10.2, 9.0] |
| kimivl_a3b_thinking2506_freetext | reflectance | 198 | 68.4 | 77.9 | 9.5 [-3.3, 21.4] |
| llavaov15_8b | reflectance | 198 | 62.1 | 66.0 | 3.9 [-5.0, 13.7] |
| minicpmv47_35b_a3b_fp8 | reflectance | 198 | 79.7 | 80.0 | 0.3 [-10.1, 8.9] |
| minicpmv47_35b_a3b_fp8_think | reflectance | 198 | 78.7 | 77.7 | -1.0 [-11.7, 9.0] |
| molmo2_8b | reflectance | 198 | 74.3 | 79.1 | 4.8 [-5.8, 14.7] |
| ovis25_9b | reflectance | 198 | 71.8 | 80.3 | 8.5 [-1.9, 18.5] |
| ovis25_9b_think | reflectance | 198 | 75.2 | 79.5 | 4.3 [-6.0, 14.0] |
| qwen36_27b_fp8 | reflectance | 198 | 69.4 | 70.4 | 1.0 [-6.9, 9.7] |
| qwen36_27b_fp8_think | reflectance | 198 | 73.9 | 75.2 | 1.3 [-8.1, 11.9] |
| qwen36_35b_a3b_fp8 | reflectance | 198 | 75.5 | 78.2 | 2.6 [-6.0, 11.6] |
| qwen36_35b_a3b_fp8_think | reflectance | 198 | 76.4 | 79.0 | 2.6 [-6.5, 12.1] |

## S1-P from the material name alone (no photograph) (exploratory)

Their material label as text, mean of 3 samples; main = the same points from the photograph. Plain accuracy on the same cells (not balanced).

| configuration | field | cells | main | arm | arm - main |
|---|---|---|---|---|---|
| claude-fable-5-2 | porosity | 596 | 53.9 | 57.5 | 3.6 [-4.5, 12.3]† |
| claude-sonnet-5-5 | porosity | 596 | 60.6 | 56.8 | -3.8 [-14.2, 10.2] |
| gemini-4-hydrogen | porosity | 596 | 53.6 | 60.4 | 6.8 [-2.7, 16.3] |
| gemini-4-neon | porosity | 596 | 55.7 | 60.1 | 4.4 [-3.9, 13.5]† |
| glm46v_flash | porosity | 596 | 35.8 | 64.5 | 28.7 [17.7, 39.6] |
| glm46v_flash_think | porosity | 596 | 50.3 | 61.1 | 10.8 [2.0, 21.9]† |
| gpt-6.2-astra | porosity | 596 | 53.6 | 52.5 | -1.2 [-10.1, 10.5] |
| gpt-6.2-sol | porosity | 596 | 58.4 | 55.8 | -2.7 [-13.3, 10.7] |
| gpt-6.3-astra | porosity | 596 | 54.6 | 57.1 | 2.5 [-6.2, 10.9]† |
| internvl35_14b | porosity | 596 | 20.9 | 81.9 | 61.0 [45.4, 69.7]† |
| internvl35_14b_think | porosity | 596 | 33.0 | 74.0 | 41.0 [25.2, 51.9]† |
| kimivl_a3b_instruct_freetext | porosity | 596 | 1.1 | 21.0 | 19.9 [9.6, 27.7]† |
| kimivl_a3b_thinking2506_freetext | porosity | 596 | 43.3 | 43.4 | 0.1 [-13.7, 12.1] |
| llavaov15_8b | porosity | 596 | 36.0 | 65.6 | 29.7 [13.8, 36.1]† |
| minicpmv47_35b_a3b_fp8 | porosity | 596 | 61.4 | 78.2 | 16.8 [5.0, 30.7] |
| minicpmv47_35b_a3b_fp8_think | porosity | 596 | 65.8 | 66.0 | 0.2 [-14.8, 14.9] |
| molmo2_8b | porosity | 596 | 33.3 | 57.4 | 24.0 [6.7, 27.5]† |
| ovis25_9b | porosity | 596 | 33.0 | 62.8 | 29.8 [18.3, 45.2] |
| ovis25_9b_think | porosity | 596 | 48.0 | 74.8 | 26.8 [10.8, 41.3] |
| qwen36_27b_fp8 | porosity | 596 | 62.6 | 76.9 | 14.3 [2.2, 28.5] |
| qwen36_27b_fp8_think | porosity | 596 | 46.9 | 69.9 | 23.0 [8.3, 34.3] |
| qwen36_35b_a3b_fp8 | porosity | 596 | 54.7 | 72.4 | 17.7 [2.1, 33.2] |
| qwen36_35b_a3b_fp8_think | porosity | 596 | 62.7 | 87.1 | 24.4 [8.7, 36.1] |
| claude-fable-5-2 | thermal_mass | 1,379 | 93.0 | 95.5 | 2.5 [-2.1, 13.8]† |
| claude-sonnet-5-5 | thermal_mass | 1,379 | 89.2 | 95.7 | 6.5 [0.3, 15.9]† |
| gemini-4-hydrogen | thermal_mass | 1,379 | 89.5 | 95.6 | 6.2 [-0.4, 16.4]† |
| gemini-4-neon | thermal_mass | 1,379 | 93.4 | 96.3 | 2.9 [-1.7, 14.4]† |
| glm46v_flash | thermal_mass | 1,379 | 64.0 | 60.3 | -3.7 [-13.1, 6.6] |
| glm46v_flash_think | thermal_mass | 1,379 | 74.8 | 64.8 | -10.0 [-20.2, -0.9] |
| gpt-6.2-astra | thermal_mass | 1,379 | 94.1 | 95.3 | 1.3 [-3.3, 12.3]† |
| gpt-6.2-sol | thermal_mass | 1,379 | 93.8 | 94.9 | 1.1 [-3.7, 12.3]† |
| gpt-6.3-astra | thermal_mass | 1,379 | 93.8 | 96.3 | 2.5 [-2.0, 14.4]† |
| internvl35_14b | thermal_mass | 1,379 | 60.4 | 69.2 | 8.8 [2.3, 17.2]† |
| internvl35_14b_think | thermal_mass | 1,379 | 63.3 | 71.3 | 8.0 [0.4, 15.8]† |
| kimivl_a3b_instruct_freetext | thermal_mass | 1,379 | 60.0 | 60.0 | 0.0 [-5.7, 5.7]† |
| kimivl_a3b_thinking2506_freetext | thermal_mass | 1,379 | 60.2 | 64.0 | 3.7 [-6.1, 15.9]† |
| llavaov15_8b | thermal_mass | 1,379 | 65.4 | 79.5 | 14.1 [3.6, 24.4]† |
| minicpmv47_35b_a3b_fp8 | thermal_mass | 1,379 | 69.1 | 78.3 | 9.1 [0.9, 18.8] |
| minicpmv47_35b_a3b_fp8_think | thermal_mass | 1,379 | 73.2 | 74.6 | 1.4 [-6.1, 11.1]† |
| molmo2_8b | thermal_mass | 1,379 | 46.0 | 64.4 | 18.4 [7.0, 25.5]† |
| ovis25_9b | thermal_mass | 1,379 | 64.4 | 80.2 | 15.8 [6.2, 26.9] |
| ovis25_9b_think | thermal_mass | 1,379 | 67.7 | 71.6 | 3.9 [-5.9, 12.2]† |
| qwen36_27b_fp8 | thermal_mass | 1,379 | 61.6 | 65.3 | 3.7 [-6.0, 12.2] |
| qwen36_27b_fp8_think | thermal_mass | 1,379 | 78.0 | 80.7 | 2.7 [-2.3, 15.4]† |
| qwen36_35b_a3b_fp8 | thermal_mass | 1,379 | 63.2 | 74.6 | 11.5 [4.1, 22.2]† |
| qwen36_35b_a3b_fp8_think | thermal_mass | 1,379 | 78.2 | 82.8 | 4.6 [-1.8, 14.4]† |
| claude-fable-5-2 | thermal_mass (clear-cut) | 279 | 90.1 | 98.7 | 8.6 [-0.1, 22.0]† |
| claude-sonnet-5-5 | thermal_mass (clear-cut) | 279 | 84.4 | 94.9 | 10.5 [1.8, 24.0]† |
| gemini-4-hydrogen | thermal_mass (clear-cut) | 279 | 84.8 | 98.9 | 14.1 [2.3, 25.9] |
| gemini-4-neon | thermal_mass (clear-cut) | 279 | 90.7 | 100.0 | 9.3 [0.6, 23.3]† |
| glm46v_flash | thermal_mass (clear-cut) | 279 | 49.6 | 55.5 | 5.8 [-6.8, 18.7] |
| glm46v_flash_think | thermal_mass (clear-cut) | 279 | 62.5 | 72.5 | 10.0 [-4.8, 22.3]† |
| gpt-6.2-astra | thermal_mass (clear-cut) | 279 | 92.1 | 98.4 | 6.3 [-2.4, 19.0] |
| gpt-6.2-sol | thermal_mass (clear-cut) | 279 | 91.8 | 97.6 | 5.9 [-3.2, 19.1] |
| gpt-6.3-astra | thermal_mass (clear-cut) | 279 | 91.7 | 100.0 | 8.3 [-0.1, 23.0]† |
| internvl35_14b | thermal_mass (clear-cut) | 279 | 34.0 | 50.6 | 16.6 [7.4, 28.8]† |
| internvl35_14b_think | thermal_mass (clear-cut) | 279 | 41.2 | 52.3 | 11.1 [-0.4, 22.3]† |
| kimivl_a3b_instruct_freetext | thermal_mass (clear-cut) | 279 | 33.3 | 33.3 | 0.0 [-7.7, 7.8]† |
| kimivl_a3b_thinking2506_freetext | thermal_mass (clear-cut) | 279 | 42.8 | 49.2 | 6.4 [-9.7, 19.8] |
| llavaov15_8b | thermal_mass (clear-cut) | 279 | 51.9 | 87.4 | 35.5 [21.3, 47.3]† |
| minicpmv47_35b_a3b_fp8 | thermal_mass (clear-cut) | 279 | 54.9 | 63.8 | 8.9 [-3.1, 22.6] |
| minicpmv47_35b_a3b_fp8_think | thermal_mass (clear-cut) | 279 | 63.5 | 65.4 | 1.9 [-8.8, 15.5]† |
| molmo2_8b | thermal_mass (clear-cut) | 279 | 39.3 | 40.7 | 1.4 [-15.3, 11.9]† |
| ovis25_9b | thermal_mass (clear-cut) | 279 | 48.0 | 87.2 | 39.2 [25.3, 51.9] |
| ovis25_9b_think | thermal_mass (clear-cut) | 279 | 58.0 | 74.3 | 16.3 [2.2, 27.6]† |
| qwen36_27b_fp8 | thermal_mass (clear-cut) | 279 | 37.0 | 50.3 | 13.3 [-0.8, 24.8] |
| qwen36_27b_fp8_think | thermal_mass (clear-cut) | 279 | 66.4 | 73.9 | 7.5 [-2.4, 23.1]† |
| qwen36_35b_a3b_fp8 | thermal_mass (clear-cut) | 279 | 66.8 | 64.0 | -2.8 [-13.9, 11.3] |
| qwen36_35b_a3b_fp8_think | thermal_mass (clear-cut) | 279 | 67.7 | 75.5 | 7.7 [-3.0, 20.5]† |
| claude-fable-5-2 | porosity (clear-cut) | 567 | 80.8 | 86.3 | 5.5 [1.5, 10.5] |
| claude-sonnet-5-5 | porosity (clear-cut) | 567 | 77.7 | 82.0 | 4.3 [-1.5, 10.3] |
| gemini-4-hydrogen | porosity (clear-cut) | 567 | 80.9 | 89.0 | 8.1 [1.8, 12.5] |
| gemini-4-neon | porosity (clear-cut) | 567 | 83.6 | 88.6 | 5.1 [-0.1, 9.2] |
| glm46v_flash | porosity (clear-cut) | 567 | 48.8 | 96.6 | 47.9 [40.5, 55.8] |
| glm46v_flash_think | porosity (clear-cut) | 567 | 76.4 | 89.9 | 13.5 [6.9, 20.1] |
| gpt-6.2-astra | porosity (clear-cut) | 567 | 81.0 | 76.2 | -4.8 [-10.1, 2.7] |
| gpt-6.2-sol | porosity (clear-cut) | 567 | 80.7 | 73.9 | -6.8 [-11.1, 1.6] |
| gpt-6.3-astra | porosity (clear-cut) | 567 | 82.2 | 85.7 | 3.5 [-1.3, 7.8] |
| internvl35_14b | porosity (clear-cut) | 567 | 31.3 | 80.5 | 49.2 [44.1, 60.1] |
| internvl35_14b_think | porosity (clear-cut) | 567 | 40.2 | 83.1 | 42.9 [35.4, 50.2] |
| kimivl_a3b_instruct_freetext | porosity (clear-cut) | 567 | 1.7 | 31.5 | 29.8 [22.6, 33.5]† |
| kimivl_a3b_thinking2506_freetext | porosity (clear-cut) | 567 | 58.1 | 64.6 | 6.5 [-2.1, 14.8] |
| llavaov15_8b | porosity (clear-cut) | 567 | 46.8 | 50.8 | 4.0 [-0.5, 9.6] |
| minicpmv47_35b_a3b_fp8 | porosity (clear-cut) | 567 | 59.3 | 68.3 | 8.9 [3.5, 19.7] |
| minicpmv47_35b_a3b_fp8_think | porosity (clear-cut) | 567 | 71.3 | 65.1 | -6.2 [-13.5, 1.9] |
| molmo2_8b | porosity (clear-cut) | 567 | 50.0 | 38.5 | -11.5 [-17.5, -6.5] |
| ovis25_9b | porosity (clear-cut) | 567 | 49.3 | 77.7 | 28.4 [24.7, 40.7]† |
| ovis25_9b_think | porosity (clear-cut) | 567 | 48.2 | 90.4 | 42.2 [32.5, 48.6] |
| qwen36_27b_fp8 | porosity (clear-cut) | 567 | 63.7 | 68.8 | 5.1 [-1.5, 14.0] |
| qwen36_27b_fp8_think | porosity (clear-cut) | 567 | 60.9 | 86.1 | 25.3 [18.0, 31.7] |
| qwen36_35b_a3b_fp8 | porosity (clear-cut) | 567 | 61.3 | 75.7 | 14.5 [8.5, 24.2] |
| qwen36_35b_a3b_fp8_think | porosity (clear-cut) | 567 | 68.6 | 92.3 | 23.7 [16.2, 30.2] |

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
| claude-fable-5-2 | 93.0 [81.1, 95.6]† | 93.6 [80.2, 96.1]† | 96.5 [90.7, 97.3]† | 85.6 [78.5, 89.5]† | 82.2 [74.0, 87.7] | 96.0 [89.9, 96.8]† |
| claude-sonnet-5-5 | 89.2 [76.6, 92.8]† | 89.1 [73.7, 93.0]† | 94.6 [87.3, 95.7]† | 69.8 [61.3, 74.6] | 66.6 [57.0, 72.7]† | 94.0 [87.0, 95.5]† |
| gemini-4-hydrogen | 89.5 [79.4, 94.3]† | 89.8 [77.6, 94.7]† | 96.3 [92.1, 97.3]† | 79.4 [71.9, 84.2] | 75.9 [67.0, 81.9] | 95.3 [90.6, 96.7]† |
| gemini-4-neon | 93.4 [82.7, 96.1]† | 93.6 [80.3, 96.4]† | 96.8 [93.9, 97.8] | 83.3 [76.9, 87.9] | 80.1 [72.2, 86.1] | 96.0 [92.6, 97.2] |
| glm46v_flash | 64.0 [53.3, 69.8] | 64.2 [50.9, 71.2] | 78.7 [73.9, 83.3] | 43.3 [41.0, 49.8]† | 38.4 [35.3, 46.9]† | 76.5 [71.9, 81.7] |
| glm46v_flash_think | 74.8 [62.9, 80.9]† | 75.1 [60.2, 81.5]† | 92.5 [88.2, 94.1] | 50.6 [47.4, 55.5]† | 48.9 [44.6, 54.5] | 90.6 [85.9, 92.8] |
| gpt-6.2-astra | 94.1 [83.2, 96.6]† | 93.9 [81.0, 97.0]† | 94.9 [89.7, 96.1]† | 82.8 [76.1, 87.3] | 79.5 [71.5, 85.6] | 94.7 [89.5, 96.0]† |
| gpt-6.2-sol | 93.8 [82.4, 96.3]† | 93.6 [80.4, 96.7]† | 95.1 [89.3, 96.3]† | 78.5 [70.3, 83.2] | 75.5 [66.5, 81.8] | 95.1 [89.1, 96.2]† |
| gpt-6.3-astra | 93.8 [82.5, 96.3]† | 94.3 [81.0, 96.8]† | 95.4 [90.9, 96.6]† | 85.0 [77.9, 89.0] | 81.6 [73.5, 87.2] | 95.0 [89.8, 96.1]† |
| internvl35_14b | 60.4 [55.1, 63.1]† | 60.4 [53.2, 63.1]† | 99.9 [96.5, 99.9]† | 33.4 [32.3, 37.1]† | 29.6 [26.9, 35.0]† | 99.7 [96.2, 99.8]† |
| internvl35_14b_think | 63.3 [56.6, 67.8]† | 61.9 [52.6, 67.2]† | 99.6 [95.5, 99.7]† | 35.0 [33.4, 38.6]† | 31.9 [29.0, 36.8]† | 98.1 [94.0, 98.8]† |
| kimivl_a3b_instruct_freetext | 60.0 [55.0, 62.1]† | 60.0 [53.0, 62.1]† | 100.0 [97.1, 100.0]†‡ | 25.5 [23.3, 32.2]† | 41.5 [40.3, 53.4]† | 0.0 [0.0, 2.9]†‡ |
| kimivl_a3b_thinking2506_freetext | 60.2 [52.1, 69.1] | 60.9 [49.9, 70.2] | 88.1 [85.0, 90.5] | 30.4 [26.8, 36.6]† | 28.2 [23.3, 36.3]† | 64.2 [59.9, 68.1] |
| llavaov15_8b | 65.4 [54.9, 69.6]† | 64.2 [51.6, 70.3]† | 71.6 [64.7, 75.4] | 27.5 [23.3, 33.2]† | 29.3 [24.7, 36.2] | 54.3 [47.8, 60.3] |
| minicpmv47_35b_a3b_fp8 | 69.1 [58.4, 73.1]† | 68.9 [55.9, 74.2]† | 81.0 [74.9, 83.6] | 30.0 [27.1, 34.9]† | 39.6 [36.7, 48.4]† | 19.7 [16.5, 23.5] |
| minicpmv47_35b_a3b_fp8_think | 73.2 [62.4, 77.4]† | 76.7 [63.6, 81.0]† | 75.1 [71.2, 78.4] | 46.3 [42.4, 52.0] | 46.9 [41.3, 53.4] | 73.7 [69.8, 77.1] |
| molmo2_8b | 46.0 [39.7, 52.5] | 44.8 [38.2, 53.8] | 12.2 [9.4, 15.6] | 13.8 [10.4, 17.9] | 15.6 [11.7, 22.8]† | 1.0 [0.5, 3.2]† |
| ovis25_9b | 64.4 [53.9, 69.6]† | 64.6 [51.9, 71.1]† | 78.7 [70.0, 80.7]† | 31.7 [27.2, 36.7] | 33.8 [29.4, 40.8]† | 54.6 [45.4, 56.9]† |
| ovis25_9b_think | 67.7 [57.1, 72.9]† | 70.2 [56.6, 76.3]† | 68.2 [63.3, 71.5] | 32.8 [29.0, 37.6] | 38.7 [34.1, 44.4] | 51.6 [46.2, 55.5] |
| qwen36_27b_fp8 | 61.6 [55.1, 64.4]† | 61.3 [52.5, 64.3]† | 99.6 [95.2, 99.7]† | 50.0 [46.9, 55.1]† | 42.9 [39.9, 51.6]† | 85.6 [80.8, 89.0] |
| qwen36_27b_fp8_think | 78.0 [65.8, 82.2]† | 78.7 [64.4, 83.1]† | 91.9 [87.5, 93.8] | 56.3 [51.0, 62.2] | 55.8 [49.7, 62.2] | 90.6 [85.8, 93.1] |
| qwen36_35b_a3b_fp8 | 63.2 [53.1, 68.2]† | 75.3 [62.6, 81.5]† | 12.6 [10.7, 18.0] | 27.7 [24.7, 33.4]† | 40.6 [36.5, 48.8]† | 11.9 [10.2, 17.3] |
| qwen36_35b_a3b_fp8_think | 78.2 [67.9, 81.6]† | 78.6 [66.0, 82.5]† | 90.0 [85.5, 92.6] | 55.7 [51.4, 60.8] | 55.2 [49.8, 60.8] | 89.5 [85.3, 92.2] |

Counts (units / buildings): thermal all: 1,379 / 82 · thermal all, without union: 699 / 82 · thermal, union only: 680 / 73 · in range: 1,352–1,379 / 82 (by configuration) · in range, without union: 683–699 / 82 (by configuration) · in range, union only: 667–680 / 73 (by configuration)

Majority baseline on the same cells (key only): thermal all: low|medium 20.0 · thermal all, without union: medium|high 20.0 · thermal, union only: low|medium 100.0

### S1-P2: without the plaster-or-drywall points

As S1-P, on the two-photo points.

| configuration | thermal all | thermal all, without union | thermal, union only | in range | in range, without union | in range, union only |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | 92.2 [65.1, 96.6]† | 92.4 [63.5, 96.9]† | 94.8 [75.7, 97.0]† | 74.1 [49.8, 85.7] | 69.7 [46.1, 84.2] | 94.8 [75.7, 97.0]† |
| claude-sonnet-5-5 | 86.2 [59.7, 94.6]† | 86.8 [58.7, 95.2]† | 89.6 [70.3, 94.6]† | 55.2 [42.1, 76.3] | 53.1 [39.5, 75.8] | 88.3 [69.2, 94.2] |
| gemini-4-hydrogen | 91.1 [64.8, 95.8]† | 91.8 [63.3, 96.4]† | 92.2 [75.7, 95.5]† | 65.0 [48.0, 84.6] | 62.5 [44.4, 84.4] | 85.7 [70.7, 91.2] |
| gemini-4-neon | 92.7 [65.9, 96.7]† | 93.6 [66.0, 97.2]† | 93.5 [76.1, 96.3]† | 75.0 [51.0, 86.7] | 71.4 [48.1, 85.9] | 93.5 [76.1, 96.3]† |
| glm46v_flash | 52.0 [34.9, 73.3]† | 50.5 [32.1, 73.5]† | 64.9 [48.7, 76.5] | 31.8 [23.8, 53.5]† | 21.9 [14.0, 45.6]† | 71.4 [54.2, 81.4] |
| glm46v_flash_think | 65.2 [46.9, 81.3]† | 67.4 [48.9, 82.8]† | 84.4 [62.2, 89.3]† | 47.0 [38.6, 67.6]† | 46.7 [37.5, 68.8]† | 81.8 [61.7, 87.6]† |
| gpt-6.2-astra | 92.8 [64.6, 96.5]† | 93.3 [62.6, 97.0]† | 89.6 [75.5, 93.9]† | 67.1 [48.6, 83.5] | 63.7 [44.3, 82.9] | 88.3 [73.2, 92.8]† |
| gpt-6.2-sol | 93.0 [65.2, 96.7]† | 93.5 [63.9, 97.1]† | 93.5 [78.3, 96.5]† | 57.1 [43.5, 77.5] | 53.0 [39.6, 76.4] | 93.5 [78.3, 96.5]† |
| gpt-6.3-astra | 93.8 [66.7, 97.1]† | 94.5 [65.2, 97.7]† | 92.2 [75.7, 95.5]† | 66.4 [45.5, 81.2] | 62.5 [41.7, 80.1] | 92.2 [75.7, 95.5]† |
| internvl35_14b | 60.0 [49.3, 72.9]† | 60.0 [48.0, 72.9]† | 100.0 [87.2, 99.9]†‡ | 29.9 [22.5, 50.8]† | 22.7 [16.2, 46.7]† | 100.0 [87.2, 99.9]†‡ |
| internvl35_14b_think | 61.5 [50.0, 75.7]† | 61.5 [48.7, 75.7]† | 100.0 [87.2, 99.9]†‡ | 31.4 [27.9, 50.2]† | 28.3 [23.2, 48.9]† | 100.0 [87.2, 99.9]†‡ |
| kimivl_a3b_instruct_freetext | 60.0 [49.3, 72.9]† | 60.0 [48.0, 72.9]† | 100.0 [87.2, 99.9]†‡ | 16.6 [13.2, 42.5]† | 18.9 [14.2, 45.9]† | 0.0 [0.1, 12.8]†‡ |
| kimivl_a3b_thinking2506_freetext | 58.3 [40.1, 78.0] | 58.8 [39.0, 78.8] | 87.0 [73.4, 92.6] | 33.8 [23.4, 56.0]† | 32.2 [20.1, 55.9]† | 68.5 [54.2, 81.4] |
| llavaov15_8b | 65.3 [52.0, 80.8]† | 66.4 [51.7, 81.7]† | 85.7 [70.6, 92.5] | 35.8 [29.4, 57.0]† | 35.4 [26.7, 57.3]† | 84.4 [69.5, 92.0] |
| minicpmv47_35b_a3b_fp8 | 73.6 [52.1, 87.9]† | 73.2 [50.3, 88.5]† | 83.1 [65.8, 88.9] | 23.3 [17.6, 46.1]† | 23.4 [17.1, 48.1]† | 16.9 [10.6, 33.3] |
| minicpmv47_35b_a3b_fp8_think | 71.4 [51.2, 86.1]† | 75.4 [53.6, 89.0]† | 68.8 [54.7, 78.5] | 45.1 [34.3, 65.7] | 47.1 [34.2, 68.2] | 68.8 [54.7, 78.5] |
| molmo2_8b | 41.7 [34.9, 60.8]† | 41.7 [34.9, 62.1]† | 0.0 [0.1, 12.8]†‡ | 19.5 [14.4, 41.2]† | 20.4 [14.7, 43.8]† | 0.0 [0.1, 12.8]†‡ |
| ovis25_9b | 59.8 [44.2, 78.1]† | 60.0 [42.5, 79.1]† | 72.7 [58.4, 81.8] | 32.7 [24.9, 54.3]† | 34.3 [24.0, 57.3]† | 46.8 [33.7, 59.4] |
| ovis25_9b_think | 60.1 [43.3, 76.5]† | 61.9 [44.3, 78.4]† | 77.9 [59.0, 84.9] | 29.9 [23.1, 52.2]† | 33.4 [25.3, 56.6]† | 57.1 [40.0, 67.2] |
| qwen36_27b_fp8 | 66.1 [50.6, 79.0]† | 66.1 [49.3, 79.0]† | 100.0 [87.2, 99.9]†‡ | 35.3 [26.5, 57.2]† | 26.5 [18.3, 51.1]† | 66.2 [52.1, 77.5] |
| qwen36_27b_fp8_think | 75.4 [51.9, 87.7]† | 77.1 [53.0, 88.8]† | 88.3 [67.1, 91.9]† | 46.6 [38.1, 66.3]† | 48.7 [38.8, 68.4]† | 79.2 [60.8, 85.6] |
| qwen36_35b_a3b_fp8 | 69.1 [46.8, 82.8]† | 78.1 [53.5, 91.2]† | 14.3 [8.5, 28.1] | 26.3 [19.6, 48.4]† | 31.3 [22.5, 55.5]† | 13.0 [7.6, 26.7] |
| qwen36_35b_a3b_fp8_think | 76.2 [52.3, 89.5] | 77.7 [52.2, 90.8]† | 83.1 [67.1, 89.1] | 53.4 [39.9, 74.2] | 52.7 [37.4, 74.7] | 86.5 [69.6, 91.5]† |

Counts (units / buildings): thermal all: 202 / 23 · thermal all, without union: 125 / 23 · thermal, union only: 77 / 17 · in range: 194–202 / 23 (by configuration) · in range, without union: 120–125 / 23 (by configuration) · in range, union only: 73–77 / 17 (by configuration)

Majority baseline on the same cells (key only): thermal all: low|medium 20.0 · thermal all, without union: high 20.0 · thermal, union only: low|medium 100.0

