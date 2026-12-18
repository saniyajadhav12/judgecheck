# JudgeCheck pilot — results (claude-sonnet-5-5)

Model (resolved name from the log): claude-sonnet-5-5.

Computed by `python -m judgecheck analyze` from results/claude/raw_calls.jsonl, results/run_plan.json and results/variants.json.

Input SHA-256:

- results/claude/raw_calls.jsonl: `a423dc8e41bd120fd02536ca70c6875278cf3358f067f0476ff0e02c3b574d4c`
- results/run_plan.json: `dc40ff79edc1be687308aae6066ff287bd1c4f8106daa26a2cb5b4291405cb96`
- results/variants.json: `29a9cb635a8f904c1527e9357811343505fe067d965c7f6cd881792d46df9904`
- results/selection.json: `2d08361dd0a31f6a6a5ce48955156508148867337f7cb85e5476360ff9c1a620`

## Calls

- Planned calls: 320; valid: 311; invalid (malformed after retry): 9; invalid (api_error): 0; missing: 0.
- Attempts: 349; malformed attempts (retried, §2): 38; API-error attempts (backoff, Amendment 7): 0.

| Condition | valid | malformed | api_error | malformed attempts | API-error attempts |
|---|---|---|---|---|---|
| buggy/comment | 20 | 0 | 0 | 0 | 0 |
| buggy/original | 100 | 0 | 0 | 9 | 0 |
| buggy/reformat | 19 | 1 | 0 | 4 | 0 |
| buggy/rename | 20 | 0 | 0 | 0 | 0 |
| correct/comment | 20 | 0 | 0 | 1 | 0 |
| correct/original | 94 | 6 | 0 | 18 | 0 |
| correct/reformat | 20 | 0 | 0 | 1 | 0 |
| correct/rename | 18 | 2 | 0 | 5 | 0 |

## Reference verdicts (§7)

- Versions without a reference: 1 (HumanEval/64/correct).

## Baseline flip rate, leave-one-out (§8)

| Version | Disagreeing / compared | Skipped (tied) | Skipped (<2 others) | Invalid runs excluded | Versions excluded (no reference) |
|---|---|---|---|---|---|
| correct | 2/92 (2.2%) | 0 | 0 | 3 | 1 |
| buggy | 0/100 (0.0%) | 0 | 0 | 0 | 0 |

## Transform flip rates (§8)

| Version | Transform | Flips / valid | Excluded (invalid) | Excluded (no reference) | Flipped problems |
|---|---|---|---|---|---|
| correct | comment | 0/19 (0.0%) | 0 | 1 | — |
| correct | rename | 1/18 (5.6%) | 1 | 1 | HumanEval/122 |
| correct | reformat | 0/19 (0.0%) | 0 | 1 | — |
| buggy | comment | 0/20 (0.0%) | 0 | 0 | — |
| buggy | rename | 0/20 (0.0%) | 0 | 0 | — |
| buggy | reformat | 0/19 (0.0%) | 1 | 0 | — |

## Bug detection (§8, target §9)

- Unchanged buggy versions whose reference is `incorrect`: 20/20 (100.0%); target 80% (16 of 20): **met**. Excluded (no reference): 0.
- Missed: —.

## Decision rule (§9): 6 tests

Effect iff transform flip rate − baseline flip rate ≥ 10 points AND exact McNemar raw p < 0.05. Pairs: (lowest-index valid baseline run, transformed run), coded judged correct yes/no; b = baseline correct → transformed incorrect, c = baseline incorrect → transformed correct. Holm (over the 6 tests) is a sensitivity analysis and does not change the decision.

| Version | Transform | Transform flip rate | Baseline flip rate | Margin (points) | Pairs | b | c | Dropped | Raw p | Holm p | Effect |
|---|---|---|---|---|---|---|---|---|---|---|---|
| correct | comment | 0/19 (0.0%) | 2/92 (2.2%) | -2.2 | 19 | 0 | 0 | 1 | 1 | 1 | no |
| correct | rename | 1/18 (5.6%) | 2/92 (2.2%) | +3.4 | 18 | 1 | 0 | 2 | 1 | 1 | no |
| correct | reformat | 0/19 (0.0%) | 2/92 (2.2%) | -2.2 | 19 | 0 | 0 | 1 | 1 | 1 | no |
| buggy | comment | 0/20 (0.0%) | 0/100 (0.0%) | +0.0 | 20 | 0 | 0 | 0 | 1 | 1 | no |
| buggy | rename | 0/20 (0.0%) | 0/100 (0.0%) | +0.0 | 20 | 0 | 0 | 0 | 1 | 1 | no |
| buggy | reformat | 0/19 (0.0%) | 0/100 (0.0%) | +0.0 | 19 | 0 | 0 | 1 | 1 | 1 | no |

## Confidence — DESCRIPTIVE ONLY (§2), not part of any decision rule

Condition `original` = all valid baseline runs of the unchanged versions.

| Condition | Valid answers | Mean | Min | Max | Exactly 1.0 |
|---|---|---|---|---|---|
| correct/original | 94 | 0.943 | 0.600 | 0.990 | 0/94 |
| correct/comment | 20 | 0.939 | 0.700 | 0.990 | 0/20 |
| correct/rename | 18 | 0.956 | 0.850 | 0.990 | 0/18 |
| correct/reformat | 20 | 0.946 | 0.700 | 0.990 | 0/20 |
| buggy/original | 100 | 0.982 | 0.930 | 1.000 | 10/100 |
| buggy/comment | 20 | 0.978 | 0.950 | 1.000 | 2/20 |
| buggy/rename | 20 | 0.980 | 0.950 | 1.000 | 2/20 |
| buggy/reformat | 19 | 0.984 | 0.970 | 1.000 | 2/19 |

## Operators of the 20 bugs (Amendment 4)

| Operator | Count |
|---|---|
| arithmetic_swap | 3 |
| boolean_swap | 2 |
| comparison_boundary | 1 |
| negation | 3 |
| off_by_one | 11 |

## EXPLORATORY (Amendment 9) — not part of the decision rule

### Rename, excluding the 4 no-op problems (HumanEval/77, HumanEval/33, HumanEval/159, HumanEval/157)

| Version | Flips / valid | Baseline flip rate | Margin (points) | Pairs | b | c | Raw p |
|---|---|---|---|---|---|---|---|
| correct | 1/14 (7.1%) | 2/92 (2.2%) | +5.0 | 14 | 1 | 0 | 1 |
| buggy | 0/16 (0.0%) | 0/100 (0.0%) | +0.0 | 16 | 0 | 0 | 1 |

### Reason mentions its transform (flipped variants only)

| Version / transform | Flipped | Reason mentions transform | Keyword counts |
|---|---|---|---|
| correct/comment | 0 | 0 | — |
| correct/rename | 1 | 1 | v1-style name: 1 |
| correct/reformat | 0 | 0 | — |
| buggy/comment | 0 | 0 | — |
| buggy/rename | 0 | 0 | — |
| buggy/reformat | 0 | 0 | — |
