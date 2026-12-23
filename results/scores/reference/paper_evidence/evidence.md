# Evidence behind the paper's claims, balanced accuracy

All numbers from the frozen scorer's code; test split; 95% building-clustered intervals. Differences in points.

## 1. Confirmatory comparisons (plan section 8: the six H headlines, Holm within each stage and model group)

### Stage 1, open (frozen 16 vs minicpmv47_35b_a3b_fp8_think) (m = 30; source `scores/reproduced/stage1_paper`)

| headline | configuration | difference [95%] | p | Holm p (plan) | Holm p (report) |
|---|---|---|---|---|---|
| S1-A: material balanced accuracy (15 options) | glm46v_flash | -4.0 [-23.7, +15.5] | 0.6395 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | glm46v_flash_think | -1.7 [-19.7, +17.2] | 0.8625 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | internvl35_14b | -11.9 [-29.9, +8.8] | 0.2750 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | internvl35_14b_think | -9.0 [-27.7, +11.2] | 0.4005 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | kimivl_a3b_instruct_freetext | -23.1 [-40.5, -0.5] | 0.0450 | **0.9000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | kimivl_a3b_thinking2506_freetext | -17.5 [-36.3, +4.1] | 0.1110 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | llavaov15_8b | -29.1 [-47.8, -5.8] | 0.0145 | **0.3190** | 0.8410 |
| S1-A: material balanced accuracy (15 options) | minicpmv47_35b_a3b_fp8 | -1.7 [-19.5, +15.6] | 0.8190 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | molmo2_8b | -13.5 [-33.3, +6.8] | 0.1825 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | ovis25_9b | -12.6 [-30.7, +8.6] | 0.2465 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | ovis25_9b_think | -3.0 [-20.5, +17.3] | 0.8535 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | qwen36_27b_fp8 | +0.6 [-18.2, +19.6] | 0.9175 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | qwen36_27b_fp8_think | +0.2 [-16.9, +19.1] | 0.8815 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | qwen36_35b_a3b_fp8 | +0.3 [-17.8, +19.2] | 0.9395 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | qwen36_35b_a3b_fp8_think | +0.9 [-17.3, +18.3] | 0.9120 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | glm46v_flash | -6.7 [-10.4, -2.5] | 0.0030 | **0.0720** | 0.1950 |
| S1-A: reflectance balanced accuracy | glm46v_flash_think | -4.6 [-8.3, -0.7] | 0.0205 | **0.4305** | 1.0000 |
| S1-A: reflectance balanced accuracy | internvl35_14b | -17.2 [-21.2, -12.8] | 0.0000 | **0.0000** | 0.0000 |
| S1-A: reflectance balanced accuracy | internvl35_14b_think | -15.0 [-19.1, -10.9] | 0.0000 | **0.0000** | 0.0000 |
| S1-A: reflectance balanced accuracy | kimivl_a3b_instruct_freetext | -12.4 [-17.0, -7.1] | 0.0000 | **0.0000** | 0.0000 |
| S1-A: reflectance balanced accuracy | kimivl_a3b_thinking2506_freetext | -8.2 [-13.2, -3.6] | 0.0015 | **0.0390** | 0.1065 |
| S1-A: reflectance balanced accuracy | llavaov15_8b | -18.8 [-23.6, -14.4] | 0.0000 | **0.0000** | 0.0000 |
| S1-A: reflectance balanced accuracy | minicpmv47_35b_a3b_fp8 | -0.2 [-2.6, +3.1] | 0.9185 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | molmo2_8b | -4.1 [-8.6, +0.1] | 0.0550 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | ovis25_9b | -6.3 [-11.1, -2.8] | 0.0015 | **0.0390** | 0.1065 |
| S1-A: reflectance balanced accuracy | ovis25_9b_think | -0.2 [-4.6, +3.6] | 0.8160 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | qwen36_27b_fp8 | -6.0 [-9.8, -1.8] | 0.0045 | **0.1035** | 0.2835 |
| S1-A: reflectance balanced accuracy | qwen36_27b_fp8_think | +0.1 [-3.8, +4.1] | 0.9680 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | qwen36_35b_a3b_fp8 | +2.7 [-1.4, +5.6] | 0.2325 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | qwen36_35b_a3b_fp8_think | +3.2 [-0.8, +6.6] | 0.1285 | **1.0000** | 1.0000 |

### Stage 1, closed (7 models) (m = 14; source `scores/reproduced/stage1_paper`)

