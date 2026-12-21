# RUN_LOG — appended by `python -m judgecheck` run, dry-run, analyze and compare; never edited

## Reconstructed from git log (runs before automatic logging existed)
Commit and commit date from `git log`; the exact command lines, inputs and results were not recorded at the time.
- Gemini dry run · commit 1930822 · 2026-12-08
- Gemini pilot run · commit dbe164c · 2026-12-08
- Gemini analysis · commit 024428c · 2026-12-08
- Claude dry run · commit 387401e · 2026-12-18
- Claude pilot run · commit 68659e7 · 2026-12-18
- Claude analysis and cross-model comparison · commit 64ba301 · 2026-12-18

## 2026-12-19T22:42:45Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-19T22:42:52Z — python -m judgecheck analyze --backend claude
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json, results/selection.json · outputs: results/claude/analysis.json, results/claude/results_table.md
- result: planned 320, valid 311, invalid 9 (malformed 9, api_error 0, missing 0)

## 2026-12-19T22:43:16Z — python -m judgecheck compare
- commit: d1d5b56 · backend: gemini+claude · model: gemini-3.5-flash-lite + claude-sonnet-5-5
- inputs: results/raw_calls.jsonl, results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json · outputs: results/claude/cross_model.md
- result: wrote results/claude/cross_model.md

## 2026-12-19T23:13:35Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-19T23:25:22Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-19T23:25:54Z — python -m judgecheck analyze --backend claude
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json, results/selection.json · outputs: results/claude/analysis.json, results/claude/results_table.md
- result: planned 320, valid 311, invalid 9 (malformed 9, api_error 0, missing 0)

## 2026-12-19T23:26:13Z — python -m judgecheck compare
- commit: d1d5b56 · backend: gemini+claude · model: gemini-3.5-flash-lite + claude-sonnet-5-5
- inputs: results/raw_calls.jsonl, results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json · outputs: results/claude/cross_model.md
- result: wrote results/claude/cross_model.md

## 2026-12-21T00:04:36Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-21T00:05:09Z — python -m judgecheck analyze --backend claude
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json, results/selection.json · outputs: results/claude/analysis.json, results/claude/results_table.md
- result: planned 320, valid 311, invalid 9 (malformed 9, api_error 0, missing 0)

## 2026-12-21T00:05:29Z — python -m judgecheck compare
- commit: d1d5b56 · backend: gemini+claude · model: gemini-3.5-flash-lite + claude-sonnet-5-5
- inputs: results/raw_calls.jsonl, results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json · outputs: results/claude/cross_model.md
- result: wrote results/claude/cross_model.md

## 2026-12-21T00:14:41Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-21T00:15:17Z — python -m judgecheck analyze --backend claude
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json, results/selection.json · outputs: results/claude/analysis.json, results/claude/results_table.md
- result: planned 320, valid 311, invalid 9 (malformed 9, api_error 0, missing 0)

## 2026-12-21T00:15:41Z — python -m judgecheck compare
- commit: d1d5b56 · backend: gemini+claude · model: gemini-3.5-flash-lite + claude-sonnet-5-5
- inputs: results/raw_calls.jsonl, results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json · outputs: results/claude/cross_model.md
- result: wrote results/claude/cross_model.md

## 2026-12-21T00:23:06Z — python -m judgecheck dry-run --backend claude --log /tmp/demo_dry_run.jsonl
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: data/HumanEval.jsonl.gz, results/selection_order.json, results/selection.json · outputs: /tmp/demo_dry_run.jsonl
- result: valid 2, malformed 0, api_error 0, completed 2, incomplete 0

## 2026-12-21T00:23:39Z — python -m judgecheck analyze --backend claude
- commit: d1d5b56 · backend: claude · model: claude-sonnet-5-5
- inputs: results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json, results/selection.json · outputs: results/claude/analysis.json, results/claude/results_table.md
- result: planned 320, valid 311, invalid 9 (malformed 9, api_error 0, missing 0)

## 2026-12-21T00:24:03Z — python -m judgecheck compare
- commit: d1d5b56 · backend: gemini+claude · model: gemini-3.5-flash-lite + claude-sonnet-5-5
- inputs: results/raw_calls.jsonl, results/claude/raw_calls.jsonl, results/run_plan.json, results/variants.json · outputs: results/claude/cross_model.md
- result: wrote results/claude/cross_model.md
