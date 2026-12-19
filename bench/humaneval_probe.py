#!/usr/bin/env python3
"""Public OpenAI HumanEval (164 tasks) probe + isolated pass@1 verifier.

Zero third-party dependencies (stdlib only). Downloads (or reads cached)
HumanEval.jsonl.gz, queries any OpenAI-compatible `/v1/chat/completions`
endpoint with greedy decoding and thinking disabled, extracts Python code,
runs each task's official unit tests in an isolated `python -I` subprocess
with a 5 s timeout, and reports pass@1 + exact decode/wall throughput.

Usage:
    python3 bench/humaneval_probe.py http://127.0.0.1:8003 qwen4-35b-a3b seppia-seal2
    python3 bench/humaneval_probe.py http://127.0.0.1:8080 qwen4-35b-a3b-qengine qe-b --concurrency 1 --out he.jsonl
    python3 bench/humaneval_probe.py --self-test
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request

DATASET_URL = "https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz"
DEFAULT_CACHE = Path("/tmp/HumanEval.jsonl.gz")

FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
OPEN_FENCE_RE = re.compile(r"^```(?:python|py)?\s*\n", re.IGNORECASE)


def load_tasks(dataset_path: Path) -> list[dict]:
    if not dataset_path.exists():
        req = urllib.request.Request(DATASET_URL, headers={"User-Agent": "qwen4-35b-a3b-lab"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            dataset_path.parent.mkdir(parents=True, exist_ok=True)
            dataset_path.write_bytes(resp.read())
    raw = dataset_path.read_bytes()
    if dataset_path.suffix == ".gz" or raw[:2] == b"\x1f\x8b":
        text = gzip.decompress(raw).decode("utf-8")
    else:
        text = raw.decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def build_program(task_prompt: str, entry_point: str, completion: str) -> str:
    """Assemble runnable Python module from model output + HumanEval task prompt."""
    code = completion.replace("\r\n", "\n")
    m = FENCE_RE.search(code)
    if m:
        code = m.group(1)
    else:
        code = OPEN_FENCE_RE.sub("", code)
        if code.rstrip().endswith("```"):
            code = code.rstrip()[:-3]

    # If the model defined the entry_point function itself, keep top imports from prompt
    if re.search(rf"^\s*def\s+{re.escape(entry_point)}\b", code, re.MULTILINE):
        header_lines = []
        for line in task_prompt.splitlines():
            if re.match(r"^\s*def\s+", line):
                break
            header_lines.append(line)
        prefix = "\n".join(header_lines).strip()
        if prefix and prefix.splitlines()[0] not in code:
            return prefix + "\n\n" + code.lstrip()
        return code

    # Otherwise treat completion as function body (auto-indent if left-aligned)
    lines = [ln for ln in code.splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return task_prompt + "\n    pass\n"
    if not lines[0].startswith((" ", "\t")):
        body = textwrap.indent("\n".join(lines), "    ")
    else:
        body = "\n".join(lines)
    return task_prompt.rstrip() + "\n" + body + "\n"


def verify_program(program: str, test_code: str, entry_point: str, timeout_s: float = 5.0) -> tuple[bool, str]:
    script = f"{program}\n\n{test_code}\n\ncheck({entry_point})\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script)
        tf_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(tf_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_s,
        )
        if proc.returncode == 0:
            return True, ""
        err = (proc.stderr or proc.stdout or f"exit={proc.returncode}").strip().splitlines()
        return False, (err[-1][:180] if err else f"exit={proc.returncode}")
    except subprocess.TimeoutExpired:
        return False, f"Timeout>{timeout_s}s"
    finally:
        tf_path.unlink(missing_ok=True)


def run_task(base: str, model: str, task: dict, max_tokens: int) -> dict:
    prompt = (
        "Complete the following Python function accurately so it passes all docstrings and edge cases. "
        "Output ONLY valid Python code inside one ```python code block, with no explanations.\n\n"
        f"{task['prompt']}"
    )
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": (lambda e: {"enable_thinking": False} if e == "off" else {"reasoning_effort": e})(__import__("os").environ.get("REASONING_EFFORT") or __import__("os").environ.get("GLIMMER_EFFORT", "low")),
    }
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    ttft = None
    usage = None
    chunks = []
    with urllib.request.urlopen(req, timeout=300) as resp:
        for raw in resp:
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
            for ch in obj.get("choices", []):
                txt = (ch.get("delta") or {}).get("content") or ""
                if txt:
                    if ttft is None:
                        ttft = time.monotonic() - t0
                    chunks.append(txt)
    wall = time.monotonic() - t0
    completion = "".join(chunks)
    ct = (usage or {}).get("completion_tokens") or 0
    ttft_val = ttft if ttft is not None else 0.0
    decode_tps = ct / max(wall - ttft_val, 1e-6) if ct else 0.0

    program = build_program(task["prompt"], task["entry_point"], completion)
    passed, err = verify_program(program, task["test"], task["entry_point"])
    return {
        "task_id": task["task_id"],
        "entry_point": task["entry_point"],
        "passed": passed,
        "error": err,
        "completion_tokens": ct,
        "ttft_ms": round(ttft_val * 1000.0, 1),
        "wall_s": round(wall, 3),
        "decode_tps": round(decode_tps, 1),
    }


def self_test() -> None:
    sample_prompt = (
        "from typing import List\n\n\n"
        "def has_close_elements(numbers: List[float], threshold: float) -> bool:\n"
        '    """Check if two numbers are closer than threshold."""\n'
    )
    sample_test = (
        "def check(candidate):\n"
        "    assert candidate([1.0, 2.0, 3.0], 0.5) is False\n"
        "    assert candidate([1.0, 2.8, 3.0], 0.3) is True\n"
    )
    body_only = "    return any(abs(a - b) < threshold for i, a in enumerate(numbers) for b in numbers[i + 1:])\n"
    fenced_full = (
        "```python\n"
        "def has_close_elements(numbers: List[float], threshold: float) -> bool:\n"
        + body_only
        + "```"
    )
    for variant in (body_only, fenced_full):
        prog = build_program(sample_prompt, "has_close_elements", variant)
        ok, err = verify_program(prog, sample_test, "has_close_elements")
        assert ok, f"self-test pass failed: {err}"

    bad = build_program(sample_prompt, "has_close_elements", "    return False\n")
    ok_bad, _ = verify_program(bad, sample_test, "has_close_elements")
    assert not ok_bad, "self-test failing case unexpectedly passed"
    print("humaneval_probe self-test: PASS (3 assertions)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:8003")
    ap.add_argument("model", nargs="?", default="qwen4-35b-a3b")
    ap.add_argument("label", nargs="?", default="seppia")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--dataset", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        self_test()
        return

    tasks = load_tasks(args.dataset)
    if args.limit > 0:
        tasks = tasks[: args.limit]

    results = []
    t_all = time.monotonic()
    if args.concurrency <= 1:
        for i, task in enumerate(tasks, 1):
            res = run_task(args.base, args.model, task, args.max_tokens)
            results.append(res)
            if i % 20 == 0 or i == len(tasks):
                passed_so_far = sum(1 for r in results if r["passed"])
                print(
                    f"[{args.label}] {i}/{len(tasks)} passed={passed_so_far} "
                    f"({100.0 * passed_so_far / i:.1f}%) | last={res['task_id']} {res['decode_tps']} tok/s",
                    flush=True,
                )
    else:
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futs = [pool.submit(run_task, args.base, args.model, t, args.max_tokens) for t in tasks]
            for i, fut in enumerate(as_completed(futs), 1):
                res = fut.result()
                results.append(res)
                if i % 20 == 0 or i == len(tasks):
                    passed_so_far = sum(1 for r in results if r["passed"])
                    print(
                        f"[{args.label}] {i}/{len(tasks)} passed={passed_so_far} "
                        f"({100.0 * passed_so_far / i:.1f}%)",
                        flush=True,
                    )
        results.sort(key=lambda r: int(r["task_id"].split("/")[1]))

    total_wall = time.monotonic() - t_all
    passed = sum(1 for r in results if r["passed"])
    total_tok = sum(r["completion_tokens"] for r in results)
    mean_dec = sum(r["decode_tps"] for r in results if r["completion_tokens"] > 0) / max(
        sum(1 for r in results if r["completion_tokens"] > 0), 1
    )
    avg_ttft = sum(r["ttft_ms"] for r in results) / max(len(results), 1)
    agg_wall = total_tok / max(total_wall, 1e-6)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(json.dumps(r) for r in results) + "\n", encoding="utf-8")

    print(
        f"HUMANEVAL {args.label}: passed={passed}/{len(results)} ({100.0 * passed / len(results):.1f}%) | "
        f"total_tok={total_tok} | wall={total_wall:.1f}s | mean_decode_tps={mean_dec:.1f} | "
        f"agg_wall_tps={agg_wall:.1f} | avg_ttft={avg_ttft:.1f}ms",
        flush=True,
    )


if __name__ == "__main__":
    main()