| headline | configuration | difference [95%] | p | Holm p (plan) | Holm p (report) |
|---|---|---|---|---|---|
| S1-A: material balanced accuracy (15 options) | claude-fable-5-2 | +4.7 [-14.5, +24.1] | 0.5750 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | claude-sonnet-5-5 | +2.2 [-16.5, +21.7] | 0.7500 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | gemini-4-hydrogen | +4.5 [-14.1, +22.7] | 0.5905 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | gemini-4-neon | +5.1 [-13.6, +23.4] | 0.5485 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | gpt-6.2-astra | +6.0 [-12.8, +24.2] | 0.5005 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | gpt-6.2-sol | +7.3 [-11.6, +25.8] | 0.4230 | **1.0000** | 1.0000 |
| S1-A: material balanced accuracy (15 options) | gpt-6.3-astra | +5.2 [-13.3, +23.6] | 0.5295 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | claude-fable-5-2 | +5.9 [+0.8, +9.5] | 0.0215 | **0.2795** | 1.0000 |
| S1-A: reflectance balanced accuracy | claude-sonnet-5-5 | +3.2 [-1.0, +6.8] | 0.1465 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | gemini-4-hydrogen | -1.4 [-6.7, +2.7] | 0.3730 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | gemini-4-neon | +0.3 [-5.1, +4.7] | 0.9150 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | gpt-6.2-astra | +5.9 [+1.4, +9.5] | 0.0070 | **0.0980** | 0.4200 |
| S1-A: reflectance balanced accuracy | gpt-6.2-sol | +2.9 [-1.7, +7.6] | 0.1825 | **1.0000** | 1.0000 |
| S1-A: reflectance balanced accuracy | gpt-6.3-astra | +3.8 [-0.5, +8.0] | 0.0900 | **1.0000** | 1.0000 |

### Stage 2, open (7 vs minicpmv47_35b_a3b_fp8) (m = 24; source `scores/reproduced/stage2_all_balanced`)

| headline | configuration | difference [95%] | p | Holm p (plan) | Holm p (report) |
|---|---|---|---|---|---|
| S2-P: material type balanced accuracy | glm46v_flash | -6.0 [-32.9, +24.6] | 0.7500 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | internvl35_14b | -28.9 [-45.7, +10.5] | 0.2035 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | kimivl_a3b_thinking2506_freetext | -35.1 [-52.5, +4.4] | 0.0895 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | ovis25_9b | -24.6 [-43.1, +15.2] | 0.3200 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | qwen36_27b_fp8 | +6.0 [-20.9, +32.4] | 0.6600 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | qwen36_35b_a3b_fp8 | +3.2 [-24.4, +30.5] | 0.8080 | **1.0000** | 1.0000 |
| Q-HS: pair-level balanced accuracy | glm46v_flash | -17.2 [-25.6, -6.0] | 0.0045 | **0.0900** | 0.4500 |
| Q-HS: pair-level balanced accuracy | internvl35_14b | -35.4 [-42.8, -22.3] | 0.0000 | **0.0000** | 0.0000 |
| Q-HS: pair-level balanced accuracy | kimivl_a3b_thinking2506_freetext | -32.8 [-40.4, -17.1] | 0.0000 | **0.0000** | 0.0000 |
| Q-HS: pair-level balanced accuracy | ovis25_9b | -32.9 [-40.1, -18.7] | 0.0000 | **0.0000** | 0.0000 |
| Q-HS: pair-level balanced accuracy | qwen36_27b_fp8 | +2.0 [-5.7, +10.5] | 0.5755 | **1.0000** | 1.0000 |
| Q-HS: pair-level balanced accuracy | qwen36_35b_a3b_fp8 | +1.7 [-5.3, +9.3] | 0.6165 | **1.0000** | 1.0000 |
| Q-RS: balanced accuracy | glm46v_flash | +2.1 [-9.4, +12.0] | 0.7025 | **1.0000** | 1.0000 |
| Q-RS: balanced accuracy | internvl35_14b | -1.2 [-12.2, +8.7] | 0.7805 | **1.0000** | 1.0000 |
| Q-RS: balanced accuracy | kimivl_a3b_thinking2506_freetext | -14.7 [-25.4, -3.9] | 0.0060 | **0.1080** | 0.5880 |
| Q-RS: balanced accuracy | ovis25_9b | -10.9 [-22.8, +1.2] | 0.0800 | **1.0000** | 1.0000 |
| Q-RS: balanced accuracy | qwen36_27b_fp8 | +10.2 [+1.4, +17.8] | 0.0260 | **0.4160** | 1.0000 |
| Q-RS: balanced accuracy | qwen36_35b_a3b_fp8 | +6.8 [-1.2, +14.6] | 0.0875 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | glm46v_flash | -6.2 [-15.5, +3.6] | 0.2350 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | internvl35_14b | -16.6 [-26.9, -4.6] | 0.0055 | **0.1045** | 0.5445 |
| Q-ST: balanced accuracy | kimivl_a3b_thinking2506_freetext | -24.6 [-35.3, -11.6] | 0.0005 | **0.0105** | 0.0565 |
| Q-ST: balanced accuracy | ovis25_9b | -19.0 [-30.1, -5.0] | 0.0060 | **0.1080** | 0.5880 |
| Q-ST: balanced accuracy | qwen36_27b_fp8 | -2.1 [-10.7, +6.5] | 0.6200 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | qwen36_35b_a3b_fp8 | -2.7 [-11.3, +6.5] | 0.6005 | **1.0000** | 1.0000 |

