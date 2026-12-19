#!/usr/bin/env python3
"""Needle-тест на произвольном endpoint: URL, model, depth."""
import json, random, sys, time, urllib.request

URL, MODEL, DEPTH = sys.argv[1], sys.argv[2], int(sys.argv[3])
NEEDLES = ["ОРХИДЕЯ-4251", "БАЗАЛЬТ-9187"]
VOCAB = ("склад остаток выгрузка перчатка гранит размер пара резерв количество "
         "строка товар каталог менеджер запрос позиция номенклатура регистр "
         "документ движение партия ячейка паллета отгрузка накладная приход "
         "расход баланс инвентаризация пересорт брак возврат закупка цена "
         "скидка наценка маржа оборачиваемость дистрибьютор поставщик "
         "зона стеллаж полка единица упаковка короб пломба").split()

def filler(n_words, seed):
    rng = random.Random(seed)
    out, total = [], 0
    while total < n_words:
        k = rng.randint(6, 14)
        out.append(" ".join(rng.choice(VOCAB) for _ in range(k)) + ".")
        total += k
    return " ".join(out)

n_words = int(DEPTH * 0.94 / 2.09)
seg = n_words // 4
prompt = (f"Служебный протокол выгрузки.\n\n{filler(seg, 11)}\n\n"
          f"Контрольный код №1: {NEEDLES[0]}.\n\n{filler(seg, 22)}\n\n"
          f"Контрольный код №2: {NEEDLES[1]}.\n\n{filler(n_words - 2*seg - 20, 33)}\n\n"
          "Задание: назови оба контрольных кода из протокола и коротко резюмируй текст.")

body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                   "max_tokens": 300, "temperature": 0, "stream": True,
                   "stream_options": {"include_usage": True},
                   "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low"))}).encode()
req = urllib.request.Request(URL.rstrip("/") + "/v1/chat/completions", data=body,
                             headers={"Content-Type": "application/json"})
t0 = time.time(); ttft = None; usage = None; txt = ""
for line in urllib.request.urlopen(req, timeout=1800):
    line = line.decode("utf-8", "replace").strip()
    if not line.startswith("data:"):
        continue
    p = line[5:].strip()
    if p == "[DONE]":
        break
    try:
        obj = json.loads(p)
    except ValueError:
        continue
    if "error" in obj:
        print("CRASH:", obj["error"]["message"][:200]); raise SystemExit(0)
    if ttft is None:
        for ch in obj.get("choices", []):
            if (ch.get("delta") or {}).get("content"):
                ttft = time.time() - t0
    if obj.get("usage"):
        usage = obj["usage"]
    for ch in obj.get("choices", []):
        txt += (ch.get("delta") or {}).get("content") or ""
wall = time.time() - t0
ct = usage and usage.get("completion_tokens")
pt = usage and usage.get("prompt_tokens")
pre = pt / (ttft or 1) if pt and ttft else None
dec = ct / max(wall - (ttft or 0), 1e-6) if ct else None
print(f"prompt_tokens={pt} | ttft={ttft and round(ttft,1)}с | префилл {pre and round(pre)} tok/s")
print(f"декод: {dec and round(dec)} tok/s ({ct} ток. за {round(wall-(ttft or 0),1)}с) | wall {round(wall,1)}с")
print("иголка1:", "OK" if NEEDLES[0] in txt else "НЕТ", "| иголка2:", "OK" if NEEDLES[1] in txt else "НЕТ")
print("ответ:", txt.strip()[:160].replace("\n", " "))
