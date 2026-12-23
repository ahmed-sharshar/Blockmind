# Running models

Three runners build every request from the frozen data and send it to a model:

| Runner | Stage | Output (per model and variant) |
|---|---|---|
| `scripts/final_s1.py run` | Stage 1 points | `<out-root>/<model>/<variant>/` |
| `scripts/final_s2.py run` | Stage 2 walks | `<out-root>/<model>/<variant>/runner/` (then `final_s2.py export` writes `predictions.jsonl` beside it) |
| `scripts/final_questions.py run` | question sets | `<res>/<model>/<variant>/` |

Each run folder holds a resumable ledger (`requests.jsonl`: one started and one final row per attempt; a rerun sends
only what is missing), `predictions.jsonl` (the scored rows) and `run.json` (model version, checkpoint revision,
engine, sampling, reasoning, prompt and data hashes). A run folder is bound to its prompts, data and serving settings;
resuming with different ones is refused. A request id is the sha256 of the whole request, so the same model, prompt
and images always give the same id. Run everything from the repository root, after `scripts/materialize_images.py`.

Write new runs to a new output root (e.g. `results/mine/...`) so they do not mix with the shipped answers in
`results/`; the scorer takes any list of run folders.

## Open models (served locally)

`--model` takes a configuration tag of `REGISTRY` in `scripts/open_models_stage1.py` (Stage 1) and
`scripts/open_models_stage2.py` (Stage 2 and question sets). The runner starts the model's server on the given GPUs and
port (vLLM, or `scripts/hf_vlm_server.py` for Molmo2-8B and LLaVA-OneVision-1.5-8B), waits for it, sends the requests
and stops it.

| Tag (Stage 1; `_think` = reasoning on) | Hugging Face model | Server environment |
|---|---|---|
| `qwen36_35b_a3b_fp8`, `_think` | Qwen/Qwen3.6-35B-A3B-FP8 | vLLM 0.32 |
| `qwen36_27b_fp8`, `_think` | Qwen/Qwen3.6-27B-FP8 | vLLM 0.32 |
| `minicpmv47_35b_a3b_fp8`, `_think` | openbmb/MiniCPM-V-4.7-35B-A3B-FP8 (via the overlay below) | vLLM 0.32 |
| `glm46v_flash`, `_think` | zai-org/GLM-4.6V-Flash | vLLM 0.32 |
| `ovis25_9b`, `_think` | AIDC-AI/Ovis2.5-9B | vLLM 0.11 |
| `internvl35_14b`, `_think` | OpenGVLab/InternVL3_5-14B | vLLM 0.11 |
| `kimivl_a3b_instruct`, `kimivl_a3b_thinking2506` (run without the JSON grammar: `_freetext`) | moonshotai/Kimi-VL-A3B-Instruct, -Thinking-2506 | vLLM 0.11 |
| `molmo2_8b` | allenai/Molmo2-8B | transformers server |
| `llavaov15_8b` | lmms-lab/LLaVA-OneVision-1.5-8B-Instruct | transformers server |