### Stage 2, closed (7 models) (m = 28; source `scores/reproduced/stage2_all_balanced`)

| headline | configuration | difference [95%] | p | Holm p (plan) | Holm p (report) |
|---|---|---|---|---|---|
| S2-P: material type balanced accuracy | claude-fable-5-2 | +10.8 [-17.0, +38.5] | 0.4350 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | claude-sonnet-5-5 | +8.4 [-19.3, +37.4] | 0.5310 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | gemini-4-hydrogen | +12.2 [-16.8, +38.9] | 0.4095 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | gemini-4-neon | +12.3 [-16.2, +41.0] | 0.3845 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | gpt-6.2-astra | +12.1 [-15.6, +40.2] | 0.3855 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | gpt-6.2-sol | +12.0 [-15.5, +39.8] | 0.3825 | **1.0000** | 1.0000 |
| S2-P: material type balanced accuracy | gpt-6.3-astra | +11.9 [-16.4, +40.5] | 0.3905 | **1.0000** | 1.0000 |
| Q-HS: pair-level balanced accuracy | claude-fable-5-2 | +7.9 [-0.9, +18.3] | 0.0765 | **1.0000** | 1.0000 |
| Q-HS: pair-level balanced accuracy | claude-sonnet-5-5 | +9.5 [-1.2, +19.8] | 0.0825 | **1.0000** | 1.0000 |
| Q-HS: pair-level balanced accuracy | gemini-4-hydrogen | +14.2 [+4.8, +23.8] | 0.0035 | **0.0700** | 0.3535 |
| Q-HS: pair-level balanced accuracy | gemini-4-neon | +14.2 [+5.3, +27.2] | 0.0030 | **0.0630** | 0.3090 |
| Q-HS: pair-level balanced accuracy | gpt-6.2-astra | +11.6 [+3.1, +22.6] | 0.0115 | **0.2070** | 1.0000 |
| Q-HS: pair-level balanced accuracy | gpt-6.2-sol | +8.6 [+0.4, +19.9] | 0.0450 | **0.7650** | 1.0000 |
| Q-HS: pair-level balanced accuracy | gpt-6.3-astra | +13.0 [+3.9, +24.7] | 0.0060 | **0.1140** | 0.5880 |
| Q-RS: balanced accuracy | claude-fable-5-2 | +21.8 [+12.3, +31.5] | 0.0000 | **0.0000** | 0.0000 |
| Q-RS: balanced accuracy | claude-sonnet-5-5 | +19.3 [+10.2, +27.3] | 0.0005 | **0.0110** | 0.0565 |
| Q-RS: balanced accuracy | gemini-4-hydrogen | +18.7 [+10.4, +28.7] | 0.0000 | **0.0000** | 0.0000 |
| Q-RS: balanced accuracy | gemini-4-neon | +22.0 [+12.9, +31.7] | 0.0000 | **0.0000** | 0.0000 |
| Q-RS: balanced accuracy | gpt-6.2-astra | +22.5 [+13.5, +32.4] | 0.0000 | **0.0000** | 0.0000 |
| Q-RS: balanced accuracy | gpt-6.2-sol | +19.2 [+10.3, +29.7] | 0.0000 | **0.0000** | 0.0000 |
| Q-RS: balanced accuracy | gpt-6.3-astra | +23.1 [+14.4, +33.2] | 0.0000 | **0.0000** | 0.0000 |
| Q-ST: balanced accuracy | claude-fable-5-2 | +1.6 [-6.7, +12.8] | 0.5840 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | claude-sonnet-5-5 | +3.6 [-3.9, +14.8] | 0.3000 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | gemini-4-hydrogen | +2.0 [-6.1, +13.5] | 0.5030 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | gemini-4-neon | +1.2 [-7.4, +12.5] | 0.6410 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | gpt-6.2-astra | +1.6 [-7.3, +12.9] | 0.5985 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | gpt-6.2-sol | +0.9 [-8.0, +10.9] | 0.7615 | **1.0000** | 1.0000 |
| Q-ST: balanced accuracy | gpt-6.3-astra | +2.6 [-6.0, +14.2] | 0.4490 | **1.0000** | 1.0000 |

## 2. Stage 1: best closed vs best open (paired, exploratory)

| metric | closed | open | difference [95%] | p |
|---|---|---|---|---|
| material (balanced) | gpt-6.2-sol 59.5 | qwen36_35b_a3b_fp8_think 53.2 | +6.3 [-12.0, +23.7] | 0.4990 |
| reflectance (balanced) | gpt-6.2-astra 83.8 | qwen36_35b_a3b_fp8_think 81.1 | +2.7 [-1.0, +6.2] | 0.1540 |
| thermal mass, clear-cut (balanced) | gpt-6.2-astra 92.0 | qwen36_35b_a3b_fp8_think 93.4 | -1.3 [-13.6, +9.7] | 0.7730 |
| porosity, clear-cut (balanced) | gemini-4-neon 83.6 | glm46v_flash_think 76.4 | +7.1 [+1.7, +17.2] | 0.0180 |

