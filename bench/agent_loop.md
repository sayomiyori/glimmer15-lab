# Agent loop benchmark

Token speed answers "how fast can this box generate", not "how fast can I get work done". This harness asks the second question: a model gets a small project, four tools and a step budget, and either the tests pass or they do not.

```
bench/agent_loop.py      the loop, the tools, the metric recorder
bench/agent_tasks/       9 tasks: 3 codegen, 3 debug, 3 multi-file
bench/results/*.jsonl    one line per attempt, append-only
```

## Why an agent loop instead of a throughput probe

The single-request numbers in the main README (565 tok/s short code) are real, and on their own they predict very little about a coding agent. A real run spends tokens on reading files, re-reading after a failed test, and retrying; the wall clock is dominated by the number of model turns, not by decode speed. Two engines with the same tok/s can differ 3× in end-to-end time on the same task, and an engine with the best decode can lose on repair loops.

So this harness measures **outcomes**: did the task pass, how long did it take, how many tokens burned, how many repair attempts.

## Protocol

Text protocol, one JSON object per assistant turn:

```json
{"tool": "read_file", "args": {"path": "inventory.py"}}
{"tool": "write_file", "args": {"path": "inventory.py", "content": "..."}}
{"tool": "run_tests", "args": {}}
{"final": "renamed price to unit_price, added the compatibility property"}
```

Four tools only: `list_files`, `read_file`, `write_file`, `run_tests`. Native function calling is deliberately not used: support and argument quality differ between seppia, Strata, llama.cpp, Maya and vLLM, and a benchmark that silently changes the protocol per engine measures the protocol, not the model. The same system prompt, the same tool set, the same step budget (`--max-iters`, default 14) apply to every engine.

`write_file` is confined to the workspace; path traversal is rejected. `run_tests` copies the workspace to a temp directory, drops in the task's **hidden grader**, and runs it there, so the agent can neither read nor edit the tests. A test run that fails is a repair iteration; the grader is also re-run once at the end regardless of what the agent claims, so an unfinished task cannot be talked into a success.

## Tasks

| id | scenario | what it requires |
| :--- | :--- | :--- |
| `a1-merge-intervals` | codegen | write `merge_intervals`, merge touching ranges, do not mutate input |
| `a2-chunk-compress` | codegen | two functions: batching with `ValueError`, range compression |
| `a3-parse-duration` | codegen | parse `1d2h30m` into seconds, reject empty/repeated/unknown units |
| `b1-inventory-paging` | debug | off-by-one pagination and a `>= 0` stock filter, hidden tests |
| `b2-csv-quotes` | debug | quoted commas and doubled quotes in CSV parsing |
| `b3-ttl-cache` | debug | expiry at the exact boundary, sliding TTL on read, fake clock |
| `c1-price-rename` | multi-file | rename a field across model/service/tests, keep a read-only alias |
| `c2-pagination` | multi-file | add `list_products(page, per_page)` through repository and service, update tests |
| `c3-validators` | multi-file | extract validation into a new module, preserve messages, extend tests |

Every task ships a workspace that **fails as given**, and every task is proven solvable by a reference patch kept outside the repo (the validation run hits `fail → pass` for all nine). Tasks are small on purpose: they must fit comfortably inside a 262K window, and a failure should point at the model, not at context limits.

## Metrics

| Metric | Definition |
| :--- | :--- |
| `success` | the hidden grader exits 0 on the final workspace |
| `e2e_s` | wall clock from first prompt to final grade |
| `tool_calls` | tool invocations that actually executed |
| `test_runs` / `failed_test_runs` | `run_tests` calls / how many of them failed (repair iterations) |
| `prompt_tokens` / `completion_tokens` | summed from the endpoint's `usage` |
| `decode_tps_avg` | mean of per-request `completion_tokens / (wall − ttft)` |
| `tokens_per_s_e2e` | total generated tokens ÷ wall clock, i.e. what the run actually produced |
| `cost_usd` | `null` — none of these engines has a per-token price on this box; inventing one would be fake precision |

`--parallel N` runs N tasks concurrently and reports `aggregate_tokens_per_s` over the whole wave. Run at `--parallel 1` for quality and latency, and at higher values for throughput; do not compare a parallel run's per-task latency to a serial one.

## Running it

```bash
# one engine, serial, one task per scenario
python3 bench/agent_loop.py --base http://127.0.0.1:8003 --model qwen4-35b-a3b \
  --label seppia-1x3090 --tasks bench/agent_tasks --parallel 1 \
  --out bench/results/agent-seppia.jsonl

# multi-slot server, 4 tasks in flight
python3 bench/agent_loop.py --base http://127.0.0.1:8095 --model qwen4-35b-unbound-3gpu \
  --label strata-3gpu --tasks bench/agent_tasks --parallel 4 \
  --out bench/results/agent-strata.jsonl
```

`--only a1-merge-intervals,c2-pagination` runs a subset; `--max-iters` caps turns. The JSONL is append-only, so repeated runs accumulate instead of overwriting.

## What this does not measure

- **Long-horizon work.** Six turns is not a day of a real codebase. These tasks are a floor, not a ceiling.
- **Tool-call formatting at scale.** One JSON object per turn is easier than real function calling with parallel calls; a worse instruction-follower may score lower here than in a native tool API.
- **Quality of the code.** The grader checks behaviour, not style, and a passing solution may be ugly.
- **Cost.** No pricing exists for these engines; the field stays `null`.
- **Statistical strength.** One attempt per task per engine. A single flaky task can move the success rate by 11 points; treat differences under ~2 tasks as noise.
