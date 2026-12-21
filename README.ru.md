# glimmer15-lab

Практические замеры **Muse Glimmer 1.5 30B** (Meta, Apache 2.0, плотная мультимодальная модель) на RTX 3090 с полным набором проб также на **Qwen4-35B-A3B** в одинаковых условиях (`reasoning_effort=low|medium|high|xhigh|off`). Парный репозиторий к [`qwen4-35b-a3b-lab`](https://github.com/sayomiyori/qwen4-35b-a3b-lab) и [`3x3090-moe-flash-lab`](https://github.com/sayomiyori/3x3090-moe-flash-lab) (GLM-5.3-Flash и DeepSeek-V4.1-Flash-1214 на том же стенде 3×3090).

[English version](README.md)

> **Общее сравнение 4 моделей:** см. флагманский хаб [`rtx3090-llm-benchmarks`](https://github.com/sayomiyori/rtx3090-llm-benchmarks) ([интерактивный дашборд](https://sayomiyori.github.io/rtx3090-llm-benchmarks/)) с SVG-графиками по **Qwen4-35B-A3B**, **Glimmer 1.5 30B**, **GLM-5.3-Flash** и **DeepSeek-V4.1-Flash-1214**.

> **Статус: 21.12.2026.** Полный прогон Glimmer 1.5 (`llama.cpp` b13413/b13559, `llamAmpere v0.9.1.2`, **`glimmer-turbo`**) против Qwen4-35B-A3B (`seppia` + `llama.cpp` b13413), включая `panel`, `club_probe`, `realdepth`, `long_gen`, `batch 1/4/8`, агентный цикл на 9 задач и честный свип уровней рассуждения (`--max-tokens 16384`). Новые рекорды Glimmer 1.5 на 1× RTX 3090 у **`glimmer-turbo` (`dflash-BF16`)**: **404,9 средн. / 426,9 прогрет.** `short_code`, **301,9** `btree`, **92,1** декод @91K, **207,0 / 365,7 / 375,4** `batch`, **6,8 с/задача** агент.

## Коротко

Лучший конфиг Glimmer: **`UD-IQ4_XS` + драфтер `dflash2` (`--spec-draft-n-max 16`), 1× RTX 3090, контекст 128K, KV `q8_0`, `-kvu`, `reasoning_effort=low`**.

| Метрика (`low`, 1× RTX 3090, 128K) | Glimmer 1.5 30B лучший (`llama.cpp` + dflash2) | Qwen4-35B-A3B лучший (`seppia` + DFlash2) |
|---|---:|---:|
| Декод `short_code` | **363,1 ток/с** | **575,8 ток/с** (`low`) / 667,1 (`off`) |
| `btree` (~5–12K ток.) | 268,6 ток/с, компилируется | 1 007,5\* ток/с (`low`), 484,0 (`off`), компилируется |
| HumanEval (`--max-tokens 16384`, pass@1) | **161/164 (98,2 %)** (`low`, conc=8) | 154/164 (93,9 %) `low` / **160/164 (97,6 %) `xhigh`** |
| HumanEval по стене | 273,9 ток/с (conc=8) / 144,2 (conc=1) | **492,9 ток/с** (`low`) / 577,1 (`off`, conc=1) |
| Агентный цикл (9 задач, serial) | **9/9**, 7,8 с/задача | **9/9**, **3,4 с/задача** |
| Панель качества (7 проверок) | **7/7** | 5/7 (`tool` / `catalog` не проходят формат) |
| `batch` 1 / 4 / 8 (агрегат ток/с) | 157,3 / 286,8 / 323,2 | **469,2 / 487,2 / 487,8** |
| `realdepth` префилл / декод (~91K/104K) | 1 267 / 70,3 ток/с | **6 851 / 411,7 ток/с** |
| `long_gen` (1 500 ток., русский текст) | 57,7 ток/с | **236,9 ток/с** |
| Needle на ~100K | 2/2 | 2/2 |
| Отказы (10 запросов, `MAX_TOKENS=8192`) | 1/10 (`low`), 0/10 (`high`) | **0/10** (все уровни) |

Главные выводы:
- **Бюджет токенов решает.** Старый лимит 1 024 токена обрезал Qwen4 `low` до 150/164 (ложный разрыв +7,3 п.п.). При `--max-tokens 16384` Glimmer `low` даёт **161/164 (98,2 %)** против Qwen4 `low` **154/164 (93,9 %)** (+4,3 п.п. / 7 задач).
- **Уровни рассуждения ведут себя противоположно.** Glimmer насыщен уже на `low` (161 → 159 от `low` к `xhigh`, но тратит **в 8,3× больше токенов**: 44K → 366K). Qwen4 растёт (`153 → 154 → 157 → 160/164`), достигая **97,6 %** на `xhigh` при **498 ток/с по стене**!
- **Формат и масштабирование.** Glimmer держит **7/7** на `panel` (Qwen4 — 4–5/7) и масштабируется до 8 потоков на `llama.cpp` (`157 → 323 ток/с`), тогда как `seppia` однопоточна (`469 → 488 ток/с`).
- **Разрыв скорости архитектурный.** Glimmer плотная (~30B на токен), Qwen4 — MoE (~3B активных). На одинаковом `llama.cpp` без драфтера: `short_code` 55,5 против 144,9 ток/с (2,6×), префилл `realdepth` 1 288 против 3 677 ток/с (2,9×).

\* 1 007,5 ток/с в `btree` у Qwen4 `seppia` `low` — скорость декода по данным движка на сильно повторяющемся коде после 12,7 с рассуждения; для сравнения моделей берите `agg_wall_tps` из HumanEval.

## Полный набор проб (`reasoning_effort=low`, 128K, KV `q8_0`)

Генерируется командой `python scripts/summarize.py results`:

| Конфиг | panel | club T=.6 эссе / код | club T=0 эссе / код | realdepth префилл, декод (ток/с) | long_gen | batch 1/4/8 (агрегат ток/с) | агент serial: pass, с/задача | агент x4: pass, ток/с |
|---|---|---|---|---|---|---|---|---|
| Glimmer IQ4_XS + dflash2, 1 GPU | **7/7** | 71,1 / 132,3 | 67,2 / 126,0 | 1 267 @90 913, 70,3 | 57,7 | 157,3 / 286,8 / 323,2 | 9/9, 7,8 | 9/9, 126,8 |
| Glimmer Q4_K_XL + dflash2, 1 GPU | **7/7** | 72,3 / 125,2 | 72,9 / 156,2 | 1 271 @90 913, 71,3 | 62,0 | 155,7 / 284,9 / 327,3 | 9/9, 7,3 | 9/9, 176,7 |
| Glimmer IQ4_XS, без драфтера, 1 GPU | **7/7** | 44,9 / 45,0 | 44,9 / 44,9 | 1 288 @90 913, 30,7 | 52,1 | 44,8 / 147,9 / 253,5 | 9/9, 25,3 | 9/9, 96,4 |
| Qwen4 `seppia` + DFlash2 (`low`) | 5/7 | **252,0 / 405,2** | **314,2 / 474,1** | **6 851 @104 055, 411,7** | **236,9** | **469,2 / 487,2 / 487,8** | **9/9, 3,4** | **9/9, 331,2** |
| Qwen4 `llama.cpp`, без драфтера (`low`) | 4/7 | 123,7 / 123,7 | 123,5 / 123,7 | 3 677 @104 055, 111,7 | 215,1 | 119,5 / 278,3 / 374,9 | 8/9, 16,1 | 9/9, 184,0 |

## Свип уровней рассуждения (HumanEval `--max-tokens 16384`, Refusal `MAX_TOKENS=8192`)

| Модель / Движок | Уровень | HumanEval pass@1 | Всего ток. | Стена, с | agg_wall ток/с | Отказы |
|---|---|---:|---:|---:|---:|---:|
| Glimmer IQ4_XS + dflash2 (1 GPU, conc=8) | `low` | **161/164 (98,2 %)** | 44 042 | 160,8 | 273,9 | 1/10 |
| Glimmer IQ4_XS + dflash2 (1 GPU, conc=8) | `medium` | 160/164 (97,6 %) | 145 723 | 539,3 | 270,2 | 1/10 |
| Glimmer IQ4_XS + dflash2 (1 GPU, conc=8) | `high` | 159/164 (97,0 %) | 312 425 | 1 126,9 | 277,3 | 0/10 |
| Glimmer IQ4_XS + dflash2 (1 GPU, conc=8) | `xhigh` | 159/164 (97,0 %) | 365 647 | 1 417,2 | 258,0 | 1/10 |
| Qwen4 `seppia` + DFlash2 (1 GPU, conc=1) | `off` | 153/164 (93,3 %) | 33 022 | 57,2 | **577,1** | 0/10 |
| Qwen4 `seppia` + DFlash2 (1 GPU, conc=1) | `low` | 154/164 (93,9 %) | 80 366 | 163,0 | 492,9 | 0/10 |
| Qwen4 `seppia` + DFlash2 (1 GPU, conc=1) | `high` | 157/164 (95,7 %) | 151 359 | 303,6 | 498,6 | 0/10 |
| Qwen4 `seppia` + DFlash2 (1 GPU, conc=1) | `xhigh` | **160/164 (97,6 %)** | 110 361 | 221,6 | 498,0 | 0/10 |

## Свип конфигов Glimmer (1× RTX 3090, `short_code`, `reasoning_effort=low`)

По 3 прогона, ток/с. Сырые данные: [`results/sweep1_low.tsv`](results/sweep1_low.tsv), [`results/sweep2_low.tsv`](results/sweep2_low.tsv).

| Конфиг | ток/с | Принятие |
|---|---:|---:|
| `UD-Q4_K_XL`, без драфтера (база) | 57,1 | - |
| `UD-IQ4_XS`, без драфтера | 55,5 | - |
| Q4_K_XL + dflash2, `n_max=3` (по умолчанию) | 150,3 | 82 % |
| Q4_K_XL + dflash2, `n_max=5` | 212,9 | 75 % |
| Q4_K_XL + dflash2, `n_max=8` | 249,9 | 61 % |
| Q4_K_XL + dflash2, `n_max=12` | 297,7 | 47 % |
| Q4_K_XL + dflash2, `n_max=16` | 335,4 | 44 % |
| Q4_K_XL + dflash2, `n_max=24` / `32` | 336,3 / 335,1 | 44 % (идентично) |
| Q4_K_XL + dflash2 `n_max=16`, `--spec-draft-p-min 0.3` | 329,3 | 47 % |
| Q4_K_XL + dflash2 `n_max=16`, 128K, KV `q8_0` | 318,9 | 43 % |
| Q4_K_XL + dflash2 `n_max=16`, 128K, KV `q4_0` | 360,8 (322–381, шумно) | 40 % |
| **IQ4_XS + dflash2 `n_max=16`** | **372,5** | 53 % |
| IQ4_XS + dflash2 `n_max=24` | 373,4 | 53 % |

## Первичный прогон проб качества (128K, KV `q8_0`, dflash2 `n_max=16`, `low`, conc=1)

*(HumanEval ниже шёл с дефолтным `--max-tokens 1024`; актуальные цифры pass@1 смотрите в таблице с бюджетом 16 384 выше.)*

| Веса / железо | short_code | btree | HumanEval (`max=1024`) | ток/с по стене | Отказы (`1200`) | Needle ~100K |
|---|---:|---:|---:|---:|---:|---|
| **IQ4_XS**, 1 GPU | **363,1** | 268,6, компилируется | 162/164 (98,8 %) | 144,2 | 0/10 | 2/2 |
| Q4_K_XL, 1 GPU | 317,9 | 254,5, компилируется | 158/164 (96,3 %) | 147,5 | 0/10 | 2/2 |
| Q8_0, 2 GPU (`-sm layer`) | 233,0 | 177,1, компилируется | 161/164 (98,2 %) | 103,4 | 0/10 | 2/2 |
| Q4_K_XL, 1 GPU, 32K, **без драфтера** | 56,3 | 47,3, компилируется | 160/164 (97,6 %) | 45,5 | 0/10 | - |

## База Qwen4-35B-A3B (`UD-IQ4_XS`, 128K, KV `q8_0`, conc=1, старый `max=1024`)

| Движок | Уровень | short_code | btree | HumanEval (`max=1024`) | ток/с по стене | Отказы | Needle |
|---|---|---:|---:|---:|---:|---:|---|
| `llama.cpp` b13413, без драфтера | `off` | 127,3 | 121,5, компилируется | 154/164 (93,9 %) | 109,7 | 0/10 | 2/2 |
| `llama.cpp` b13413, без драфтера | `low` | 144,9 | 174,8, компилируется | 150/164 (91,5 %) | 115,0 | 1/10 | 2/2 |
| `seppia` + DFlash2 + KV `seal2` | `off` | 667,1 | 484,0, компилируется | 153/164 (93,3 %) | 573,6 | 0/10 | 2/2 |
| `seppia` + DFlash2 + KV `seal2` | `low` | 575,8 | 1 007,5\*, компилируется | 150/164 (91,5 %) | 515,0 | 0/10 | 2/2 |

## Пойманные и исправленные баги измерений

1. **Тихий откат на CPU.** Без библиотек CUDA 13 в `LD_LIBRARY_PATH` `llama-server` b13413 молча уходил на CPU (9,7 ток/с). Первый свип выброшен; `scripts/srv.sh` теперь падает, если VRAM < 4 ГиБ.
2. **У Glimmer нельзя выключить рассуждение.** `enable_thinking: false` игнорируется; работает только `reasoning_effort` (`low|medium|high|xhigh`, по умолчанию `xhigh`). Старый `refusal.py` (`max_tokens: 220`) давал пустые ответы и ложные 10/10 отказов.
3. **HumanEval `max_tokens=1024` обрезает рассуждение.** Glimmer `high` показал ложные 46 %, Qwen4 `low` упал до 150/164. Невалидные прогоны удалены, актуальные сняты с `--max-tokens 16384`.
4. **Нужен `-kvu` при `-np 8`.** Без `-kvu` `llama-server` режет 128K на 8 слотов по 16K и отвечает HTTP 400 на `realdepth`. Флаг добавлен в `scripts/srv.sh`.
5. **Баг TTFT в `realdepth_probe.py`.** Раньше `ttft` фиксировался только на `delta.content`, пропуская `reasoning_content` и завышая декод (185 ток/с без драфтера!). Исправлено, все 4 конфига `llama.cpp` пересняты с `MAX_TOKENS=600`.
6. **Параллельность `seppia`.** `seppia` отвечает HTTP 503 на одновременные запросы, поэтому её `L2_*` прогоны идут с `--concurrency 1`.

## Воспроизведение

```bash
GPU=1 scripts/srv.sh iq4_df2 /path/Muse-Glimmer-1.5-30B-UD-IQ4_XS.gguf \
  -ngl 99 -fa on -c 131072 -ctk q8_0 -ctv q8_0 -np 8 \
  --spec-type draft-dflash2 -md /path/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf -ngld 99 --spec-draft-n-max 16

export REASONING_EFFORT=low
python bench/short_code.py http://127.0.0.1:8013 muse-glimmer-1.5-30b iq4_df2
python bench/humaneval_probe.py http://127.0.0.1:8013 muse-glimmer-1.5-30b iq4_df2 --max-tokens 16384 --concurrency 8
python bench/agent_loop.py --base http://127.0.0.1:8013 --model muse-glimmer-1.5-30b --label glim --parallel 1 --out results/glim_agent.jsonl
python scripts/summarize.py results
```

## Обновление движков (20–21 декабря): `glimmer-turbo`, `llama.cpp b13559` и `llamAmpere v0.9.1.2`

Те же веса (`UD-IQ4_XS`, 128K, `q8_0`, `reasoning_effort=low`, 1× RTX 3090 сток). Сырые логи: [`results/engine-refresh-dec20/`](results/engine-refresh-dec20/) и [`results/new-engines-dec21/`](results/new-engines-dec21/).

| Движок / драфтер | `short_code` | `btree` | `batch 1 / 4 / 8` (агрегат) | `realdepth` (~91K) префилл / декод | `agent_loop` (serial) |
|---|---:|---:|---:|---:|---|
| `llama.cpp b13413` (`cu132`, `dflash2 Q8_0`, `-np 8 -kvu`) | 363,1 (372,5 sweep) | 268,6, компилируется | 157,3 / 286,8 / 323,2 | 1 267 / 70,3 | 9/9, 7,8 с/задача |
| `llama.cpp b13559` (`cu135`, `dflash2 Q8_0`, `-np 8 -kvu`) | 381,5 (6,9×) | 266,1, компилируется (10 кл.) | 159,9 / 338,5 / 372,0 | 1 268 / 66,3 | - |
| `llamAmpere v0.9.1.2` (`cuda12`, `dflash2 Q8_0`, `-np 8 -kvu`) | 311,1 | 223,0, компилируется (10 кл.) | 151,8 / 294,5 / 367,0 | **1 343** (+6 %) / 49,9 | - |
| **[`glimmer-turbo`](https://github.com/NevermindNilas/glimmer-turbo) (`dflash-BF16`, tree `N=32`, `-np 1`)** | **404,9** (426,9 прогрет., **7,3×**) | **301,9**, компилируется (10 кл.) | - | 1 233 / **92,1** (+39 % к `b13559`) | **9/9, 6,8 с/задача** (128,4 ток/с, 54 вызова, 0,22 ремонта) |
| **[`glimmer-turbo`](https://github.com/NevermindNilas/glimmer-turbo) (`dflash-BF16`, `df2`, `-np 8 -kvu`)** | 396,5 (396,5–396,6) | - | **207,0 / 365,7 / 375,4** (0 ош.) | - | - |

`glimmer-turbo` tree (`-np 1`) `club_probe` (`wall_tps`): T=0,6 **90,8** эссе / **171,2** код (+28 %/+29 % к `b13413`), T=0 **97,7** / **154,1** (+45 %/+22 %).

Заметки:
- **Подводный камень с драфтером (`glimmer-turbo`):** `ggml_dflash2_lattice` требует `GGML_TYPE_BF16` (`Q8_0` драфтер падает на старте). Нужен открытый Unsloth `dflash-Muse-Glimmer-1.5-30B-BF16.gguf` (5,2 ГиБ); `meta-models` остаётся под HTTP 403. Сборка шла на чистом CUDA 12.8 `sm_86` (системные заголовки CUDA 13 падали в CCCL); `nvml.h` взят из conda-forge `cuda-nvml-dev-12.8.90`.
- У `llama.cpp b13559` архив `cudart` распаковывается в соседнюю директорию — добавьте обе директории в `LD_LIBRARY_PATH`, иначе сервер молча откатится на CPU.

## Стенд

| Часть | Деталь |
|---|---|
| GPU | 3× RTX 3090 24 ГиБ (`sm_86`, BAR1 P2P OK по всем 6 парам) |
| CPU / RAM | AMD EPYC 7543 / 503 ГиБ DDR4 |
| Драйвер | NVIDIA 580.196.07 |
| Движки | `llama.cpp` `1.2.0-dev` build 13413 (`b8d32bd4f`), рантайм CUDA 13.2; `seppia` 0.6.x для Qwen4 |
| Веса Glimmer | [`unsloth/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF): `UD-IQ4_XS` (14,6 ГиБ), `UD-Q4_K_XL` (14,6 ГиБ), `Q8_0` (27,6 ГиБ); драфтер `dflash/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf` (2,8 ГиБ) |
| Веса Qwen4 | `UD-IQ4_XS` из [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) |

## Не сделано / заблокировано

- **Официальный `INT4` и vLLM:** Hugging Face отвечает HTTP 403 `This model is not available in your region` для `meta-models/Muse-Glimmer-1.5-30B-INT4`. Обход не применялся.
- **`-sm tensor`** роняет `llama-server` b13413 при старте (и `Q8_0`, и `IQ4_XS`, 2 GPU). Измерен только `-sm layer`.
- **`concurrency.py`** рассчитан на связку из двух движков (`seppia` + `Strata`); параллельная нагрузка покрыта `batch.py` и `agent_loop.py --parallel 4`.
- Мультимодальный вход (`mmproj`) не имеет пробы в этом харнессе.

Лицензия: MIT для кода репозитория; у весов модели своя лицензия (Apache 2.0 по карточке модели).
