# Agent tasks

Nine tasks, three per scenario. Each directory holds:

```
<id>/task.json   id, scenario, title, prompt (what the model sees)
<id>/files/      the starting workspace, copied per attempt
<id>/check.py    the hidden grader, never copied into the workspace
```

The agent gets `task.json`'s prompt and the files. `check.py` stays outside: `run_tests` copies the current workspace to a temp directory, adds the grader as `_check.py`, runs it, and returns only pass/fail plus the last 900 characters of output. The agent cannot read or edit the tests, so it has to reason from the failure instead of tuning to the assertions.

Every task ships **failing**, and every task is proven **passable** by a reference patch kept outside the repository. That check is run whenever a task changes: `pristine → rc≠0`, `patch → rc=0`.

| id | scenario | checks |
| :--- | :--- | :--- |
| `a1-merge-intervals` | codegen | merge touching ranges, sorted output, empty input, no mutation of the argument |
| `a2-chunk-compress` | codegen | `chunk` with `n<1` raising `ValueError`, last chunk short, `compress_ranges` edge cases |
| `a3-parse-duration` | codegen | `1d2h30m`, bare seconds, empty string, unknown and repeated units |
| `b1-inventory-paging` | debug | 1-based pages, out-of-range page returns `[]`, zero and negative stock excluded |
| `b2-csv-quotes` | debug | quoted commas, doubled quotes, empty line, `load()` mapping |
| `b3-ttl-cache` | debug | expiry when age ≥ ttl, `get` restarts the ttl, missing key, `size` |
| `c1-price-rename` | multi-file | `unit_price` everywhere, read-only `price` alias, existing tests still green |
| `c2-pagination` | multi-file | `list_products(page, per_page)` returning `(items, total)`, `ValueError` on bad arguments |
| `c3-validators` | multi-file | new `shop/validators.py`, same error messages, tests extended |

Sizes are deliberate: a task must fit in a few thousand tokens so a failure points at the model, not at the context window. All nine together fit in one 32K prompt.

## Adding a task

1. Create `<id>/{task.json,files/,check.py}`.
2. Make `check.py` fail on the untouched `files/` and print nothing on success except `ok`.
3. Keep grading behavioural: assert results, not implementation shape.
4. Prove it: apply a reference solution in a temp copy and confirm `check.py` exits 0. A task nobody has solved is not a task, it is a guess.

Reference patches stay out of the repository on purpose — publishing them would let a model that has seen this repository pass by memorisation.
