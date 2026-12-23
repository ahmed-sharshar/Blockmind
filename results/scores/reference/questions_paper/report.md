# BLOCKMIND final scores

Split: **test** (dev buildings excluded unless the split is dev). Values in %; brackets = 95% hierarchical Bayesian interval (random effect per building; Wilson when unclustered); † = the two-stage cluster bootstrap disagrees (scores.json has both); ‡ = the observed value lies outside the model interval (the interval is for the mean over buildings: building-level heterogeneity or sparse classes; read the bootstrap). Overall accuracy counts not_sure / cannot_tell / invalid / missing / cut-off answers as wrong; coverage = share answered; 3-sample families: mean of the samples (majority, pass^3 and agreement in scores.json).

> question sets: only ['warm_after_dark'] scored (BM_Q_ONLY)
> question sets ['warm_after_dark']: only the pairs whose two catalogue ranges do not overlap and that hold no textile surface are scored (BM_Q_CLEAR_ONLY)

## Q-WARM

| configuration | pair strict | acc | bal. | majority vote | pass^3 | coverage | text only |
|---|---|---|---|---|---|---|---|
| claude-fable-5-2 | 75.9 [55.5, 85.6] | 78.7 [59.3, 87.6] | 78.7 [59.3, 87.6] | 78.7 [59.2, 87.4] | 75.0 [55.1, 85.7] | 100.0 | 38.0 [24.9, 54.0] |
| claude-sonnet-5-5 | 75.9 [55.3, 84.1] | 81.8 [62.3, 88.5] | 81.8 [62.3, 88.5] | 81.5 [60.2, 88.7] | 75.0 [53.7, 83.3] | 100.0 | 16.0 [10.5, 31.6]† |
| gemini-4-hydrogen | 72.2 [52.2, 81.8] | 75.9 [55.8, 84.5] | 75.9 [55.8, 84.5] | 75.9 [55.9, 84.7] | 73.1 [51.5, 82.3] | 100.0 | 10.5 [6.4, 25.5]† |
| gemini-4-neon | 80.2 [57.9, 88.7] | 81.5 [59.2, 89.7] | 81.5 [59.2, 89.7] | 82.4 [60.3, 90.8] | 79.6 [56.5, 88.3] | 100.0 | 34.0 [23.5, 47.9] |
| glm46v_flash | 45.1 [29.1, 60.8] | 56.2 [39.3, 69.6] | 56.2 [39.3, 69.6] | 54.6 [36.8, 69.2] | 41.7 [24.4, 58.5] | 100.0 | 28.1 [18.4, 45.5]† |
| gpt-6.2-astra | 74.1 [49.8, 83.7] | 74.7 [50.4, 84.1] | 74.7 [50.4, 84.1] | 74.1 [49.7, 83.6] | 74.1 [49.7, 83.6] | 100.0 | 40.7 [27.5, 56.6] |
| gpt-6.2-sol | 69.1 [48.1, 79.7] | 70.7 [49.7, 80.7] | 70.7 [49.7, 80.7] | 69.4 [48.0, 79.8] | 68.5 [47.9, 79.4] | 100.0 | 12.7 [7.1, 28.2]† |
| gpt-6.3-astra | 76.5 [52.6, 84.9] | 78.4 [55.1, 86.4] | 78.4 [55.1, 86.4] | 78.7 [54.0, 87.5] | 74.1 [50.2, 83.3] | 100.0 | 40.1 [26.9, 55.2] |
| internvl35_14b | 19.1 [11.3, 35.0] | 34.3 [23.3, 50.3] | 34.3 [23.3, 50.3] | 32.4 [21.5, 48.5] | 30.6 [20.4, 47.2] | 100.0 | 41.4 [29.7, 54.8] |
| kimivl_a3b_thinking2506_freetext | 22.8 [13.7, 37.9] | 41.7 [28.8, 56.4] | 41.7 [28.8, 56.4] | 35.2 [21.3, 50.9] | 14.8 [7.5, 30.5]† | 97.8 | 30.6 [20.0, 45.7]† |
| minicpmv47_35b_a3b_fp8 | 60.5 [41.9, 74.5] | 64.5 [46.5, 77.4] | 64.5 [46.5, 77.4] | 63.9 [44.0, 76.9] | 57.4 [39.7, 73.1] | 100.0 | 45.4 [32.2, 60.0] |
| ovis25_9b | 17.9 [10.2, 32.5]† | 34.3 [22.5, 49.1] | 34.3 [22.5, 49.1] | 30.6 [19.4, 46.7] | 13.0 [5.1, 26.5] | 92.0 | 46.0 [33.4, 58.6]† |
| qwen36_27b_fp8 | 65.4 [47.9, 77.6] | 73.8 [56.3, 83.8] | 73.8 [56.3, 83.8] | 73.1 [53.4, 84.2] | 59.3 [41.0, 73.7] | 100.0 | 39.2 [26.4, 53.8] |
| qwen36_35b_a3b_fp8 | 59.3 [42.6, 73.3] | 71.9 [55.1, 82.1] | 71.9 [55.1, 82.1] | 76.9 [56.2, 85.8] | 51.9 [36.7, 69.2] | 99.1 | 33.6 [23.0, 49.6]† |