## 3. Stage 1: reasoning on minus off (paired; BH over the 28)

| pair | metric | difference [95%] | p | q (BH) |
|---|---|---|---|---|
| qwen36_35b_a3b_fp8_think - qwen36_35b_a3b_fp8 | material (balanced) | +0.7 [-17.7, +19.1] | 0.9250 | 0.9593 |
| qwen36_35b_a3b_fp8_think - qwen36_35b_a3b_fp8 | reflectance (balanced) | +0.5 [-2.9, +4.2] | 0.7075 | 0.9425 |
| qwen36_35b_a3b_fp8_think - qwen36_35b_a3b_fp8 | thermal mass, clear-cut (balanced) | +4.3 [-6.6, +16.0] | 0.4215 | 0.6942 |
| qwen36_35b_a3b_fp8_think - qwen36_35b_a3b_fp8 | porosity, clear-cut (balanced) | +7.4 [-1.3, +15.3] | 0.1015 | 0.3158 |
| qwen36_27b_fp8_think - qwen36_27b_fp8 | material (balanced) | -0.5 [-17.7, +18.1] | 0.9920 | 0.9920 |
| qwen36_27b_fp8_think - qwen36_27b_fp8 | reflectance (balanced) | +6.1 [+1.9, +9.2] | 0.0020 | 0.0112 |
| qwen36_27b_fp8_think - qwen36_27b_fp8 | thermal mass, clear-cut (balanced) | +32.1 [+12.4, +42.8] | 0.0010 | 0.0070 |
| qwen36_27b_fp8_think - qwen36_27b_fp8 | porosity, clear-cut (balanced) | -2.8 [-16.5, +3.0] | 0.1785 | 0.4165 |
| minicpmv47_35b_a3b_fp8_think - minicpmv47_35b_a3b_fp8 | material (balanced) | +1.7 [-15.5, +19.7] | 0.8095 | 0.9444 |
| minicpmv47_35b_a3b_fp8_think - minicpmv47_35b_a3b_fp8 | reflectance (balanced) | +0.2 [-2.9, +2.8] | 0.9220 | 0.9593 |
| minicpmv47_35b_a3b_fp8_think - minicpmv47_35b_a3b_fp8 | thermal mass, clear-cut (balanced) | +2.7 [-11.4, +16.7] | 0.7875 | 0.9444 |
| minicpmv47_35b_a3b_fp8_think - minicpmv47_35b_a3b_fp8 | porosity, clear-cut (balanced) | +12.0 [+1.4, +18.1] | 0.0225 | 0.0900 |
| glm46v_flash_think - glm46v_flash | material (balanced) | +2.3 [-15.2, +20.3] | 0.7285 | 0.9425 |
| glm46v_flash_think - glm46v_flash | reflectance (balanced) | +2.1 [-1.3, +4.8] | 0.2410 | 0.4930 |
| glm46v_flash_think - glm46v_flash | thermal mass, clear-cut (balanced) | +3.3 [-15.9, +23.7] | 0.6880 | 0.9425 |
| glm46v_flash_think - glm46v_flash | porosity, clear-cut (balanced) | +27.7 [+18.5, +34.3] | 0.0000 | 0.0000 |
| ovis25_9b_think - ovis25_9b | material (balanced) | +9.6 [-9.3, +27.9] | 0.3200 | 0.5973 |
| ovis25_9b_think - ovis25_9b | reflectance (balanced) | +6.1 [+2.6, +9.2] | 0.0010 | 0.0070 |
| ovis25_9b_think - ovis25_9b | thermal mass, clear-cut (balanced) | +8.3 [-7.0, +25.0] | 0.2465 | 0.4930 |
| ovis25_9b_think - ovis25_9b | porosity, clear-cut (balanced) | -1.1 [-8.3, +7.3] | 0.9220 | 0.9593 |
| internvl35_14b_think - internvl35_14b | material (balanced) | +2.9 [-15.1, +20.4] | 0.7405 | 0.9425 |
| internvl35_14b_think - internvl35_14b | reflectance (balanced) | +2.2 [-1.0, +4.7] | 0.1785 | 0.4165 |
| internvl35_14b_think - internvl35_14b | thermal mass, clear-cut (balanced) | +7.0 [-3.3, +18.8] | 0.1580 | 0.4165 |
| internvl35_14b_think - internvl35_14b | porosity, clear-cut (balanced) | +8.9 [+2.9, +16.4] | 0.0050 | 0.0233 |
| kimivl_a3b_thinking2506_freetext - kimivl_a3b_instruct_freetext | material (balanced) | +5.6 [-13.5, +23.9] | 0.5510 | 0.8571 |
| kimivl_a3b_thinking2506_freetext - kimivl_a3b_instruct_freetext | reflectance (balanced) | +4.2 [+0.1, +8.1] | 0.0440 | 0.1540 |
| kimivl_a3b_thinking2506_freetext - kimivl_a3b_instruct_freetext | thermal mass, clear-cut (balanced) | +2.6 [-8.3, +21.0] | 0.3545 | 0.6204 |
| kimivl_a3b_thinking2506_freetext - kimivl_a3b_instruct_freetext | porosity, clear-cut (balanced) | +56.4 [+45.4, +61.7] | 0.0000 | 0.0000 |

