#!/usr/bin/env python3
"""Агрегат по стримам для одного endpoint: python batch_probe.py URL LABEL 1 4 8"""
import json
import sys
import threading
import time
import urllib.request

URL = sys.argv[1]
LABEL = sys.argv[2]
STREAM_COUNTS = [int(x) for x in sys.argv[3:]] or [4]
PROMPT = ("Реализуй на Python потокобезопасный LRU-кэш с TTL, метриками попаданий "
          "и unittest-тестами. Только код, без пояснений.")


def model_name():
    with urllib.request.urlopen(URL.rstrip("/") + "/v1/models", timeout=10) as r:
        data = json.load(r)
    return data["data"][0]["id"]


def post(model, max_tokens=400):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": max_tokens,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
    }
    req = urllib.request.Request(URL.rstrip("/") + "/v1/chat/completions",
                                data=json.dumps(body).encode(),
                                headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    usage = {}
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
                raise RuntimeError(str(obj["error"])[:120])
            if obj.get("usage"):
                usage = obj["usage"]
            if ttft is None:
                for choice in obj.get("choices", []):
                    if (choice.get("delta") or {}).get("content"):
                        ttft = time.time() - t0
    return {"wall": time.time() - t0, "ttft": ttft, "tokens": usage.get("completion_tokens", 0)}


model = model_name()
print(f"модель: {model}", flush=True)
for streams in STREAM_COUNTS:
    results = [None] * streams
    errors = []

    def worker(i):
        try:
            results[i] = post(model)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {str(exc)[:90]}")

    t0 = time.time()
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(streams)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.time() - t0
    ok = [r for r in results if r]
    total = sum(r["tokens"] for r in ok)
    per = [round(r["tokens"] / r["wall"], 1) for r in ok]
    print(f"{LABEL} [{streams}]: {total} ток. за {round(wall, 2)}с | агрегат "
          f"{round(total / wall, 1)} tok/s | по стриму {per} | ttft "
          f"{[round(r['ttft'], 2) if r['ttft'] else None for r in ok]} | ошибок {len(errors)}", flush=True)
    if errors:
        print("    ", errors[0], flush=True)