Counts (units / buildings / walks): pair strict: 54 / 17 / 28 · acc, bal., majority vote, pass^3, coverage, text only: 108 / 17 / 28

Baselines on the same cells (key only): answer: majority (second) 50.0, balanced 50.0; frequency guessing 50.1, balanced 50.1

## Pre-specified comparisons (each configuration vs the reference; Holm)

| experiment | metric | configuration | reference | difference [95%] | p | Holm p | bootstrap [95%] | units / buildings / walks |
|---|---|---|---|---|---|---|---|---|
| Q-WARM | pair-level balanced accuracy | claude-fable-5-2 | minicpmv47_35b_a3b_fp8 | +15.4 [+3.6, +27.3] | 0.014 | 0.126 | [+4.8, +26.8] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | claude-sonnet-5-5 | minicpmv47_35b_a3b_fp8 | +15.4 [+2.0, +27.0] | 0.031 | 0.153 | [+3.0, +27.7] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | gemini-4-hydrogen | minicpmv47_35b_a3b_fp8 | +11.7 [+0.3, +23.1] | 0.029 | 0.153 | [+2.1, +21.8] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | gemini-4-neon | minicpmv47_35b_a3b_fp8 | +19.8 [+5.6, +32.4] | 0.008 | 0.079 | [+7.1, +33.3] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | glm46v_flash | minicpmv47_35b_a3b_fp8 | -15.4 [-27.9, -2.3] | 0.022 | 0.153 | [-29.1, -5.0] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | gpt-6.2-astra | minicpmv47_35b_a3b_fp8 | +13.6 [+1.6, +24.6] | 0.022 | 0.153 | [+2.5, +24.2] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | gpt-6.2-sol | minicpmv47_35b_a3b_fp8 | +8.6 [-1.5, +19.9] | 0.072 | 0.215 | [+0.5, +18.6] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | gpt-6.3-astra | minicpmv47_35b_a3b_fp8 | +16.0 [+2.9, +27.9] | 0.015 | 0.126 | [+3.9, +28.1] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | internvl35_14b | minicpmv47_35b_a3b_fp8 | -41.4 [-55.2, -13.8] | 0.003 | 0.032 | [-64.5, -17.0] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | kimivl_a3b_thinking2506_freetext | minicpmv47_35b_a3b_fp8 | -37.7 [-52.1, -14.4] | 0.002 | 0.023 | [-58.9, -15.9] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | ovis25_9b | minicpmv47_35b_a3b_fp8 | -42.6 [-55.7, -19.1] | 0.000 | 0.004 | [-62.4, -22.6] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | qwen36_27b_fp8 | minicpmv47_35b_a3b_fp8 | +4.9 [-5.7, +16.1] | 0.393 | 0.786 | [-2.1, +12.5] | 54 / 17 / 28 |
| Q-WARM | pair-level balanced accuracy | qwen36_35b_a3b_fp8 | minicpmv47_35b_a3b_fp8 | -1.2 [-12.2, +11.8] | 0.874 | 0.874 | [-14.5, +11.5] | 54 / 17 / 28 |

## Rank intervals (joint cluster bootstrap; main headlines only)