## 4. Stage 1: material given in text minus the main run (same clear-cut points; BH)

| configuration | metric | given | main | difference [95%] | q (BH) |
|---|---|---|---|---|---|
| claude-fable-5-2 | thermal_mass, clear-cut (balanced) | 98.0 | 88.1 | +9.9 [-0.7, +25.9] | 0.1058 |
| claude-fable-5-2 | porosity, clear-cut (balanced) | 87.1 | 80.9 | +6.2 [+2.8, +11.5] | 0.0075 |
| claude-sonnet-5-5 | thermal_mass, clear-cut (balanced) | 97.3 | 87.7 | +9.6 [-0.1, +24.8] | 0.1031 |
| claude-sonnet-5-5 | porosity, clear-cut (balanced) | 82.5 | 77.9 | +4.6 [-1.3, +10.4] | 0.1705 |
| gemini-4-hydrogen | thermal_mass, clear-cut (balanced) | 100.0 | 83.6 | +16.4 [+2.2, +29.8] | 0.0715 |
| gemini-4-hydrogen | porosity, clear-cut (balanced) | 89.7 | 81.9 | +7.8 [+2.4, +12.6] | 0.0129 |
| gemini-4-neon | thermal_mass, clear-cut (balanced) | 100.0 | 89.4 | +10.6 [-0.4, +27.4] | 0.1053 |
| gemini-4-neon | porosity, clear-cut (balanced) | 89.5 | 83.6 | +5.9 [+1.6, +10.6] | 0.0225 |
| glm46v_flash | thermal_mass, clear-cut (balanced) | 80.8 | 74.4 | +6.3 [-10.0, +21.5] | 0.5566 |
| glm46v_flash | porosity, clear-cut (balanced) | 96.5 | 55.7 | +40.7 [+31.7, +47.0] | 0.0000 |
| glm46v_flash_think | thermal_mass, clear-cut (balanced) | 94.0 | 77.7 | +16.3 [-0.1, +28.3] | 0.1031 |
| glm46v_flash_think | porosity, clear-cut (balanced) | 90.6 | 76.4 | +14.2 [+7.6, +20.7] | 0.0000 |
| gpt-6.2-astra | thermal_mass, clear-cut (balanced) | 100.0 | 92.0 | +8.0 [-2.6, +23.5] | 0.1540 |
| gpt-6.2-astra | porosity, clear-cut (balanced) | 76.8 | 80.9 | -4.1 [-9.4, +3.3] | 0.3677 |
| gpt-6.2-sol | thermal_mass, clear-cut (balanced) | 100.0 | 91.0 | +9.0 [-1.6, +25.5] | 0.1297 |
| gpt-6.2-sol | porosity, clear-cut (balanced) | 74.8 | 81.0 | -6.2 [-10.6, +2.0] | 0.2340 |
| gpt-6.3-astra | thermal_mass, clear-cut (balanced) | 100.0 | 91.4 | +8.6 [-1.8, +26.1] | 0.1297 |
| gpt-6.3-astra | porosity, clear-cut (balanced) | 86.5 | 82.2 | +4.3 [-0.1, +8.9] | 0.1031 |
| internvl35_14b | thermal_mass, clear-cut (balanced) | 75.8 | 51.0 | +24.8 [+13.4, +40.8] | 0.0020 |
| internvl35_14b | porosity, clear-cut (balanced) | 78.9 | 50.0 | +28.9 [+23.8, +39.0] | 0.0000 |
| internvl35_14b_think | thermal_mass, clear-cut (balanced) | 63.2 | 57.9 | +5.3 [-6.0, +17.1] | 0.3404 |
| internvl35_14b_think | porosity, clear-cut (balanced) | 92.5 | 44.5 | +48.0 [+38.6, +54.5] | 0.0000 |
| kimivl_a3b_instruct_freetext | thermal_mass, clear-cut (balanced) | 50.0 | 50.0 | +0.0 [-9.2, +9.4] | 0.9310 |
| kimivl_a3b_thinking2506_freetext | thermal_mass, clear-cut (balanced) | 74.2 | 53.1 | +21.1 [+0.4, +36.7] | 0.0956 |
| kimivl_a3b_thinking2506_freetext | porosity, clear-cut (balanced) | 65.7 | 60.0 | +5.7 [-3.7, +14.1] | 0.2882 |
| llavaov15_8b | thermal_mass, clear-cut (balanced) | 81.1 | 77.8 | +3.3 [-12.0, +21.1] | 0.6106 |
| llavaov15_8b | porosity, clear-cut (balanced) | 50.8 | 46.8 | +4.0 [-0.5, +9.6] | 0.1297 |
| minicpmv47_35b_a3b_fp8 | thermal_mass, clear-cut (balanced) | 95.7 | 82.4 | +13.3 [-2.7, +30.7] | 0.1466 |
| minicpmv47_35b_a3b_fp8 | porosity, clear-cut (balanced) | 68.8 | 59.7 | +9.2 [+3.8, +19.7] | 0.0121 |
| minicpmv47_35b_a3b_fp8_think | thermal_mass, clear-cut (balanced) | 98.0 | 85.1 | +12.9 [+1.6, +28.5] | 0.0725 |
| minicpmv47_35b_a3b_fp8_think | porosity, clear-cut (balanced) | 72.6 | 72.4 | +0.2 [-8.8, +10.5] | 0.8872 |
| molmo2_8b | thermal_mass, clear-cut (balanced) | 55.3 | 59.0 | -3.7 [-25.2, +7.0] | 0.3409 |
| molmo2_8b | porosity, clear-cut (balanced) | 38.5 | 50.0 | -11.5 [-17.5, -6.5] | 0.0000 |
| ovis25_9b | thermal_mass, clear-cut (balanced) | 81.1 | 70.5 | +10.6 [-3.9, +29.2] | 0.1740 |
| ovis25_9b | porosity, clear-cut (balanced) | 78.3 | 49.5 | +28.8 [+24.8, +40.8] | 0.0000 |
| ovis25_9b_think | thermal_mass, clear-cut (balanced) | 95.3 | 78.8 | +16.6 [+1.3, +27.3] | 0.0770 |
| ovis25_9b_think | porosity, clear-cut (balanced) | 90.4 | 52.3 | +38.1 [+28.2, +44.8] | 0.0000 |
| qwen36_27b_fp8 | thermal_mass, clear-cut (balanced) | 75.4 | 55.0 | +20.5 [+2.5, +35.7] | 0.0715 |
| qwen36_27b_fp8 | porosity, clear-cut (balanced) | 69.4 | 63.2 | +6.1 [-0.3, +14.8] | 0.1058 |
| qwen36_27b_fp8_think | thermal_mass, clear-cut (balanced) | 96.0 | 87.0 | +9.0 [-0.0, +26.0] | 0.1031 |
| qwen36_27b_fp8_think | porosity, clear-cut (balanced) | 86.7 | 63.8 | +23.0 [+16.0, +29.3] | 0.0000 |
| qwen36_35b_a3b_fp8 | thermal_mass, clear-cut (balanced) | 96.0 | 89.0 | +7.0 [-5.2, +23.7] | 0.2662 |
| qwen36_35b_a3b_fp8 | porosity, clear-cut (balanced) | 76.3 | 61.7 | +14.6 [+8.7, +24.8] | 0.0000 |
| qwen36_35b_a3b_fp8_think | thermal_mass, clear-cut (balanced) | 98.7 | 94.0 | +4.7 [-5.5, +18.0] | 0.3292 |
| qwen36_35b_a3b_fp8_think | porosity, clear-cut (balanced) | 92.5 | 71.0 | +21.5 [+14.2, +28.1] | 0.0000 |

