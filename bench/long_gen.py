import json, sys, time, urllib.request

url = sys.argv[1] + "/v1/chat/completions"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "qwen4-35b-a3b-w4a16"
body = json.dumps({
    "model": MODEL,
    "messages": [{"role": "user", "content": "Напиши связный технический текст про устройство B-дерева, 2000 слов, без кода."}],
    "max_tokens": 1500, "temperature": 0, "stream": True,
    "stream_options": {"include_usage": True},
    "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
}).encode()
req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
t0 = time.time(); ttft = None; usage = None
with urllib.request.urlopen(req, timeout=1200) as r:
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
        if ttft is None:
            for c in o.get("choices", []):
                if (c.get("delta") or {}).get("content"):
                    ttft = time.time() - t0
                    break
wall = time.time() - t0
ct = (usage or {}).get("completion_tokens") or 0
print(f"GEN: out={ct} wall={wall:.1f}s ttft={ttft and round(ttft,2)} decode={ct/max(wall-(ttft or 0),1e-6):.1f} tok/s")
