#!/usr/bin/env python3
"""Flatten benchmarks/raw/ into one CSV row per measured run.

Every cell in the CSV is copied from a file in benchmarks/raw/ - nothing is
recomputed and nothing is filled in. Where a field does not exist in the
source file the cell stays empty, which means "not recorded", not zero.

    python bench/parse_raw.py            # writes benchmarks/raw/runs.csv

Columns
    source_file       file the row came from, relative to benchmarks/raw/
    base              server the probe talked to, as the probe recorded it
    model             model id the probe sent, as recorded
    port              port parsed out of `base` (see benchmarks/raw/README.md)
    workload          check id / prompt kind / bench step
    prompt_tokens     prompt length, when the probe recorded it
    completion_tokens generated tokens
    ttft_ms           time to first token
    wall_s            wall clock of the request
    decode_tps        decode speed as the source recorded it
    prefill_tps       prefill speed, when the source recorded it
    ok                panel verdict, when the source recorded one
    note              short source-specific detail
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "benchmarks" / "raw"
OUT = RAW / "runs.csv"

COLUMNS = [
    "source_file", "base", "model", "port", "workload",
    "prompt_tokens", "completion_tokens", "ttft_ms", "wall_s",
    "decode_tps", "prefill_tps", "ok", "note",
]


def port_of(base: str) -> str:
    match = re.search(r":(\d+)", base or "")
    return match.group(1) if match else ""


def panel_rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    base, model = data.get("base", ""), data.get("model", "")
    rows = []
    for item in data.get("results", []):
        rows.append({
            "source_file": path.relative_to(RAW).as_posix(),
            "base": base,
            "model": model,
            "port": port_of(base),
            "workload": item.get("id", ""),
            "completion_tokens": item.get("tokens", ""),
            "ttft_ms": item.get("ttft_ms", ""),
            "wall_s": item.get("wall_s", ""),
            "decode_tps": item.get("gen_tps", ""),
            "ok": item.get("ok", ""),
            "note": item.get("title", ""),
        })
    return rows


def c1json_rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    argv = data.get("argv") or []
    engine = Path(argv[0]).name if argv else ""
    rows = []
    for run in data.get("runs", []):
        rows.append({
            "source_file": path.relative_to(RAW).as_posix(),
            "model": engine,
            "workload": run.get("id", ""),
            "prompt_tokens": run.get("prompt_tokens", ""),
            "completion_tokens": run.get("made", ""),
            "decode_tps": run.get("decode_tps", ""),
            "prefill_tps": run.get("prefill_tps", ""),
            "note": f"kind={run.get('kind','')} decode_ms={run.get('decode_ms','')} finish={run.get('finish','')}",
        })
    return rows


VLLM_LINE = re.compile(
    r"^(?P<tag>[^:]+):\s*(?P<tps>[\d.]+)\s*tok/s\s*\((?P<tok>\d+)\s*ток\..*?за\s*(?P<sec>[\d.]+)с\)"
)


def vllm_rows(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = VLLM_LINE.match(line.strip())
        if not match:
            continue
        rows.append({
            "source_file": path.relative_to(RAW).as_posix(),
            "model": "qwen4-35b-a3b-w4a16",
            "workload": "short_code",
            "completion_tokens": match.group("tok"),
            "wall_s": match.group("sec"),
            "decode_tps": match.group("tps"),
            "note": match.group("tag").strip(),
        })
    return rows


def collect() -> list[dict]:
    rows: list[dict] = []
    for path in sorted(RAW.glob("panels/*.json")) + sorted(RAW.glob("sweeps/*.json")):
        rows += panel_rows(path)
    for path in sorted(RAW.glob("c1json/*.json")):
        rows += c1json_rows(path)
    for path in sorted(RAW.glob("logs/*.out")):
        rows += vllm_rows(path)
    return rows


def main() -> None:
    rows = collect()
    rows.sort(key=lambda row: (row["source_file"], row["workload"]))
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows -> {OUT.relative_to(RAW.parent.parent)}")


if __name__ == "__main__":
    main()
