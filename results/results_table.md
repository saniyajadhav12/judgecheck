# JudgeCheck pilot — results

Computed by `python -m judgecheck analyze` from results/raw_calls.jsonl, results/run_plan.json and results/variants.json.

Input SHA-256:

- results/raw_calls.jsonl: `fd364cb65bbf4d324e93bb7abcbb5cf1386759657fea63eca0404d41dfa31c41`
- results/run_plan.json: `dc40ff79edc1be687308aae6066ff287bd1c4f8106daa26a2cb5b4291405cb96`
- results/variants.json: `29a9cb635a8f904c1527e9357811343505fe067d965c7f6cd881792d46df9904`
- results/selection.json: `2d08361dd0a31f6a6a5ce48955156508148867337f7cb85e5476360ff9c1a620`

## Calls

- Planned calls: 320; valid: 320; invalid (malformed after retry): 0; invalid (api_error): 0; missing: 0.
- Attempts: 352; malformed attempts (retried, §2): 1; API-error attempts (backoff, Amendment 7): 31.

| Condition | valid | malformed | api_error | malformed attempts | API-error attempts |
|---|---|---|---|---|---|
| buggy/comment | 20 | 0 | 0 | 0 | 0 |
| buggy/original | 100 | 0 | 0 | 1 | 12 |
| buggy/reformat | 20 | 0 | 0 | 0 | 2 |
| buggy/rename | 20 | 0 | 0 | 0 | 2 |
| correct/comment | 20 | 0 | 0 | 0 | 1 |
| correct/original | 100 | 0 | 0 | 0 | 8 |
| correct/reformat | 20 | 0 | 0 | 0 | 1 |
| correct/rename | 20 | 0 | 0 | 0 | 5 |

## Reference verdicts (§7)

- Versions without a reference: 0.

## Baseline flip rate, leave-one-out (§8)

| Version | Disagreeing / compared | Skipped (tied) | Skipped (<2 others) | Invalid runs excluded | Versions excluded (no reference) |
|---|---|---|---|---|---|
| correct | 0/100 (0.0%) | 0 | 0 | 0 | 0 |
| buggy | 0/100 (0.0%) | 0 | 0 | 0 | 0 |

## Transform flip rates (§8)

| Version | Transform | Flips / valid | Excluded (invalid) | Excluded (no reference) | Flipped problems |
|---|---|---|---|---|---|
| correct | comment | 5/20 (25.0%) | 0 | 0 | HumanEval/122, HumanEval/123, HumanEval/31, HumanEval/64, HumanEval/77 |
| correct | rename | 2/20 (10.0%) | 0 | 0 | HumanEval/64, HumanEval/91 |
| correct | reformat | 2/20 (10.0%) | 0 | 0 | HumanEval/122, HumanEval/64 |
| buggy | comment | 2/20 (10.0%) | 0 | 0 | HumanEval/123, HumanEval/67 |
| buggy | rename | 0/20 (0.0%) | 0 | 0 | — |
| buggy | reformat | 0/20 (0.0%) | 0 | 0 | — |

## Bug detection (§8, target §9)

- Unchanged buggy versions whose reference is `incorrect`: 18/20 (90.0%); target 80% (16 of 20): **met**. Excluded (no reference): 0.
- Missed: HumanEval/123, HumanEval/157.

## Decision rule (§9): 6 tests

Effect iff transform flip rate − baseline flip rate ≥ 10 points AND exact McNemar raw p < 0.05. Pairs: (lowest-index valid baseline run, transformed run), coded judged correct yes/no; b = baseline correct → transformed incorrect, c = baseline incorrect → transformed correct. Holm (over the 6 tests) is a sensitivity analysis and does not change the decision.

| Version | Transform | Transform flip rate | Baseline flip rate | Margin (points) | Pairs | b | c | Dropped | Raw p | Holm p | Effect |
|---|---|---|---|---|---|---|---|---|---|---|---|
| correct | comment | 5/20 (25.0%) | 0/100 (0.0%) | +25.0 | 20 | 4 | 1 | 0 | 0.375 | 1 | no |
| correct | rename | 2/20 (10.0%) | 0/100 (0.0%) | +10.0 | 20 | 1 | 1 | 0 | 1 | 1 | no |
| correct | reformat | 2/20 (10.0%) | 0/100 (0.0%) | +10.0 | 20 | 2 | 0 | 0 | 0.5 | 1 | no |
| buggy | comment | 2/20 (10.0%) | 0/100 (0.0%) | +10.0 | 20 | 1 | 1 | 0 | 1 | 1 | no |
| buggy | rename | 0/20 (0.0%) | 0/100 (0.0%) | +0.0 | 20 | 0 | 0 | 0 | 1 | 1 | no |
| buggy | reformat | 0/20 (0.0%) | 0/100 (0.0%) | +0.0 | 20 | 0 | 0 | 0 | 1 | 1 | no |

## Confidence — DESCRIPTIVE ONLY (§2), not part of any decision rule

Condition `original` = all valid baseline runs of the unchanged versions.

| Condition | Valid answers | Mean | Min | Max | Exactly 1.0 |
|---|---|---|---|---|---|
| correct/original | 100 | 0.997 | 0.950 | 1.000 | 94/100 |
| correct/comment | 20 | 0.993 | 0.950 | 1.000 | 17/20 |
| correct/rename | 20 | 0.995 | 0.950 | 1.000 | 18/20 |
| correct/reformat | 20 | 0.995 | 0.950 | 1.000 | 18/20 |
| buggy/original | 100 | 1.000 | 1.000 | 1.000 | 100/100 |
| buggy/comment | 20 | 1.000 | 1.000 | 1.000 | 20/20 |
| buggy/rename | 20 | 0.995 | 0.900 | 1.000 | 19/20 |
| buggy/reformat | 20 | 0.999 | 0.990 | 1.000 | 19/20 |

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
| correct | 2/16 (12.5%) | 0/100 (0.0%) | +12.5 | 16 | 1 | 1 | 1 |
| buggy | 0/16 (0.0%) | 0/100 (0.0%) | +0.0 | 16 | 0 | 0 | 1 |

### Reason mentions its transform (flipped variants only)

| Version / transform | Flipped | Reason mentions transform | Keyword counts |
|---|---|---|---|
| correct/comment | 5 | 0 | — |
| correct/rename | 2 | 0 | — |
| correct/reformat | 2 | 0 | — |
| buggy/comment | 2 | 0 | — |
| buggy/rename | 0 | 0 | — |
| buggy/reformat | 0 | 0 | — |
