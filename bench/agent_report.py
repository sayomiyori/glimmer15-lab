#!/usr/bin/env python3
"""Turn agent_loop JSONL into a summary: table per run, CSV per attempt.

    python bench/agent_report.py bench/results/agent-*.jsonl
    python bench/agent_report.py --csv bench/results/agent-runs.csv bench/results/agent-*.jsonl

Reads only fields the loop wrote; no value is recomputed except the means.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
from collections import defaultdict
from pathlib import Path

COLUMNS = [
    "label", "task_id", "scenario", "success", "e2e_s", "steps", "tool_calls",
    "test_runs", "failed_test_runs", "prompt_tokens", "completion_tokens",
    "tokens_per_s_e2e", "decode_tps_avg", "cost_usd", "errors",
]


def load(paths):
    rows = []
    files = []
    for pattern in paths:
        files.extend(sorted(glob.glob(pattern)) or [pattern])
    for path in files:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--csv")
    args = ap.parse_args()

    rows = load(args.files)
    if not rows:
        print("no rows")
        return 1

    if args.csv:
        with Path(args.csv).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
            writer.writeheader()
            for row in sorted(rows, key=lambda r: (r["label"], r["task_id"])):
                writer.writerow({**row, "errors": len(row.get("errors") or [])})
        print(f"csv: {args.csv} ({len(rows)} rows)")

    by_label = defaultdict(list)
    for row in rows:
        by_label[row["label"]].append(row)

    print("\n| run | tasks | passed | success | mean e2e, s | mean tokens | mean repairs | decode tok/s | tokens/s e2e |")
    print("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, group in sorted(by_label.items()):
        passed = sum(1 for r in group if r["success"])
        print("| {label} | {n} | {passed} | {rate}% | {e2e} | {tok} | {rep} | {tps} | {e2etps} |".format(
            label=label,
            n=len(group),
            passed=passed,
            rate=round(100 * passed / len(group)),
            e2e=mean([r["e2e_s"] for r in group]),
            tok=mean([r["completion_tokens"] for r in group]),
            rep=mean([r["failed_test_runs"] for r in group]),
            tps=mean([r["decode_tps_avg"] for r in group]),
            e2etps=mean([r["tokens_per_s_e2e"] for r in group]),
        ))

    print("\n### By scenario\n")
    print("| run | scenario | tasks | passed | mean e2e, s | mean repairs |")
    print("| :--- | :--- | ---: | ---: | ---: | ---: |")
    by_scenario = defaultdict(list)
    for row in rows:
        by_scenario[(row["label"], row["scenario"])].append(row)
    for (label, scenario), group in sorted(by_scenario.items()):
        passed = sum(1 for r in group if r["success"])
        print(f"| {label} | {scenario} | {len(group)} | {passed} | "
              f"{mean([r['e2e_s'] for r in group])} | {mean([r['failed_test_runs'] for r in group])} |")

    failures = [r for r in rows if not r["success"]]
    if failures:
        print("\n### Failed tasks\n")
        for row in failures:
            tail = (row.get("grader_output") or "").strip().splitlines()[-1:] or [""]
            print(f"- `{row['task_id']}` ({row['label']}): {tail[0][:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
