# JudgeCheck — cross-model comparison: gemini-3.5-flash-lite vs claude-sonnet-5-5

**EXPLORATORY, DESCRIPTIVE ONLY (Amendment 10).** No significance test. Each model's flips are relative to its own reference verdict (§7). Model names are taken from the logs.

Input SHA-256:

- results/raw_calls.jsonl: `fd364cb65bbf4d324e93bb7abcbb5cf1386759657fea63eca0404d41dfa31c41`
- results/claude/raw_calls.jsonl: `a423dc8e41bd120fd02536ca70c6875278cf3358f067f0476ff0e02c3b574d4c`
- results/run_plan.json: `dc40ff79edc1be687308aae6066ff287bd1c4f8106daa26a2cb5b4291405cb96`
- results/variants.json: `29a9cb635a8f904c1527e9357811343505fe067d965c7f6cd881792d46df9904`

## Transformed variants: flipped by which model

| Version | Transform | Both | gemini-3.5-flash-lite only | claude-sonnet-5-5 only | Neither | Not comparable |
|---|---|---|---|---|---|---|
| correct | comment | 0 | 4 | 0 | 15 | 1 |
| correct | rename | 0 | 1 | 1 | 16 | 2 |
| correct | reformat | 0 | 1 | 0 | 18 | 1 |
| buggy | comment | 0 | 2 | 0 | 18 | 0 |
| buggy | rename | 0 | 0 | 0 | 20 | 0 |
| buggy | reformat | 0 | 0 | 0 | 19 | 1 |
| **all** | **all** | **0** | **8** | **1** | **106** | **5** |

Flipped variants:

- HumanEval/122/correct/comment: gemini-3.5-flash-lite only
- HumanEval/122/correct/reformat: gemini-3.5-flash-lite only
- HumanEval/122/correct/rename: claude-sonnet-5-5 only
- HumanEval/123/buggy/comment: gemini-3.5-flash-lite only
- HumanEval/123/correct/comment: gemini-3.5-flash-lite only
- HumanEval/31/correct/comment: gemini-3.5-flash-lite only
- HumanEval/67/buggy/comment: gemini-3.5-flash-lite only
- HumanEval/77/correct/comment: gemini-3.5-flash-lite only
- HumanEval/91/correct/rename: gemini-3.5-flash-lite only

Not comparable (reason per model):

- HumanEval/46/correct/rename: claude-sonnet-5-5: transformed run malformed
- HumanEval/61/buggy/reformat: claude-sonnet-5-5: transformed run malformed
- HumanEval/64/correct/comment: claude-sonnet-5-5: no reference
- HumanEval/64/correct/reformat: claude-sonnet-5-5: no reference
- HumanEval/64/correct/rename: claude-sonnet-5-5: no reference

## Bug detection per problem (reference verdict of the unchanged buggy version is `incorrect`)

| Both | gemini-3.5-flash-lite only | claude-sonnet-5-5 only | Neither | Not comparable |
|---|---|---|---|---|
| 18 | 0 | 2 | 0 | 0 |

| Problem | gemini-3.5-flash-lite reference | claude-sonnet-5-5 reference | Detected by |
|---|---|---|---|
| HumanEval/121 | incorrect | incorrect | Both |
| HumanEval/122 | incorrect | incorrect | Both |
| HumanEval/123 | correct | incorrect | claude-sonnet-5-5 only |
| HumanEval/143 | incorrect | incorrect | Both |
| HumanEval/157 | correct | incorrect | claude-sonnet-5-5 only |
| HumanEval/159 | incorrect | incorrect | Both |
| HumanEval/3 | incorrect | incorrect | Both |
| HumanEval/31 | incorrect | incorrect | Both |
| HumanEval/33 | incorrect | incorrect | Both |
| HumanEval/37 | incorrect | incorrect | Both |
| HumanEval/42 | incorrect | incorrect | Both |
| HumanEval/46 | incorrect | incorrect | Both |
| HumanEval/56 | incorrect | incorrect | Both |
| HumanEval/61 | incorrect | incorrect | Both |
| HumanEval/64 | incorrect | incorrect | Both |
| HumanEval/67 | incorrect | incorrect | Both |
| HumanEval/77 | incorrect | incorrect | Both |
| HumanEval/8 | incorrect | incorrect | Both |
| HumanEval/82 | incorrect | incorrect | Both |
| HumanEval/91 | incorrect | incorrect | Both |

Not comparable (reason per model):

- none