## 5. Stage 1: thermal mass on clear-cut points whose material the configuration named correctly

| configuration | points | thermal band right [95%] |
|---|---|---|
| qwen36_35b_a3b_fp8_think | 113 | 100.0 [84.7, 99.9] |
| gpt-6.2-sol | 121 | 99.0 [83.1, 99.5] |
| claude-fable-5-2 | 116 | 97.7 [80.0, 99.2] |
| gpt-6.2-astra | 125 | 97.2 [79.4, 99.0] |
| gpt-6.3-astra | 123 | 97.2 [79.2, 99.0] |
| gemini-4-neon | 116 | 96.7 [78.1, 98.8] |
| claude-sonnet-5-5 | 115 | 96.7 [77.2, 98.7] |
| qwen36_27b_fp8_think | 117 | 96.1 [75.8, 98.3] |
| qwen36_35b_a3b_fp8 | 111 | 95.4 [78.6, 98.7] |
| minicpmv47_35b_a3b_fp8 | 89 | 95.3 [72.8, 98.0] |
| llavaov15_8b | 58 | 94.4 [67.2, 97.3] |
| minicpmv47_35b_a3b_fp8_think | 96 | 92.3 [72.5, 96.8] |
| ovis25_9b_think | 103 | 88.9 [72.1, 93.0] |
| gemini-4-hydrogen | 116 | 87.0 [71.9, 95.5] |
| glm46v_flash_think | 118 | 83.8 [61.3, 91.1] |
| ovis25_9b | 92 | 81.8 [59.4, 89.8] |
| glm46v_flash | 111 | 78.5 [53.3, 86.2] |
| molmo2_8b | 55 | 68.2 [51.2, 83.8] |
| internvl35_14b_think | 98 | 63.6 [48.1, 70.4] |
| kimivl_a3b_thinking2506_freetext | 63 | 57.3 [40.3, 78.2] |
| qwen36_27b_fp8 | 119 | 57.2 [42.9, 61.6] |
| internvl35_14b | 78 | 51.7 [39.3, 58.7] |
| kimivl_a3b_instruct_freetext | 82 | 50.0 [37.2, 54.7] |

