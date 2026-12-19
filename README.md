# glimmer15-lab

Hands-on measurements of **Muse Glimmer 1.5 30B** (Meta, Apache 2.0, dense, multimodal) on RTX 3090s, with the same probes also run on **Qwen4-35B-A3B** under identical conditions. Sibling of [`qwen4-35b-a3b-lab`](https://github.com/sayomiyori/qwen4-35b-a3b-lab): same stdlib-only probe harness, same style of reporting.

[Русская версия](README.ru.md)

> **Status: 2026-12-19, one day after the model release.** One host (3x RTX 3090), one engine for Glimmer (`llama.cpp` b13413), engine support is moving fast. Numbers are a snapshot, not a verdict.

## TL;DR

Best Glimmer config found: **`UD-IQ4_XS` + `dflash2` drafter (`--spec-draft-n-max 16`), 1x RTX 3090, 128K context, KV `q8_0`, `reasoning_effort=low`**.

| | Glimmer 1.5 30B best | Qwen4-35B-A3B best (`seppia` + DFlash2) |
|---|---:|---:|
| `short_code` decode | **363 tok/s** | **576 tok/s** (`low`) / 667 (`off`) |
| HumanEval (164, pass@1) | **162/164 (98.8 %)** | 150/164 (91.5 %) `low` / 153/164 (93.3 %) `off` |
| HumanEval aggregate wall | 144 tok/s | 515 tok/s `low` / 574 `off` |
| Refusals (10 prompts) | 0/10 | 0/10 |
| Needle at ~100K | 2/2 | 2/2 |
| Prefill at depth | 1,252 tok/s (83K prompt) | 6,814 tok/s (98K prompt) |

At the same reasoning level (`low`) Glimmer is more accurate on HumanEval (+7.3 pp, 12 tasks out of 164) and Qwen4 on its own best engine is about **3.5x faster on wall clock**. On identical `llama.cpp` with no drafter the gap is 2.5x (57 vs 145 tok/s). Glimmer is a dense 30B model, so this is expected.

> The HumanEval gap is 12 tasks on one run each with sampling on; treat "Glimmer is more accurate" as likely, not proven.

## Glimmer config sweep (1x RTX 3090, `short_code`, `reasoning_effort=low`)

3 runs each, tok/s. Raw: [`results/sweep1_low.tsv`](results/sweep1_low.tsv), [`results/sweep2_low.tsv`](results/sweep2_low.tsv).

| Config | tok/s | Draft acceptance |
|---|---:|---:|
| `UD-Q4_K_XL`, no drafter (baseline) | 57.1 | - |
| `UD-IQ4_XS`, no drafter | 55.5 | - |
| Q4_K_XL + dflash2, `n_max=3` (default) | 150.3 | 82 % |
| Q4_K_XL + dflash2, `n_max=5` | 212.9 | 75 % |
| Q4_K_XL + dflash2, `n_max=8` | 249.9 | 61 % |
| Q4_K_XL + dflash2, `n_max=12` | 297.7 | 47 % |
| Q4_K_XL + dflash2, `n_max=16` | 335.4 | 44 % |
| Q4_K_XL + dflash2, `n_max=24` / `32` | 336.3 / 335.1 | 44 % (identical) |
| Q4_K_XL + dflash2 `n_max=16`, `--spec-draft-p-min 0.3` | 329.3 | 47 % |
| Q4_K_XL + dflash2 `n_max=16`, 128K, KV `q8_0` | 318.9 | 43 % |
| Q4_K_XL + dflash2 `n_max=16`, 128K, KV `q4_0` | 360.8 (322-381, noisy) | 40 % |
| **IQ4_XS + dflash2 `n_max=16`** | **372.5** | 53 % |
| IQ4_XS + dflash2 `n_max=24` | 373.4 | 53 % |

What it shows:
- The drafter is the whole story: **5.9x** (Q4_K_XL) to **6.7x** (IQ4_XS) over the same weights without it. Default `n_max=3` leaves more than half of it on the table.
- `n_max` saturates at **16** (the drafter's block size); 24 and 32 produce identical statistics.
- `IQ4_XS` is ~11 % faster than `Q4_K_XL` with the drafter (smaller weights, higher acceptance).
- `ngram-mod` printed 363.7 tok/s with 100 % acceptance. **Discarded**: `short_code` repeats one prompt and the n-gram pool memorises its own previous answer (per-run range 56.9-957.7).

## Full probes on the top configs (128K ctx, KV `q8_0`, dflash2 `n_max=16`, `low`)

| Weights / hardware | short_code | btree | HumanEval | wall tok/s | Refusals | Needle ~100K |
|---|---:|---:|---:|---:|---:|---|
| **IQ4_XS**, 1 GPU | **363.1** | 268.6, compiles | **162/164 (98.8 %)** | 144.2 | 0/10 | 2/2 |
| Q4_K_XL, 1 GPU | 317.9 | 254.5, compiles | 158/164 (96.3 %) | 147.5 | 0/10 | 2/2 |
| Q8_0, 2 GPU (`-sm layer`) | 233.0 | 177.1, compiles | 161/164 (98.2 %) | 103.4 | 0/10 | 2/2 |
| Q4_K_XL, 1 GPU, 32K, **no drafter** | 56.3 | 47.3, compiles | 160/164 (97.6 %) | 45.5 | 0/10 | - |

`Q8_0` (29.6 GB) needs two cards and is slower for no measurable quality gain over `IQ4_XS`. Without the drafter: `Q8_0` 2 GPU is 37.2 tok/s.

## Qwen4-35B-A3B under the same harness (`UD-IQ4_XS`, 128K, KV `q8_0`)

`REASONING_EFFORT` is `off` (thinking disabled) or `low`. Qwen4's chat template accepts `xhigh|high|low|off`.

| Engine | Effort | short_code | btree | HumanEval | wall tok/s | Refusals | Needle |
|---|---|---:|---:|---:|---:|---:|---|
| `llama.cpp` b13413, no drafter | off | 127.3 | 121.5, compiles | 154/164 (93.9 %) | 109.7 | 0/10 | 2/2 |
| `llama.cpp` b13413, no drafter | low | 144.9 | 174.8, compiles | 150/164 (91.5 %) | 115.0 | 1/10 | 2/2 |
| `seppia` + DFlash2 + KV `seal2` | off | 667.1 | 484.0, compiles | 153/164 (93.3 %) | 573.6 | 0/10 | 2/2 |
| `seppia` + DFlash2 + KV `seal2` | low | 575.8 | 1,007.5*, compiles | 150/164 (91.5 %) | 515.0 | 0/10 | 2/2 |

\* `btree` decode of 1,007 tok/s is the engine's reported decode rate on a highly repetitive output after 12.7 s of reasoning; use the wall aggregate from HumanEval for cross-model comparison.

There is no GGUF drafter for Qwen4 (its drafter ships in `seppia`'s own format), so the `llama.cpp` rows are the like-for-like **no-drafter** comparison with Glimmer's 57 tok/s baseline.

## Read this before comparing

1. **Dense vs MoE.** Glimmer reads ~30B weights per token; Qwen4 activates ~3B. The speed gap is architectural before it is anything else.
2. **Reasoning cannot be turned off on Glimmer.** The only control is `reasoning_effort` (`low|medium|high|xhigh`, default `xhigh`); `enable_thinking=false` is ignored. All Glimmer numbers are with short reasoning. Compare with Qwen4 `low`, not `off`. Qwen4 `low` is not "thinking off" either; its `off` row is shown for reference.
3. **Reasoning tokens eat `max_tokens`.** The original `refusal.py` (`max_tokens: 220`) returned empty answers on Glimmer and the harness counted them as refusals (false 10/10, then 2/10). With 1,200 tokens both models answer. This lab's `refusal.py` uses 1,200.
4. **Decode metrics.** `humaneval_probe.py` prints `mean_decode_tps` counting only visible `content` tokens (Glimmer showed 97-672 tok/s). Use `agg_wall_tps`.
5. **Different tokenizers.** The same ~100K-character needle text is 83K tokens for Glimmer and 98K for Qwen4; prefill tok/s is therefore not strictly comparable.
6. **Engines differ.** The best Glimmer engine we could run is `llama.cpp`; Qwen4's best is `seppia`. A fair engine-for-engine row exists only for `llama.cpp` without a drafter.

## What changed in `bench/`

Copied from `qwen4-35b-a3b-lab/bench`. Only change: the request sends

```python
"chat_template_kwargs": {"reasoning_effort": "<REASONING_EFFORT, default low>"}   # "off" -> {"enable_thinking": false}
```

(`GLIMMER_EFFORT` is accepted as an alias), and `refusal.py` uses `max_tokens: 1200`. Everything else is unchanged.

## Reproduce

```bash
# llama.cpp needs the CUDA 13 runtime libs on LD_LIBRARY_PATH, otherwise it silently runs on CPU
# (our first sweep did: 9.7 tok/s). scripts/srv.sh fails the run if GPU memory stays low.
GPU=1 scripts/srv.sh iq4_df2 /path/Muse-Glimmer-1.5-30B-UD-IQ4_XS.gguf \
  -ngl 99 -fa on -c 131072 -ctk q8_0 -ctv q8_0 \
  --spec-type draft-dflash2 -md /path/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf -ngld 99 --spec-draft-n-max 16

export REASONING_EFFORT=low
python bench/short_code.py http://127.0.0.1:8013 muse-glimmer-1.5-30b iq4_df2
python bench/humaneval_probe.py http://127.0.0.1:8013 muse-glimmer-1.5-30b iq4_df2
```

[`scripts/`](scripts/) holds the sweep, the full-suite runners, the Qwen4 runner and the two-GPU runner (they read paths from env vars; see the header of each).

## Setup

| Part | Detail |
|---|---|
| GPUs | 3x RTX 3090 24 GiB, tests on one or two cards, the rest of the host stayed in production |
| CPU / RAM | AMD EPYC 7543 / 503 GiB |
| Driver | NVIDIA 580.196.07 |
| Engine | `llama.cpp` `1.2.0-dev` build 13413 (`b8d32bd4f`), CUDA 13.2 runtime; `seppia` 0.6.x for Qwen4 |
| Glimmer weights | [`unsloth/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF): `UD-IQ4_XS` (14.6 GiB), `UD-Q4_K_XL` (14.6 GiB), `Q8_0` (27.6 GiB); drafter `dflash/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf` (2.8 GiB) |
| Qwen4 weights | `UD-IQ4_XS` from [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) |

## Not done / blocked

- **Official `INT4` and vLLM:** Hugging Face answers HTTP 403 `This model is not available in your region` for `meta-models/Muse-Glimmer-1.5-30B-INT4`. Not worked around; vLLM numbers are missing.
- **`-sm tensor`** crashes `llama-server` b13413 at startup (both `Q8_0` and `IQ4_XS`, 2 GPUs). Only `-sm layer` was measured.
- Multimodal input (`mmproj`), concurrency/batching, the tool-calling agent loop, `reasoning_effort` `high`/`xhigh`, other quants (`IQ3`, `Q5`, `Q6`).
- `seppia` does not support Glimmer's architecture as far as we know; it was not tried.

## Caveats

- One run per probe, sampling as set in the harness (not greedy); HumanEval differences of a few tasks are noise.
- The first sweep in this lab was invalid (CPU fallback) and was discarded; `sweep1_low.tsv` contains only the rows measured after the fix. Its `base_q4` and `df2_n3` rows are empty (parser bug) and are re-measured in `sweep2_low.tsv`.
- Community claims (a Hacker News commenter found Glimmer better than Qwen 4 35B on one personal prompt; another called its image-to-HTML "barely usable") are anecdotes.

License: MIT for this repository's code; the model has its own license (Apache 2.0 per the model card).
