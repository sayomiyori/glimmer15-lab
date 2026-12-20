#!/usr/bin/env python3
"""Глубинная проба на РЕАЛЬНОМ тексте вместо синтетического «салата» из needle_any.

Причина: приём драфтера зависит от содержания (5.24 на коротком коде, 4.07 на B-tree,
1.20 на синтетическом филлере). Если на реальном тексте приём на глубине выше,
значит разрыв с апстримом (326 против 179) - это наш пробник, а не конфиг.
"""
import json, sys, time, urllib.request
from pathlib import Path

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8013"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "qwen4-35b-a3b"
TARGET_TOK = int(sys.argv[3]) if len(sys.argv) > 3 else 98000
SRC = Path(sys.argv[4]) if len(sys.argv) > 4 else Path("/tmp/realtext")

parts, chars = [], 0
want_chars = int(TARGET_TOK * 3.6)          # ~3.6 символа на токен для смешанного текста
for p in sorted(SRC.rglob("*.md")):
    t = p.read_text(encoding="utf-8", errors="replace")
    parts.append(t)
    chars += len(t)
    if chars >= want_chars:
        break
if not parts:
    sys.exit("нет .md в %s" % SRC)
blob = "\n\n".join(parts)
while len(blob) < want_chars:
    blob += "\n\n" + "\n\n".join(parts)
blob = blob[:want_chars]

prompt = ("Ниже технический документ. Сделай его краткое резюме на 300 токенов: "
          "о чём он, какие числа и решения в нём главные.\n\n" + blob)

body = json.dumps({"model": MODEL,
                   "messages": [{"role": "user", "content": prompt}],
                   "max_tokens": int(__import__("os").environ.get("MAX_TOKENS", "300")), "temperature": 0, "stream": True,
                   "stream_options": {"include_usage": True},
                   "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low"))}).encode()
req = urllib.request.Request(URL.rstrip("/") + "/v1/chat/completions", data=body,
                             headers={"content-type": "application/json"})
t0 = time.time(); ttft = None; usage = None; text = ""
with urllib.request.urlopen(req, timeout=1800) as r:
    for line in r:
        s = line.decode("utf-8", "replace").strip()
        if not s.startswith("data:"):
            continue
        p = s[5:].strip()
        if p == "[DONE]":
            break
        o = json.loads(p)
        if o.get("usage"):
            usage = o["usage"]
        for c in o.get("choices", []):
            dl = c.get("delta") or {}
            d = dl.get("content") or ""
            r_tok = dl.get("reasoning_content") or dl.get("reasoning") or ""
            if (d or r_tok) and ttft is None:
                ttft = time.time() - t0
            if d:
                text += d
wall = time.time() - t0
n = (usage or {}).get("completion_tokens", 0)
pt = (usage or {}).get("prompt_tokens", 0)
ttft_v = ttft if ttft is not None else wall
dec = n / (wall - ttft_v) if wall > ttft_v else 0
print(f"prompt={pt} tok  out={n} tok  prefill={ttft_v:.1f}s ({pt/ttft_v if ttft_v else 0:.0f} tok/s)  "
      f"decode={dec:.1f} tok/s  wall={wall:.1f}s")
print("--- начало ответа ---")
print(text[:300])
