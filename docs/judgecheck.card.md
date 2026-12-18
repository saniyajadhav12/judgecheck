# JudgeCheck — human card

## Purpose
Shows an engineering lead how often an AI code reviewer changes its verdict on a function after edits that cannot change what the code does, and how often it catches real bugs, before relying on it.

## What it can verify
- That every edited variant behaves identically to its original: same AST (after the rename map) and the same per-assertion test outcomes, in isolated subprocesses.
- How often a model's verdict changes under each edit, against that model's own baseline variability (5 runs of unchanged code).
- Whether a model follows a strict JSON output contract, and how often it fails.
- Whether two models flip on the same variants.

## What it cannot verify
- Why a model changed its verdict. Its stated reason is model output, not evidence of cause.
- Correctness beyond HumanEval's tests: a "false alarm" may be a valid edge case the tests do not cover.
- Behaviour on real codebases, other prompts, other models or other dates.

## Dependencies
Python 3.13, `pip install -r requirements.txt`. Live runs only: Claude Code with a signed-in Northeastern account (claude backend), or a Gemini key in a gitignored .env (Gemini backend). Everything else, including all tests and analyses, runs offline from the committed logs.

## Annotated commands

    python -m pytest -q                              # all tests, mocked, no model or network
    python -m judgecheck order                       # rebuild the selection order
    python -m judgecheck select                      # the 20 problems and their seeded bugs
    python -m judgecheck variants                    # 160 variants, each verified by AST + tests
    python -m judgecheck plan                        # the 320-call shuffled plan
    python -m judgecheck analyze                     # Gemini results from the committed log
    python -m judgecheck analyze --backend claude    # Claude results from the committed log
    python -m judgecheck compare                     # which variants flipped for which model
    python -m judgecheck run --backend claude --i-confirm-pilot   # NEW model calls (320); needs a model login

## What it produces
results/raw_calls.jsonl and results/claude/raw_calls.jsonl (every attempt), results_table.md and analysis.json per model, results/claude/cross_model.md, RUN_LOG.md.

## Failure modes
1. **Contract violation.** A model answers outside the JSON contract. Claude Sonnet added unrequested keys (`note`, `reason_note`, `hmm`, even `tool_calls`) on many of its 38 malformed attempts out of 349; 9 calls stayed invalid after the retry. The strict parser counts these instead of repairing them; a response schema would hide them.
2. **Drift.** The model behind a name changes between runs, so the same command gives different results. Each attempt records the model version reported by the provider; both pilots used one version throughout, and a rerun on a later date is a new dataset, not a replication.
3. **False-positive explanation check.** The keyword check flagged Claude's one flip as mentioning its transform ("v1"), but the reason only quoted the renamed code. Automatic checks of explanations need a human reading.
4. **Ground-truth mismatch.** The prompt asks whether code is correct "for all valid inputs"; ground truth is HumanEval's tests. Both models raised the same uncovered edge cases (HumanEval/64 empty string, HumanEval/122 negative numbers), so some "flips" may be defensible answers.
5. **Baseline noise and small n.** With 20 problems, a pre-registered effect needs at least 6 one-way flips; real effects smaller than that are undetectable. Claude's correct-code baseline disagreed in 2 of 92 runs.
6. **Isolation failure.** `claude -p` is an agent; run inside the repo it could read results. Each call runs in an empty temporary folder with tools disabled and --safe-mode; removing any of these would contaminate the run.

## Where the numbers come from
Every figure above is computed by `analyze` / `compare` from the committed raw logs, or counted directly from them; see results/results_table.md, results/claude/results_table.md and results/claude/cross_model.md.
