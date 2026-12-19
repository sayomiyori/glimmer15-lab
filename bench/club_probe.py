#!/usr/bin/env python3
"""club-3090 canonical probe against an OpenAI-compatible endpoint.

Prompt pair and sampling are copied from club-3090's BENCHMARKS.md
(bash scripts/bench.sh there):

  narrative: "Write a detailed 800-word essay explaining transformer attention." max_tokens=1000
  code:      "Write a Python implementation of quicksort with comments explaining each step." max_tokens=800
  sampling:  temperature=0.6 top_p=0.95 top_k=20 presence_penalty=0.0 enable_thinking=false
  3 warmups + 5 measured runs, mean wall TPS.

Wall TPS = completion_tokens / wall_clock (server overhead included, TTFT not
subtracted). Decode TPS = completion_tokens / (wall_clock - TTFT), which is the
counting rule this lab uses. Both are printed so a club row and a lab row can be
compared without re-deriving anything.
"""
import json
import sys
import time
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8003"
MODEL = sys.argv[2] if len(sys.argv) > 2 else "qwen4-35b-a3b"
WARMUP = 3
RUNS = 5

PROMPTS = [
    ("narrative", "Write a detailed 800-word essay explaining transformer attention.", 1000),
    ("code", "Write a Python implementation of quicksort with comments explaining each step.", 800),
]

SAMPLERS = [
    ("club temp=0.6", dict(temperature=0.6, top_p=0.95, top_k=20, presence_penalty=0.0)),
    ("lab greedy T=0", dict(temperature=0.0, top_p=1.0, top_k=0, presence_penalty=0.0)),
]


def call(prompt, max_tokens, sampler):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "stream": False,
        "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
    }
    body.update(sampler)
    req = urllib.request.Request(
        BASE.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=900) as r:
        payload = json.loads(r.read())
    wall = time.monotonic() - t0
    usage = payload.get("usage") or {}
    out = usage.get("completion_tokens") or 0
    ttft = None
    timings = payload.get("timings") or {}
    if isinstance(timings, dict) and timings.get("prompt_ms") is not None:
        ttft = float(timings["prompt_ms"]) / 1000.0
    if ttft is None:
        # no engine timings: fall back to one-token prefill estimate of zero and
        # report wall only, decode is marked as unavailable
        pass
    return wall, out, ttft


def main():
    print(f"endpoint {BASE}  model {MODEL}")
    print(f"warmups {WARMUP}  measured {RUNS}")
    print()
    rows = []
    for sname, sampler in SAMPLERS:
        for pname, prompt, mx in PROMPTS:
            for _ in range(WARMUP):
                call(prompt, mx, sampler)
            walls, outs, decs = [], [], []
            for _ in range(RUNS):
                wall, out, ttft = call(prompt, mx, sampler)
                walls.append(wall)
                outs.append(out)
                if ttft is not None and wall > ttft:
                    decs.append(out / (wall - ttft))
            mean_wall = sum(walls) / len(walls)
            mean_out = sum(outs) / len(outs)
            wall_tps = mean_out / mean_wall
            dec_tps = (sum(decs) / len(decs)) if decs else float("nan")
            rows.append((sname, pname, mean_out, wall_tps, dec_tps, min(walls)))
            print(
                f"{sname:14s} {pname:10s} out={mean_out:7.1f} "
                f"wall_tps={wall_tps:7.1f} decode_tps={dec_tps:7.1f} "
                f"fastest_wall={min(walls):6.2f}s"
            )
    print()
    print("json:")
    print(json.dumps(
        [
            dict(sampler=s, prompt=p, completion_tokens=round(o, 1),
                 wall_tps=round(w, 2), decode_tps=(round(d, 2) if d == d else None))
            for s, p, o, w, d, _ in rows
        ],
        indent=2,
    ))


if __name__ == "__main__":
    main()
