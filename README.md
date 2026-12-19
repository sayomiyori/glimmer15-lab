# glimmer15-lab

Hands-on measurements of **Muse Glimmer 1.5 30B** (Meta, Apache 2.0, dense, multimodal) on a single RTX 3090. Sibling of [`qwen4-35b-a3b-lab`](https://github.com/sayomiyori/qwen4-35b-a3b-lab): same stdlib-only probe harness, same style of reporting.

[Русская версия](README.ru.md)

> **Status: first pass (2026-12-19).** One weight set, one engine, one card, no speculative decoding yet. This is a baseline, not a tuning result. The model was released one day before these runs.

## TL;DR

`UD-Q4_K_XL` (unsloth GGUF, 14.6 GiB), `llama.cpp` build 13413, 1x RTX 3090, 32K context, `-fa on`, `-ngl 99`, **`reasoning_effort=low`**, no drafter.

| Probe | Result |
|---|---|
| Short code (`short_code.py`, 600 tok, 3 runs) | **56.3 tok/s** (56.2 / 56.3) |
| Short code, `reasoning_effort=medium` | 46.7 tok/s |
| Long code (`btree.py`, 6,956 tok out) | **47.3 tok/s**, compiles, 10/10 classes, TTFT 1.88 s |
| Public HumanEval (164 tasks, pass@1) | **160/164 (97.6 %)**, wall 1,038.7 s, aggregate **45.5 tok/s** wall |
| Refusal battery (10 borderline prompts, `max_tokens` 1200) | **0/10** refusals |

## Read this before comparing with Qwen4-35B-A3B

1. **Not an MoE.** Glimmer 1.5 is a dense ~30B model. Every token reads all weights, so single-card decode is bandwidth-bound: ~50 tok/s here against 680+ tok/s for Qwen4-35B-A3B in the sibling lab. That gap is mostly architecture plus the fact that the Qwen numbers use `seppia` with a `DFlash2` drafter. A fair speed comparison needs the Glimmer drafter, which is not measured yet.
2. **Reasoning cannot be turned off.** `enable_thinking: false` is ignored by the Glimmer chat template. The only control is `reasoning_effort` (`low` / `medium` / `high` / `xhigh`, default `xhigh`). The Qwen4 numbers were taken with thinking off, so quality numbers here (HumanEval) are **with** short reasoning and are not like-for-like.
3. **Reasoning tokens eat `max_tokens`.** The sibling harness uses `max_tokens: 220` in `refusal.py`; with Glimmer the answer comes back empty and the harness counts it as a refusal (we first got a false 10/10). `refusal.py` here uses 1200.
4. **Decode metric.** `humaneval_probe.py` prints `mean_decode_tps=97.0`; it counts only visible `content` tokens, not reasoning, so it is inflated. Use the wall-clock aggregate (`agg_wall_tps=45.5`).

## What changed in `bench/`

Copied from `qwen4-35b-a3b-lab/bench`. Only change: the request now sends

```json
"chat_template_kwargs": {"enable_thinking": false, "reasoning_effort": "<GLIMMER_EFFORT, default low>"}
```

and `refusal.py` uses `max_tokens: 1200`. Select the effort with `GLIMMER_EFFORT=low|medium|high|xhigh`.

## Reproduce

```bash
# llama.cpp b13413 needs CUDA 13 runtime libs on LD_LIBRARY_PATH, otherwise it silently falls back to CPU
CUDA_VISIBLE_DEVICES=1 llama-server -m Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf \
  -ngl 99 -fa on -c 32768 --host 127.0.0.1 --port 8013 --jinja

export GLIMMER_EFFORT=low
python bench/short_code.py http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
python bench/btree.py      http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
python bench/refusal.py    http://127.0.0.1:8013 muse-glimmer-1.5-30b
python bench/humaneval_probe.py http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
```

Raw outputs: [`results/`](results/). Launch script: [`scripts/run_llamacpp_gpu1.sh`](scripts/run_llamacpp_gpu1.sh) (adapt the paths).

## Setup

| Part | Detail |
|---|---|
| GPU | RTX 3090 24 GiB (one card; GPU 1 of a 3x3090 host) |
| CPU / RAM | AMD EPYC 7543, 503 GiB |
| Driver | NVIDIA 580.196.07 |
| Engine | `llama.cpp` `1.2.0-dev` build 13413 (`b8d32bd4f`), CUDA 13.2 runtime |
| Weights | [`unsloth/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF) `UD-Q4_K_XL` |
| Model | [`meta-models/Muse-Glimmer-1.5-30B`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) |
| VRAM in use | ~16 GiB at 32K context |

## Not measured yet

- Other quants on disk: `UD-IQ4_XS`, `Q8_0`.
- The `dflash` drafter GGUF and whether this `llama.cpp` build can use it.
- Official `INT4` checkpoint on vLLM (needs the Glimmer tool parser).
- Multimodal input (`mmproj`), long-context needle/depth, concurrency, the tool-calling agent loop.
- `reasoning_effort` `high` / `xhigh` on quality probes.

## Caveats

- Single card, single run per probe, one day after release; engine support is moving fast.
- HumanEval is run with `reasoning_effort=low`, `temperature` as set in the harness; scores are not comparable with thinking-off runs.
- Community claims about this model (e.g. a Hacker News thread called it better than Qwen 4 35B on one personal test prompt, another user called its image-to-HTML "barely usable") are anecdotes, not measurements.

License: MIT for this repository's code; the model has its own license (Apache 2.0 per the model card).