- Q-WARM: pair-level balanced accuracy (54 units, 17 buildings, 28 walks): gemini-4-neon 1–4, claude-fable-5-2 1–7, claude-sonnet-5-5 1–7, gpt-6.3-astra 2–6, gpt-6.2-astra 1–7, gemini-4-hydrogen 2–7, gpt-6.2-sol 4–9, qwen36_27b_fp8 4–10, minicpmv47_35b_a3b_fp8 8–10, qwen36_35b_a3b_fp8 6–11, glm46v_flash 10–11, kimivl_a3b_thinking2506_freetext 12–14, internvl35_14b 12–14, ovis25_9b 12–14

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
| claude-fable-5-2 | Q-PA | 1808 | 0.0 |
| claude-fable-5-2 | Q-HS | 5208 | 0.0 |
| claude-fable-5-2 | Q-ST | 1580 | 0.0 |
| claude-fable-5-2 | Q-RS | 2442 | 0.0 |
| claude-fable-5-2 | Q-WARM | 2232 | 0.0 |
| claude-fable-5-2 | Q-SP | 798 | 0.0 |
| claude-fable-5-2 | Q-SH | 2180 | 0.0 |
| claude-fable-5-2 | Q-ES | 488 | 0.0 |
| claude-fable-5-2 | Q-PO | 894 | 0.0 |
| claude-fable-5-2 | Q-MR | 458 | 0.0 |
| claude-fable-5-2 | Q-DS | 484 | 0.0 |
| claude-fable-5-2 | Q-OS | 462 | 0.0 |
| claude-fable-5-2 | Q-SU | 150 | 0.0 |
| claude-fable-5-2 | Q-GD | 362 | 0.3 |
| claude-fable-5-2 | Q-HOT | 12 | 0.0 |
| claude-sonnet-5-5 | Q-PA | 1808 | 0.0 |
| claude-sonnet-5-5 | Q-HS | 5208 | 0.0 |
| claude-sonnet-5-5 | Q-ST | 1580 | 0.0 |
| claude-sonnet-5-5 | Q-RS | 2442 | 0.0 |
| claude-sonnet-5-5 | Q-WARM | 2232 | 0.0 |
| claude-sonnet-5-5 | Q-SP | 798 | 0.0 |
| claude-sonnet-5-5 | Q-SH | 2180 | 0.0 |
| claude-sonnet-5-5 | Q-ES | 488 | 0.0 |
| claude-sonnet-5-5 | Q-PO | 894 | 0.0 |
| claude-sonnet-5-5 | Q-MR | 458 | 0.0 |
| claude-sonnet-5-5 | Q-DS | 484 | 0.0 |
| claude-sonnet-5-5 | Q-OS | 462 | 0.0 |
| claude-sonnet-5-5 | Q-SU | 150 | 0.0 |
| claude-sonnet-5-5 | Q-GD | 362 | 0.0 |
| claude-sonnet-5-5 | Q-HOT | 12 | 0.0 |
| gemini-4-hydrogen | Q-PA | 1808 | 0.0 |
| gemini-4-hydrogen | Q-HS | 5208 | 0.0 |
| gemini-4-hydrogen | Q-ST | 1580 | 0.0 |
| gemini-4-hydrogen | Q-RS | 2442 | 0.0 |
| gemini-4-hydrogen | Q-WARM | 2232 | 0.0 |
| gemini-4-hydrogen | Q-SP | 798 | 0.0 |
| gemini-4-hydrogen | Q-SH | 2180 | 0.0 |
| gemini-4-hydrogen | Q-ES | 488 | 0.0 |
| gemini-4-hydrogen | Q-PO | 894 | 0.0 |
| gemini-4-hydrogen | Q-MR | 458 | 0.0 |
| gemini-4-hydrogen | Q-DS | 484 | 0.0 |
| gemini-4-hydrogen | Q-OS | 462 | 0.0 |
| gemini-4-hydrogen | Q-SU | 150 | 0.0 |
| gemini-4-hydrogen | Q-GD | 362 | 0.0 |
| gemini-4-hydrogen | Q-HOT | 12 | 0.0 |
| gemini-4-neon | Q-PA | 1808 | 0.0 |
| gemini-4-neon | Q-HS | 5208 | 0.0 |
| gemini-4-neon | Q-ST | 1580 | 0.0 |
| gemini-4-neon | Q-RS | 2442 | 0.0 |
| gemini-4-neon | Q-WARM | 2232 | 0.0 |
| gemini-4-neon | Q-SP | 798 | 0.0 |
| gemini-4-neon | Q-SH | 2180 | 0.0 |
| gemini-4-neon | Q-ES | 488 | 0.0 |
| gemini-4-neon | Q-PO | 894 | 0.0 |
| gemini-4-neon | Q-MR | 458 | 0.0 |
| gemini-4-neon | Q-DS | 484 | 0.0 |
| gemini-4-neon | Q-OS | 462 | 0.0 |
| gemini-4-neon | Q-SU | 150 | 0.0 |
| gemini-4-neon | Q-GD | 362 | 0.0 |
| gemini-4-neon | Q-HOT | 12 | 0.0 |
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
| gpt-6.2-astra | Q-PA | 1808 | 0.0 |
| gpt-6.2-astra | Q-HS | 5208 | 0.0 |
| gpt-6.2-astra | Q-ST | 1580 | 0.0 |
| gpt-6.2-astra | Q-RS | 2442 | 0.0 |
| gpt-6.2-astra | Q-WARM | 2232 | 0.0 |
| gpt-6.2-astra | Q-SP | 798 | 0.0 |
| gpt-6.2-astra | Q-SH | 2180 | 0.0 |
| gpt-6.2-astra | Q-ES | 488 | 0.0 |
| gpt-6.2-astra | Q-PO | 894 | 0.0 |
| gpt-6.2-astra | Q-MR | 458 | 0.0 |
| gpt-6.2-astra | Q-DS | 484 | 0.0 |
| gpt-6.2-astra | Q-OS | 462 | 0.0 |
| gpt-6.2-astra | Q-SU | 150 | 0.0 |
| gpt-6.2-astra | Q-GD | 362 | 0.0 |
| gpt-6.2-astra | Q-HOT | 12 | 0.0 |
| gpt-6.2-sol | Q-PA | 1808 | 0.0 |
| gpt-6.2-sol | Q-HS | 5208 | 0.0 |
| gpt-6.2-sol | Q-ST | 1580 | 0.0 |
| gpt-6.2-sol | Q-RS | 2442 | 0.0 |
| gpt-6.2-sol | Q-WARM | 2232 | 0.0 |
| gpt-6.2-sol | Q-SP | 798 | 0.0 |
| gpt-6.2-sol | Q-SH | 2180 | 0.0 |
| gpt-6.2-sol | Q-ES | 488 | 0.0 |
| gpt-6.2-sol | Q-PO | 894 | 0.0 |
| gpt-6.2-sol | Q-MR | 458 | 0.0 |
| gpt-6.2-sol | Q-DS | 484 | 0.0 |
| gpt-6.2-sol | Q-OS | 462 | 0.0 |
| gpt-6.2-sol | Q-SU | 150 | 0.0 |
| gpt-6.2-sol | Q-GD | 362 | 0.0 |
| gpt-6.2-sol | Q-HOT | 12 | 0.0 |
| gpt-6.3-astra | Q-PA | 1808 | 0.0 |
| gpt-6.3-astra | Q-HS | 5208 | 0.0 |
| gpt-6.3-astra | Q-ST | 1580 | 0.0 |
| gpt-6.3-astra | Q-RS | 2442 | 0.0 |
| gpt-6.3-astra | Q-WARM | 2232 | 0.0 |
| gpt-6.3-astra | Q-SP | 798 | 0.0 |
| gpt-6.3-astra | Q-SH | 2180 | 0.0 |
| gpt-6.3-astra | Q-ES | 488 | 0.0 |
| gpt-6.3-astra | Q-PO | 894 | 0.0 |
| gpt-6.3-astra | Q-MR | 458 | 0.0 |
| gpt-6.3-astra | Q-DS | 484 | 0.0 |
| gpt-6.3-astra | Q-OS | 462 | 0.0 |
| gpt-6.3-astra | Q-SU | 150 | 0.0 |
| gpt-6.3-astra | Q-GD | 362 | 0.0 |
| gpt-6.3-astra | Q-HOT | 12 | 0.0 |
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


