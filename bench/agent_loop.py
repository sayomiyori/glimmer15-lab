#!/usr/bin/env python3
"""Agentic benchmark: can the model actually finish a coding task?

Not a token-speed probe. Each task is a small workspace plus a hidden grader
that lives outside the workspace, so the agent gets pass/fail feedback but
cannot edit the tests. The loop, the tool set, the system prompt and the
iteration budget are identical for every engine; only the endpoint changes.

    python bench/agent_loop.py --base http://127.0.0.1:8003 --model qwen4-35b-a3b \
        --label seppia-1x3090 --tasks bench/agent_tasks --parallel 1 \
        --out bench/results/agent-seppia.jsonl

Protocol: the model replies with one JSON object per turn.

    {"tool": "list_files", "args": {}}
    {"tool": "read_file", "args": {"path": "inventory.py"}}
    {"tool": "write_file", "args": {"path": "inventory.py", "content": "..."}}
    {"tool": "run_tests", "args": {}}
    {"final": "short summary of what was changed"}

A text protocol instead of native function calling, because function-calling
support and argument quality vary between local engines. Same rules for all.

Metrics written per attempt: success, e2e_s, tool_calls, test_runs,
failed_test_runs (repair iterations), prompt_tokens, completion_tokens,
decode_tps (generated / generation time), tokens_per_s_e2e, cost_usd (null:
no per-token price exists for these engines).

Stdlib only. Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SYSTEM_PROMPT = """You are a coding agent working inside a small project directory.

You have exactly four tools and no others:
  list_files  {}                                  -> list files in the workspace
  read_file   {"path": "name.py"}                 -> file contents
  write_file  {"path": "name.py", "content": "..."} -> create or overwrite a file
  run_tests   {}                                  -> run the project tests

Reply with ONE JSON object and nothing else. No prose, no markdown fences.

To call a tool:  {"tool": "read_file", "args": {"path": "solution.py"}}
When the task is done:  {"final": "what you changed"}

