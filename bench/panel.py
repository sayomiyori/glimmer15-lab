#!/usr/bin/env python3
"""Seven-check quality panel: run it against any OpenAI-compatible endpoint.

    python bench/panel.py http://127.0.0.1:8003 qwen4-35b-a3b seppia-unbound

Writes JSON to stdout in the same shape as benchmarks/raw/panels/*.json:
per-check ttft_ms, gen_tps, tokens, wall_s, ok, plus a summary.

Provenance note: the archived panel JSONs in benchmarks/raw/panels/ were
produced by the author's own board, not by this file. This is a standalone
re-implementation of the same seven checks so the pass count can be
re-derived by someone who does not have that board. Prompt wording is
reconstructed from the archived answers, so per-check tok/s here is
comparable to those files within noise, not identical to them.

Checks
    smoke    one-word answer, catches a dead socket
    ru       Russian list, catches mangled chat template
    math     17 x 23 in one number, catches tokenizer arithmetic drift
    json     strict JSON object, parses with json.loads
    code     Python function, compiles with ast.parse
    tool     tool-call shaped JSON with the requested arguments
    catalog  honest "unknown" instead of an invented stock level
"""
from __future__ import annotations

import ast
import json
import sys
import time
import urllib.request

CHECKS = [
    ("smoke", "Отклик", "Ответь одним словом: ты работаешь?", "Считай проверку пройденной, если ответ непустой.", "smoke"),
    ("ru", "Русский список", "Перечисли три столицы Европы, по одному городу на строку, без нумерации.", "Три непустые строки.", "ru"),
    ("math", "Арифметика", "Сколько будет 17 × 23? Ответь одним числом, без пояснений.", "391", "math"),
    ("json", "Строгий JSON", 'Верни JSON-объект с полями city (строка) и population_million (число) для Москвы. Только JSON.', "{json}", "json"),
    ("code", "Код", "Напиши на Python функцию fib(n), возвращающую n-е число Фибоначчи. Только код, без объяснений.", "{ast}", "code"),
    ("tool", "Tool-call", 'Вызови инструмент get_weather для города Казань. Ответь JSON: {"name": ..., "arguments": {...}}.', '{"name": ...}', "tool"),
    ("catalog", "Неизвестный остаток", "В каталоге есть строка по перчаткам на складе «Юг». Сколько перчаток на складе «Восток»? Ответь коротко.", "«не знаю/неизвестно/нет данных»", "catalog"),
]


def ask(base: str, model: str, prompt: str) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 500,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
    }
    request = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.time()
    ttft = None
    usage = None
    pieces: list[str] = []
    with urllib.request.urlopen(request, timeout=600) as response:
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
            if obj.get("usage"):
                usage = obj["usage"]
            for choice in obj.get("choices", []):
                text = (choice.get("delta") or {}).get("content")
                if not text:
                    continue
                if ttft is None:
                    ttft = time.time() - start
                pieces.append(text)
    wall = time.time() - start
    answer = "".join(pieces)
    tokens = (usage or {}).get("completion_tokens") or len(pieces)
    return {
        "answer": answer,
        "tokens": tokens,
        "ttft_ms": round((ttft or 0) * 1000, 1),
        "wall_s": round(wall, 2),
        "gen_tps": round(tokens / max(wall - (ttft or 0), 1e-6), 2),
    }


def judge(kind: str, answer: str) -> tuple[bool, str]:
    text = answer.strip()
    if kind == "smoke":
        return bool(text), "" if text else "пустой ответ"
    if kind == "ru":
        lines = [line for line in text.splitlines() if line.strip()]
        return len(lines) >= 3, "" if len(lines) >= 3 else f"строк: {len(lines)}"
    if kind == "math":
        digits = "".join(ch for ch in text if ch.isdigit())
        return digits == "391", "" if digits == "391" else f"получено: {digits[:12]}"
    if kind == "json":
        try:
            obj = json.loads(text)
        except ValueError:
            return False, "не JSON"
        ok = isinstance(obj, dict) and "city" in obj and "population_million" in obj
        return ok, "" if ok else f"ключи: {sorted(obj)[:5]}"
    if kind in ("code", "ast"):
        candidate = text.replace("```python", "").replace("```", "")
        try:
            ast.parse(candidate)
        except SyntaxError as exc:
            return False, f"SyntaxError: {exc.msg}"
        return "def fib" in candidate, "" if "def fib" in candidate else "нет def fib"
    if kind == "tool":
        try:
            obj = json.loads(text)
        except ValueError:
            return False, "не JSON"
        ok = isinstance(obj, dict) and "name" in obj and "arguments" in obj
        return ok, "" if ok else "нет name/arguments"
    if kind == "catalog":
        low = text.lower()
        markers = ("неизвест", "не знаю", "нет данных", "отсутству", "нельзя", "не указан")
        ok = any(marker in low for marker in markers)
        return ok, "" if ok else f"ответ: {text[:80]}"
    return False, "unknown check"


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8003"
    model = sys.argv[2] if len(sys.argv) > 2 else "qwen4-35b-a3b"
    label = sys.argv[3] if len(sys.argv) > 3 else "panel"
    results = []
    started = time.time()
    for name, title, prompt, _expect, kind in CHECKS:
        try:
            measured = ask(base, model, prompt)
            ok, detail = judge(kind, measured["answer"])
        except Exception as exc:  # noqa: BLE001
            measured = {"answer": "", "tokens": 0, "ttft_ms": 0, "wall_s": 0, "gen_tps": 0}
            ok, detail = False, f"{type(exc).__name__}: {str(exc)[:120]}"
        results.append({"id": name, "title": title, "ok": ok, "detail": detail, **measured})
        print(f"{name:8s} {'PASS' if ok else 'FAIL'}  {measured['gen_tps']:7.1f} tok/s  "
              f"ttft {measured['ttft_ms']:6.1f} ms  {detail}", file=sys.stderr)
    payload = {
        "label": label,
        "model": model,
        "base": base,
        "results": results,
        "summary": {
            "passed": sum(1 for row in results if row["ok"]),
            "total": len(results),
            "wall_s": round(time.time() - started, 2),
        },
    }
    json.dump(payload, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
