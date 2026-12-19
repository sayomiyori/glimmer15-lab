# glimmer15-lab

Практические замеры **Muse Glimmer 1.5 30B** (Meta, Apache 2.0, плотная мультимодальная модель) на одной RTX 3090. Парный репозиторий к [`qwen4-35b-a3b-lab`](https://github.com/sayomiyori/qwen4-35b-a3b-lab): тот же харнесс на stdlib и тот же формат отчётов.

[English version](README.md)

> **Статус: первый проход (19.12.2026).** Один набор весов, один движок, одна карта, без спекулятивного декодинга. Это базовая линия, а не результат тюнинга. Модель вышла за день до замеров.

## Коротко

`UD-Q4_K_XL` (GGUF от unsloth, 14,6 ГиБ), `llama.cpp` build 13413, 1× RTX 3090, контекст 32K, `-fa on`, `-ngl 99`, **`reasoning_effort=low`**, без драфтера.

| Проба | Результат |
|---|---|
| Короткий код (`short_code.py`, 600 ток., 3 прогона) | **56,3 ток/с** (56,2 / 56,3) |
| Короткий код, `reasoning_effort=medium` | 46,7 ток/с |
| Длинный код (`btree.py`, 6 956 ток. на выходе) | **47,3 ток/с**, компилируется, 10/10 классов, TTFT 1,88 с |
| Публичный HumanEval (164 задачи, pass@1) | **160/164 (97,6 %)**, 1 038,7 с, суммарно **45,5 ток/с** по стене |
| Батарея отказов (10 пограничных запросов, `max_tokens` 1200) | **0/10** отказов |

## Прочитайте до сравнения с Qwen4-35B-A3B

1. **Это не MoE.** Glimmer 1.5 плотная модель ~30B. Каждый токен читает все веса, поэтому декод на одной карте упирается в пропускную способность памяти: здесь ~50 ток/с против 680+ ток/с у Qwen4-35B-A3B в парном репозитории. Разрыв в основном из-за архитектуры и того, что у Qwen цифры сняты на `seppia` с драфтером `DFlash2`. Честное сравнение скорости требует драфтера для Glimmer, он пока не измерен.
2. **Рассуждение отключить нельзя.** Шаблон чата Glimmer игнорирует `enable_thinking: false`. Управление только через `reasoning_effort` (`low` / `medium` / `high` / `xhigh`, по умолчанию `xhigh`). Цифры Qwen4 сняты с выключенным thinking, поэтому качество (HumanEval) здесь **с** коротким рассуждением и не сопоставимо один к одному.
3. **Токены рассуждения съедают `max_tokens`.** В `refusal.py` из парного репозитория стоит `max_tokens: 220`: у Glimmer ответ приходит пустым, и харнесс засчитывает его как отказ (сначала мы получили ложные 10/10). Здесь стоит 1200.
4. **Метрика декода.** `humaneval_probe.py` печатает `mean_decode_tps=97.0`: она считает только видимый `content`, без рассуждения, поэтому завышена. Берите суммарную скорость по стене (`agg_wall_tps=45.5`).

## Что изменено в `bench/`

Скопировано из `qwen4-35b-a3b-lab/bench`. Единственное изменение: запрос теперь отправляет

```json
"chat_template_kwargs": {"enable_thinking": false, "reasoning_effort": "<GLIMMER_EFFORT, по умолчанию low>"}
```

а `refusal.py` использует `max_tokens: 1200`. Уровень задаётся через `GLIMMER_EFFORT=low|medium|high|xhigh`.

## Воспроизведение

```bash
# для llama.cpp b13413 нужны библиотеки CUDA 13 в LD_LIBRARY_PATH, иначе он молча уходит на CPU
CUDA_VISIBLE_DEVICES=1 llama-server -m Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf \
  -ngl 99 -fa on -c 32768 --host 127.0.0.1 --port 8013 --jinja

export GLIMMER_EFFORT=low
python bench/short_code.py http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
python bench/btree.py      http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
python bench/refusal.py    http://127.0.0.1:8013 muse-glimmer-1.5-30b
python bench/humaneval_probe.py http://127.0.0.1:8013 muse-glimmer-1.5-30b llamacpp-q4kxl-low
```

Сырые выводы: [`results/`](results/). Скрипт запуска: [`scripts/run_llamacpp_gpu1.sh`](scripts/run_llamacpp_gpu1.sh) (пути адаптируйте).

## Стенд

| Часть | Деталь |
|---|---|
| GPU | RTX 3090 24 ГиБ (одна карта, GPU 1 хоста 3×3090) |
| CPU / RAM | AMD EPYC 7543, 503 ГиБ |
| Драйвер | NVIDIA 580.196.07 |
| Движок | `llama.cpp` `1.2.0-dev` build 13413 (`b8d32bd4f`), рантайм CUDA 13.2 |
| Веса | [`unsloth/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF) `UD-Q4_K_XL` |
| Модель | [`meta-models/Muse-Glimmer-1.5-30B`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) |
| VRAM | ~16 ГиБ при контексте 32K |

## Пока не измерено

- Другие кванты на диске: `UD-IQ4_XS`, `Q8_0`.
- Драфтер `dflash` (GGUF) и умеет ли эта сборка `llama.cpp` с ним работать.
- Официальный `INT4` на vLLM (нужен tool-parser для Glimmer).
- Мультимодальный вход (`mmproj`), глубокий контекст (needle), параллельные запросы, агентный цикл с tool calls.
- `reasoning_effort` `high` / `xhigh` на пробах качества.

## Оговорки

- Одна карта, один прогон на пробу, через день после релиза; поддержка в движках быстро меняется.
- HumanEval снят с `reasoning_effort=low` и температурой из харнесса; результат несопоставим с прогонами без thinking.
- Отзывы сообщества об этой модели (например, на Hacker News один пользователь написал, что она лучше Qwen 4 35B на его тестовом промпте, другой назвал её image-to-HTML «barely usable») это анекдоты, а не измерения.

Лицензия: MIT для кода репозитория; у модели своя лицензия (Apache 2.0 по карточке модели).