Stage 2 and the question sets use the seven reasoning models with reasoning on in every request (tags without
`_think` in `open_models_stage2.py`). Each entry records the image policy, template switches, sampling (the model card's)
and reasoning allowance; `run.json` of every shipped run records the checkpoint revision that was used.

**Setup.**

1. Two server environments (`requirements/serving_vllm011.txt`, `requirements/serving_vllm032.txt`); point the
   runner at them with `BM_VLM_ENV` and `BM_VLM2_ENV` (each the prefix of a Python environment, `<prefix>/bin/python`).
2. Download the checkpoints into the Hugging Face cache (`HF_HOME`) first: servers run with `HF_HUB_OFFLINE=1`. Use
   the revisions recorded in the shipped `run.json` files (`model_version.checkpoint_revision`) to match the results.
3. MiniCPM-V-4.7 is served from an overlay of the FP8 checkpoint with three tokenizer files fixed:
   `python scripts/make_minicpm_overlay.py` (writes `models/overlays/MiniCPM-V-4.7-35B-A3B-FP8`).
4. One model per GPU. GPUs without peer-to-peer access need `--disable-custom-all-reduce` for tensor parallelism,
   which the server command adds.

**Examples** (the shipped job list, `scripts/open_model_jobs.json`, holds the exact command of every
published open-model run):

```bash
# Stage 1, main run
python scripts/final_s1.py run --model qwen36_27b_fp8_think --gpus 0 --port 8301 --split test --variants main \
    --out-root results/mine/stage1
# Stage 1 robustness (robustness subset)
python scripts/final_s1.py run --model qwen36_27b_fp8_think --gpus 0 --port 8301 --split test --subset robustness \
    --variants stability:1,stability:2,stability:3 --out-root results/mine/stage1_robustness/stability
# Stage 2: main, text-only and free-note variants on some walks; then export the predictions
python scripts/final_s2.py run --model qwen36_27b_fp8 --gpus 0 --port 8302 --split test \
    --variants final,final_blind,final_free --out-root results/mine/stage2_test
python scripts/final_s2.py export --model qwen36_27b_fp8 --out-root results/mine/stage2_test
# question sets: with photographs and the text-only arm
python scripts/final_questions.py run --model qwen36_27b_fp8 --gpus 0 --port 8303 --scope test \
    --variants main,text_only --res results/mine/questions_test
```

**Many jobs.** `scripts/final_pool.py` runs a job list on the free GPUs, one model per GPU, longest job first, each
job in its own tmux session (`BM_GPUS=0,1,2,3` limits the GPUs; `BM_FORBIDDEN_GPUS` excludes some):

```bash
python scripts/final_pool.py --pool-dir results/mine/pool run --jobs results/mine/jobs.json --order longest
python scripts/final_pool.py --pool-dir results/mine/pool status --jobs results/mine/jobs.json
```

**Run layout and published layout.** The published runs were made in a working layout: Stage 2 and question-set main
runs split into five parts of walks (`stage2_test/p0`-`p4`, `questions_test/p0`-`p4`, robustness variants in `p0` and
`questions_test/rob_*`), Stage 1 robustness in `stage1_robustness/<group>/`. The drivers and the job list still write
that layout. In `results/` the parts of each run are merged and every run sits at `<stage>/<model>/<arm>/`
([RESULTS.md](RESULTS.md)); the scorer reads either layout, since it finds every `predictions.jsonl` below the folders
it is given.

## Closed models (APIs)

Put your keys in `.secrets.json` (`anthropic_api_key`, `openai_api_key`, `gemini_api_key`); Anthropic also reads
`ANTHROPIC_API_KEY`. Closed-model runs go through `scripts/final_closed_launch.py`, which registers the models
(GPT-6.2 Sol / Astra and GPT-6.3 Astra, Claude Sonnet 5.5 / Fable 5.2, Gemini 4 Neon / Hydrogen) and applies the
send-time settings, then runs a runner:

```bash
BM_CLAUDE_EFFORT=xhigh python scripts/final_closed_launch.py final_s1.py run --model claude-sonnet-5-5 \
    --split test --variants main --batch --max-cost 30 --out-root results/mine/stage1
```

Two drivers wrap this with the published settings, budgets on actual spend and the effort rule:

```bash
# Stage 1 (groups: main, stability, paraphrase, other, arms); chunked, provider batch API
python scripts/final_closed_s1_driver.py --model claude-sonnet-5-5 --group main --budget 30
# Stage 2 + question sets: effort check on one dev walk, then the main jobs, without stopping in between
python scripts/final_closed_s2_driver.py auto --model claude-sonnet-5-5 --budget 150
# robustness, one lane after another so variants share the prompt cache
python scripts/final_closed_s2_driver.py run --model claude-sonnet-5-5 --effort high --groups robustness \
    --jobs s2rob/stab1,s2rob/stab2,s2rob/stab3,s2rob/para,s2rob/other,s2rob/pmem --budget 70 --parallel 1
python scripts/final_closed_s2_driver.py plan --model claude-sonnet-5-5 --effort high --groups main   # print only
```

Stage 2 runs of closed models are exported through the launcher (it registers the models), with the effort setting
of the provider (`GPT62_EFFORT` for the OpenAI models, `BM_CLAUDE_EFFORT`, `BM_GEMINI_EFFORT`):
`BM_CLAUDE_EFFORT=high python scripts/final_closed_launch.py final_s2.py export --model claude-sonnet-5-5 --out-root
results/mine/stage2_test/p0`.

**Settings that change price, not requests:**

| Setting | Effect |
|---|---|
| `--batch` | provider batch API (half price; results within 24 h) |
| `GPT62_EFFORT`, `BM_CLAUDE_EFFORT`, `BM_GEMINI_EFFORT` | reasoning effort (the effort rule's level; recorded in `run.json`) |
| `GPT62_IMAGE_SCALE`, `BM_CLAUDE_IMAGE_SCALE`, `BM_GEMINI_IMAGE_SCALE` | photographs resized at send time (0.75 = 960×768 for Stage 2 and the question sets, as published; Stage 1 full size) |
| `BM_CLAUDE_CACHE_PLAN=1`, `GPT62_CACHE_PLAN=1`, `BM_GEMINI_CACHE_PLAN=1` | prompt cache only on prefixes at least 3 requests share, sent in waves so the rest read it |
| `GPT62_CACHE_KEY=1` | OpenAI cache routing per photograph set |
| `BM_GEMINI_BATCH_TOKENS` | prompt tokens per Gemini batch (the batch queue is capped per model) |

`final_closed_reuse.py` copies answers of requests that are byte-identical between the main and free-note Stage 2
variants instead of sending them twice.

**What the published closed runs cost** (provider batch prices, summed from the run ledgers; every experiment, Stage 1
and Stage 2 with the question sets, main runs and robustness arms):

| Model | Effort (Stage 1 / Stage 2 and questions) | Stage 1 | Stage 2 and question sets | Total |
|---|---|---|---|---|
| GPT-6.2 Sol | high / high | $22 | $224 | $246 |
| GPT-6.2 Astra | high / medium | $92 | $774 | $867 |
| GPT-6.3 Astra | high / high | $90 | $1,041 | $1,131 |
| Claude Sonnet 5.5 | xhigh / high | $36 | $167 | $203 |
| Claude Fable 5.2 | xhigh / high | $148 | $758 | $906 |
| Gemini 4 Neon | low / low | $49 | $720 | $770 |
| Gemini 4 Hydrogen | low / low | $22 | $341 | $363 |

## Adding a model

- Open: add an entry to `REGISTRY` in `scripts/open_models_stage1.py` (and `open_models_stage2.py` for Stage 2): checkpoint,
  server environment, template switches, image policy, sampling, reasoning parser. Check it with a small run
  (`--limit`, `--episodes`).
- Closed: register it in `scripts/final_closed_launch.py` (rates, reasoning settings, supported efforts) and pick its
  effort with the effort rule on the dev split (`final_closed_s2_driver.py effort-check`).
