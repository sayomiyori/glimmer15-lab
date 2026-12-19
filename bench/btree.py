import json, sys, time, urllib.request, urllib.error, re

url, model = sys.argv[1], sys.argv[2]
PROMPT = (
    "Напиши полноценную реализацию структуры данных B-дерево на Python. Требуется:\n"
    "1. Класс BTreeNode с массивом ключей, массивом детей и флагом листа.\n"
    "2. Класс BTree с методами вставки (с разбиением узлов), поиска, удаления, range_query(start, end).\n"
    "3. Класс _CacheEntry и ThreadSafeLRUCache на основе OrderedDict с блокировкой.\n"
    "4. unittest-тесты: TestBTreeInsert, TestBTreeSearch, TestBTreeDelete, TestBTreeRangeQuery,\n"
    "TestBTreeStructure, TestLRUCacheBasic — не меньше 12 проверок на каждый класс.\n"
    "Выведи только готовый код, файлы подряд: btree.py и test_btree.py."
)
body = json.dumps({"model": model, "messages": [{"role": "user", "content": PROMPT}],
                   "max_tokens": 16384, "temperature": 0, "stream": True,
                   "stream_options": {"include_usage": True},
                   "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low"))}).encode()
req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=body,
                             headers={"Content-Type": "application/json"})
t0 = time.time(); ttft = None; usage = None; text = ""
with urllib.request.urlopen(req, timeout=1800) as r:
    for raw in r:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        p = line[5:].strip()
        if p == "[DONE]":
            break
        try:
            o = json.loads(p)
        except ValueError:
            continue
        if o.get("usage"):
            usage = o["usage"]
        for c in o.get("choices", []):
            d = (c.get("delta") or {}).get("content") or ""
            if d:
                if ttft is None:
                    ttft = time.time() - t0
                text += d
wall = time.time() - t0
ct = (usage or {}).get("completion_tokens")
pt = (usage or {}).get("prompt_tokens")
dec = ct / max(wall - (ttft or 0), 1e-6) if ct else None
code = re.sub(r"```[a-zA-Z0-9_+-]*", "", text)
try:
    compile(code, "<gen>", "exec"); ok = True
except SyntaxError:
    ok = False
classes = sorted(set(re.findall(r"^class\s+(\w+)", code, re.M)))
print(f"{sys.argv[3] if len(sys.argv) > 3 else 'B-tree'}: prompt={pt} out={ct} | ttft={ttft and round(ttft,2)}с | "
      f"декод {dec and round(dec,1)} tok/s | компилируется={ok} | классов {len(classes)}")
open("/tmp/btree_last.py", "w").write(code)
