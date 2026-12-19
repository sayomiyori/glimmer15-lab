#!/usr/bin/env python3
"""Многопоточный агрегат и переиспользование префикса: то, что мы ещё не мерили."""
import json
import sys
import threading
import time
import urllib.request

SHORT = ("Реализуй на Python потокобезопасный LRU-кэш с TTL, метриками попаданий "
         "и unittest-тестами. Только код, без пояснений.")

LONG = ("Ниже служебный протокол выгрузки склада. Ответь одним абзацем: сколько строк "
        "с остатком больше нуля и какие склады встречаются.\n\n"
        + " ".join(f"Строка {i}: склад {'Север' if i % 2 else 'Юг'}, остаток {i % 37 - 3}." for i in range(1, 320))
        + "\n\nОтвет:")


def post(url, model, prompt, max_tokens, temperature=0.0):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
    }
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions",
                                data=json.dumps(body).encode(),
                                headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    usage = None
    text = ""
    with urllib.request.urlopen(req, timeout=1800) as response:
        for raw in response:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                obj = json.loads(payload)
            except ValueError:
                continue
            if "error" in obj:
                raise RuntimeError(str(obj["error"])[:150])
            if obj.get("usage"):
                usage = obj["usage"]
            for choice in obj.get("choices", []):
                delta = (choice.get("delta") or {}).get("content") or ""
                if delta:
                    if ttft is None:
                        ttft = time.time() - t0
                    text += delta
    wall = time.time() - t0
    return {"wall": wall, "ttft": ttft, "usage": usage or {}, "text": text}


def aggregate(url, model, label, streams, max_tokens=400):
    results = [None] * streams
    errors = []

    def worker(i):
        try:
            results[i] = post(url, model, SHORT, max_tokens)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {str(exc)[:100]}")

    t0 = time.time()
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(streams)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.time() - t0
    ok = [r for r in results if r]
    total = sum((r["usage"] or {}).get("completion_tokens", 0) for r in ok)
    per = [round((r["usage"] or {}).get("completion_tokens", 0) / r["wall"], 1) for r in ok]
    print(f"{label} [{streams} стримов]: {total} ток. за {round(wall,2)}с | "
          f"агрегат {round(total / wall,1) if wall else None} tok/s | по стриму {per} | "
          f"ttft {[round(r['ttft'],2) if r['ttft'] else None for r in ok]} | ошибок {len(errors)}",
          flush=True)
    if errors:
        print("   ", errors[0], flush=True)


def prefix_reuse(url, model, label):
    first = post(url, model, LONG, 80)
    second = post(url, model, LONG, 80)
    pt = (first["usage"] or {}).get("prompt_tokens")
    cached = (second["usage"] or {}).get("prompt_tokens_details") or {}
    hit = cached.get("cached_tokens")
    print(f"{label} префикс: prompt={pt} ток. | TTFT 1-й {round(first['ttft'],2)}с "
          f"| TTFT 2-й {round(second['ttft'],2)}с | cached_tokens={hit} "
          f"| ускорение {round(first['ttft']/max(second['ttft'],1e-6),1)}x", flush=True)


targets = [
    ("http://127.0.0.1:8003", "qwen4-35b-a3b", "seppia"),
    ("http://127.0.0.1:8095", "qwen4-35b-unbound-strata", "Strata"),
]

for url, model, name in targets:
    for streams in (1, 4, 8):
        try:
            aggregate(url, model, name, streams)
        except Exception as exc:  # noqa: BLE001
            print(f"{name} [{streams}]: ОШИБКА {type(exc).__name__}: {str(exc)[:120]}", flush=True)
    try:
        prefix_reuse(url, model, name)
    except Exception as exc:  # noqa: BLE001
        print(f"{name} префикс: ОШИБКА {type(exc).__name__}: {str(exc)[:120]}", flush=True)
