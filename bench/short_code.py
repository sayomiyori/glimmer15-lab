#!/usr/bin/env python3
"""Короткая проба декода Maya: 3 прогона, средний tok/s, без удержания контекста."""
import json
import sys
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "qwen4-35b-a3b"
TAG = sys.argv[3] if len(sys.argv) > 3 else "maya"
PROMPT = ("Реализуй на Python потокобезопасный LRU-кэш с TTL, метриками попаданий "
          "и unittest-тестами. Только код, без пояснений.")


def once():
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 600,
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
    usage = None
    with urllib.request.urlopen(req, timeout=600) as response:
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
            if ttft is None:
                for choice in obj.get("choices", []):
                    if (choice.get("delta") or {}).get("content"):
                        ttft = time.time() - t0
    wall = time.time() - t0
    ct = usage and usage.get("completion_tokens")
    return (ct / max(wall - (ttft or 0), 1e-6)) if ct else None, ct, wall


speeds = []
for i in range(3):
    try:
        sp, ct, wall = once()
    except Exception as exc:  # noqa: BLE001
        print(f"{TAG}: ОШИБКА {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        break
    if sp:
        speeds.append(sp)
        print(f"{TAG} прогон {i + 1}: {round(sp,1)} tok/s ({ct} ток. за {round(wall,1)}с)", flush=True)
if speeds:
    print(f"ИТОГ {TAG}: средний декод {round(sum(speeds)/len(speeds),1)} tok/s "
          f"(мин {round(min(speeds),1)} / макс {round(max(speeds),1)})", flush=True)