Rules:
- Read the existing files before writing. Look at the tests you are given.
- run_tests is the only source of truth. Do not claim success without it.
- If run_tests reports a failure, fix the cause, then run it again.
- Do not modify test files. Do not add new files unless the task asks for them.
- Prefer one edit per turn over rewriting the whole project.
"""

TOOL_NAMES = ("list_files", "read_file", "write_file", "run_tests")

JSON_RE = re.compile(r"\{.*\}", re.S)


class Workspace:
    """A throwaway copy of a task's starting files, plus its hidden grader."""

    def __init__(self, task_dir: Path, workdir: Path, grader: Path):
        self.workdir = workdir
        self.grader = grader

    def list_files(self):
        out = []
        for path in sorted(self.workdir.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                out.append(str(path.relative_to(self.workdir)))
        return out

    def resolve(self, rel: str) -> Path:
        root = self.workdir.resolve()
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"path escapes workspace: {rel}")
        return target

    def read_file(self, path):
        target = self.resolve(path)
        if not target.exists():
            return {"error": f"no such file: {path}", "files": self.list_files()}
        text = target.read_text(encoding="utf-8", errors="replace")
        return {"path": path, "content": text[:8000], "truncated": len(text) > 8000}

    def write_file(self, path, content):
        target = self.resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"written": path, "bytes": len(content)}

    def run_tests(self):
        """Grade a copy, so the agent cannot touch the grader or its own state."""
        sandbox = Path(tempfile.mkdtemp(prefix="grade-"))
        try:
            shutil.copytree(self.workdir, sandbox, dirs_exist_ok=True)
            shutil.copy2(self.grader, sandbox / "_check.py")
            started = time.time()
            proc = subprocess.run(
                [sys.executable, "_check.py"],
                cwd=sandbox, capture_output=True, text=True, timeout=120,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            return {
                "passed": proc.returncode == 0,
                "seconds": round(time.time() - started, 2),
                "output": (proc.stdout + proc.stderr)[-900:],
            }
        except subprocess.TimeoutExpired:
            return {"passed": False, "seconds": 120, "output": "grader timeout"}
        finally:
            shutil.rmtree(sandbox, ignore_errors=True)


def chat(base: str, model: str, messages: list, max_tokens: int, timeout: int):
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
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
    started = time.time()
    ttft = None
    pieces, usage = [], None
    with urllib.request.urlopen(request, timeout=timeout) as response:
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
                if text:
                    if ttft is None:
                        ttft = time.time() - started
                    pieces.append(text)
    wall = time.time() - started
    text = "".join(pieces)
    tokens = (usage or {}).get("completion_tokens") or 0
    prompt_tokens = (usage or {}).get("prompt_tokens") or 0
    gen_time = max(wall - (ttft or 0.0), 1e-6)
    return {
        "text": text,
        "completion_tokens": tokens,
        "prompt_tokens": prompt_tokens,
        "ttft_ms": round((ttft or 0.0) * 1000, 1),
        "wall_s": round(wall, 3),
        "decode_tps": round(tokens / gen_time, 2) if tokens else None,
    }


def parse_reply(text: str):
    """One JSON object per turn; tolerate a stray fence or leading prose."""
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z]*\n?|```$", "", candidate).strip()
    match = JSON_RE.search(candidate)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    return obj


def run_task(task: dict, base: str, model: str, max_iters: int, label: str) -> dict:
    task_dir = Path(task["_dir"])
    workdir = Path(tempfile.mkdtemp(prefix=f"agent-{task['id']}-"))
    shutil.copytree(task_dir / "files", workdir, dirs_exist_ok=True)
    workspace = Workspace(task_dir, workdir, task_dir / "check.py")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"]},
    ]
    started = time.time()
    tool_calls = test_runs = failed_test_runs = 0
    prompt_tokens = completion_tokens = 0
    decode_samples, errors = [], []
    last_result = None
    last_ttft_ms = None
    finished = False
    steps_run = 0

    for step in range(max_iters):
        steps_run = step + 1
        try:
            reply = chat(base, model, messages, task.get("max_tokens", 1600), timeout=300)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{type(exc).__name__}: {str(exc)[:160]}")
            break
        last_ttft_ms = reply["ttft_ms"]
        completion_tokens += reply["completion_tokens"] or 0
        prompt_tokens += reply["prompt_tokens"] or 0
        if reply["decode_tps"]:
            decode_samples.append(reply["decode_tps"])

        parsed = parse_reply(reply["text"])
        if parsed is None:
            errors.append("unparseable reply")
            messages.append({"role": "assistant", "content": reply["text"][:400]})
            messages.append({"role": "user", "content": 'Answer with ONE JSON object, e.g. {"tool": "list_files", "args": {}}'})
            continue

        if "final" in parsed:
            finished = True
            break

        tool = parsed.get("tool")
        args = parsed.get("args") or {}
        if tool not in TOOL_NAMES or not isinstance(args, dict):
            errors.append(f"bad tool call: {str(parsed)[:120]}")
            messages.append({"role": "assistant", "content": reply["text"][:400]})
            messages.append({"role": "user", "content": f'Unknown tool. Use one of {list(TOOL_NAMES)}.'})
            continue

        tool_calls += 1
        try:
            if tool == "list_files":
                result = {"files": workspace.list_files()}
            elif tool == "read_file":
                result = workspace.read_file(args.get("path", ""))
            elif tool == "write_file":
                result = workspace.write_file(args.get("path", ""), args.get("content", ""))
            else:
                result = workspace.run_tests()
                test_runs += 1
                if not result["passed"]:
                    failed_test_runs += 1
                last_result = result
        except Exception as exc:  # noqa: BLE001
            result = {"error": f"{type(exc).__name__}: {str(exc)[:160]}"}

        messages.append({"role": "assistant", "content": reply["text"][:1200]})
        messages.append({"role": "user", "content": json.dumps(result, ensure_ascii=False)[:4000]})

    # final grade, independent of what the agent claimed
    if last_result is None or failed_test_runs:
        last_result = workspace.run_tests()
        test_runs += 1
    e2e = time.time() - started

    row = {
        "label": label,
        "task_id": task["id"],
        "scenario": task["scenario"],
        "title": task["title"],
        "success": bool(last_result and last_result["passed"]),
        "finished_by_agent": finished,
        "e2e_s": round(e2e, 2),
        "steps": steps_run,
        "tool_calls": tool_calls,
        "test_runs": test_runs,
        "failed_test_runs": failed_test_runs,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tokens_per_s_e2e": round(completion_tokens / e2e, 2) if e2e else None,
        "decode_tps_avg": round(sum(decode_samples) / len(decode_samples), 2) if decode_samples else None,
        "decode_tps_min": min(decode_samples) if decode_samples else None,
        "ttft_ms_last": last_ttft_ms,
        "cost_usd": None,
        "errors": errors,
        "grader_output": (last_result or {}).get("output", "")[-400:],
        "started_utc": datetime.fromtimestamp(started, timezone.utc).isoformat(timespec="seconds"),
    }
    shutil.rmtree(workdir, ignore_errors=True)
    return row


def load_tasks(root: Path):
    tasks = []
    for task_json in sorted(root.glob("*/task.json")):
        data = json.loads(task_json.read_text(encoding="utf-8"))
        data["_dir"] = str(task_json.parent)
        tasks.append(data)
    return tasks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--tasks", default="bench/agent_tasks")
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--max-iters", type=int, default=14)
    ap.add_argument("--only", default="", help="comma-separated task ids")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tasks = load_tasks(Path(args.tasks))
    if args.only:
        wanted = {part.strip() for part in args.only.split(",") if part.strip()}
        tasks = [task for task in tasks if task["id"] in wanted]
    if not tasks:
        print("no tasks found", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    lock = threading.Lock()
    queue = list(tasks)

    def worker():
        while True:
            with lock:
                if not queue:
                    return
                task = queue.pop(0)
            row = run_task(task, args.base, args.model, args.max_iters, args.label)
            with lock:
                rows.append(row)
            flag = "PASS" if row["success"] else "FAIL"
            print(f"{flag} {row['task_id']:8s} {row['e2e_s']:7.1f}s "
                  f"tools={row['tool_calls']:2d} repairs={row['failed_test_runs']} "
                  f"tok={row['completion_tokens']}", file=sys.stderr, flush=True)

    wall_start = time.time()
    threads = [threading.Thread(target=worker) for _ in range(max(1, args.parallel))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    wall = time.time() - wall_start

    with out_path.open("a", encoding="utf-8") as handle:
        for row in sorted(rows, key=lambda item: item["task_id"]):
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    passed = sum(1 for row in rows if row["success"])
    tokens = sum(row["completion_tokens"] for row in rows)
    summary = {
        "label": args.label,
        "parallel": args.parallel,
        "tasks": len(rows),
        "passed": passed,
        "success_rate": round(passed / len(rows), 3) if rows else 0,
        "wall_s": round(wall, 1),
        "total_completion_tokens": tokens,
        "aggregate_tokens_per_s": round(tokens / wall, 1) if wall else None,
        "mean_e2e_s": round(sum(row["e2e_s"] for row in rows) / len(rows), 1) if rows else None,
        "mean_repairs": round(sum(row["failed_test_runs"] for row in rows) / len(rows), 2) if rows else None,
        "tool_calls": sum(row["tool_calls"] for row in rows),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