## 6. Knowing vs using: points whose material the configuration named right (photo vs material in text; BH)

| configuration | metric | points | from text | from photo | difference [95%] | q (BH) |
|---|---|---|---|---|---|---|
| claude-fable-5-2 | thermal_mass, clear-cut, material named right (balanced) | 116 | 100.0 | 97.7 | +2.3 [-9.9, +16.8] | 0.6906 |
| claude-fable-5-2 | porosity, clear-cut, material named right (balanced) | 473 | 89.0 | 86.9 | +2.1 [-0.5, +6.3] | 0.2400 |
| claude-sonnet-5-5 | thermal_mass, clear-cut, material named right (balanced) | 115 | 99.2 | 96.7 | +2.6 [-8.0, +17.7] | 0.6489 |
| claude-sonnet-5-5 | porosity, clear-cut, material named right (balanced) | 462 | 84.4 | 83.5 | +0.9 [-3.8, +6.9] | 0.6906 |
| gemini-4-hydrogen | thermal_mass, clear-cut, material named right (balanced) | 115 | 100.0 | 88.9 | +11.1 [-3.9, +22.5] | 0.4114 |
| gemini-4-hydrogen | porosity, clear-cut, material named right (balanced) | 449 | 91.2 | 87.6 | +3.7 [-0.4, +7.8] | 0.2123 |
| gemini-4-neon | thermal_mass, clear-cut, material named right (balanced) | 116 | 100.0 | 96.7 | +3.3 [-8.0, +18.8] | 0.6489 |
| gemini-4-neon | porosity, clear-cut, material named right (balanced) | 476 | 91.8 | 88.3 | +3.5 [-0.0, +7.0] | 0.1720 |
| glm46v_flash | thermal_mass, clear-cut, material named right (balanced) | 111 | 83.1 | 78.5 | +4.6 [-10.3, +23.4] | 0.6518 |
| glm46v_flash | porosity, clear-cut, material named right (balanced) | 316 | 97.0 | 57.1 | +39.9 [+30.5, +47.1] | 0.0000 |
| glm46v_flash_think | thermal_mass, clear-cut, material named right (balanced) | 118 | 95.9 | 83.8 | +12.1 [-3.3, +28.3] | 0.2779 |
| glm46v_flash_think | porosity, clear-cut, material named right (balanced) | 398 | 90.7 | 84.8 | +5.9 [-0.6, +12.9] | 0.2123 |
| gpt-6.2-astra | thermal_mass, clear-cut, material named right (balanced) | 125 | 100.0 | 97.2 | +2.8 [-8.6, +17.6] | 0.6489 |
| gpt-6.2-astra | porosity, clear-cut, material named right (balanced) | 482 | 79.2 | 85.7 | -6.5 [-10.3, +1.3] | 0.2688 |
| gpt-6.2-sol | thermal_mass, clear-cut, material named right (balanced) | 121 | 100.0 | 99.0 | +1.0 [-9.9, +14.1] | 0.8443 |
| gpt-6.2-sol | porosity, clear-cut, material named right (balanced) | 477 | 77.4 | 86.6 | -9.2 [-12.6, -1.6] | 0.0415 |
| gpt-6.3-astra | thermal_mass, clear-cut, material named right (balanced) | 123 | 100.0 | 97.2 | +2.8 [-8.6, +17.8] | 0.6489 |
| gpt-6.3-astra | porosity, clear-cut, material named right (balanced) | 470 | 88.5 | 86.5 | +2.0 [-1.3, +5.4] | 0.4686 |
| internvl35_14b | thermal_mass, clear-cut, material named right (balanced) | 78 | 84.5 | 51.7 | +32.8 [+14.0, +48.1] | 0.0100 |
| internvl35_14b | porosity, clear-cut, material named right (balanced) | 188 | 78.9 | 50.4 | +28.5 [+20.7, +38.9] | 0.0000 |
| internvl35_14b_think | thermal_mass, clear-cut, material named right (balanced) | 98 | 67.5 | 63.6 | +3.9 [-11.5, +19.4] | 0.6906 |
| internvl35_14b_think | porosity, clear-cut, material named right (balanced) | 275 | 92.4 | 50.6 | +41.8 [+31.3, +49.2] | 0.0000 |
| kimivl_a3b_instruct_freetext | thermal_mass, clear-cut, material named right (balanced) | 82 | 50.0 | 50.0 | +0.0 [-13.5, +13.7] | 0.9655 |
| kimivl_a3b_thinking2506_freetext | thermal_mass, clear-cut, material named right (balanced) | 62 | 73.7 | 57.8 | +16.0 [-13.6, +35.0] | 0.6489 |
| kimivl_a3b_thinking2506_freetext | porosity, clear-cut, material named right (balanced) | 279 | 68.1 | 69.0 | -0.8 [-11.0, +10.2] | 0.9655 |
| llavaov15_8b | thermal_mass, clear-cut, material named right (balanced) | 58 | 100.0 | 94.4 | +5.6 [-12.5, +27.5] | 0.6489 |
| llavaov15_8b | porosity, clear-cut, material named right (balanced) | 156 | 48.8 | 49.4 | -0.6 [-9.1, +9.1] | 0.9765 |
| minicpmv47_35b_a3b_fp8 | thermal_mass, clear-cut, material named right (balanced) | 89 | 98.6 | 95.3 | +3.2 [-10.2, +19.4] | 0.6906 |
| minicpmv47_35b_a3b_fp8 | porosity, clear-cut, material named right (balanced) | 362 | 72.2 | 63.4 | +8.9 [+3.0, +20.3] | 0.0337 |
| minicpmv47_35b_a3b_fp8_think | thermal_mass, clear-cut, material named right (balanced) | 96 | 99.2 | 92.3 | +6.9 [-5.7, +22.2] | 0.4367 |
| minicpmv47_35b_a3b_fp8_think | porosity, clear-cut, material named right (balanced) | 285 | 75.8 | 80.3 | -4.5 [-14.9, +7.3] | 0.6518 |
| molmo2_8b | thermal_mass, clear-cut, material named right (balanced) | 55 | 63.6 | 68.2 | -4.5 [-38.8, +13.2] | 0.6489 |
| molmo2_8b | porosity, clear-cut, material named right (balanced) | 316 | 42.3 | 50.0 | -7.7 [-13.4, -2.7] | 0.0180 |
| ovis25_9b | thermal_mass, clear-cut, material named right (balanced) | 92 | 95.1 | 81.8 | +13.3 [-3.2, +32.0] | 0.2400 |
| ovis25_9b | porosity, clear-cut, material named right (balanced) | 297 | 78.1 | 52.4 | +25.7 [+20.0, +40.0] | 0.0000 |
| ovis25_9b_think | thermal_mass, clear-cut, material named right (balanced) | 103 | 97.9 | 88.9 | +9.0 [-7.2, +19.7] | 0.5709 |
| ovis25_9b_think | porosity, clear-cut, material named right (balanced) | 360 | 91.5 | 58.4 | +33.0 [+22.2, +41.0] | 0.0000 |
| qwen36_27b_fp8 | thermal_mass, clear-cut, material named right (balanced) | 119 | 82.6 | 57.2 | +25.4 [+6.6, +40.2] | 0.0337 |
| qwen36_27b_fp8 | porosity, clear-cut, material named right (balanced) | 413 | 67.8 | 66.0 | +1.8 [-5.5, +10.3] | 0.6906 |
| qwen36_27b_fp8_think | thermal_mass, clear-cut, material named right (balanced) | 117 | 97.6 | 96.1 | +1.6 [-9.2, +15.9] | 0.6906 |
| qwen36_27b_fp8_think | porosity, clear-cut, material named right (balanced) | 385 | 85.7 | 69.2 | +16.5 [+9.9, +23.8] | 0.0000 |
| qwen36_35b_a3b_fp8 | thermal_mass, clear-cut, material named right (balanced) | 111 | 95.2 | 95.4 | -0.2 [-14.5, +12.5] | 0.9655 |
| qwen36_35b_a3b_fp8 | porosity, clear-cut, material named right (balanced) | 400 | 78.5 | 65.7 | +12.8 [+7.4, +25.1] | 0.0000 |
| qwen36_35b_a3b_fp8_think | thermal_mass, clear-cut, material named right (balanced) | 113 | 100.0 | 100.0 | +0.0 [-11.9, +11.8] | 0.9655 |
| qwen36_35b_a3b_fp8_think | porosity, clear-cut, material named right (balanced) | 411 | 93.6 | 76.1 | +17.5 [+9.6, +24.3] | 0.0000 |

## 7. Reasoning gain, mean over the seven pairs (building bootstrap, 2000 resamples; exploratory)

| quantity | difference [95%] | bootstrap p |
|---|---|---|
| material | +3.2 [+1.2, +5.0] | 0.0070 |
| thermal | +8.6 [+3.7, +14.6] | 0.0030 |
| porosity | +15.5 [+12.4, +18.9] | 0.0000 |
| thermal - material | +5.4 [-0.3, +11.6] | 0.0610 |
| porosity - material | +12.3 [+8.5, +16.2] | 0.0000 |
