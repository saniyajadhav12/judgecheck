# VERIFICATION — verified-data attestation for JudgeCheck

Every field and number JudgeCheck emits or this repo reports, labelled by where it comes from: **record** (logged as observed), **script-output** (computed by committed code from records), **external-source** (third-party data), **local-evidence** (observed on my machine, not reproducible from the repo), **model-inference** (a model's answer), **your-input** (my own judgement or design choice), **missing** (not measured).

## 1. Verified-vs-inferred boundary

| Field / number | Label | Source |
|---|---|---|
| HumanEval problems, prompts, canonical solutions, tests | external-source | data/HumanEval.jsonl.gz; SHA-256 matches the official openai/human-eval release (Amendment 1) |
| Definition of "correct" = passes HumanEval's tests | your-input | PREREGISTRATION §4; a design choice, stricter prompt wording noted as a limitation |
| Selection order, 20 problems, 3 skipped | script-output | `order`, `select` → results/selection_order.json, results/selection.json |
| Seeded bug per problem, operator distribution | script-output | `select` (Amendment 4) → results/selection.json |
| 160 variants, structural check, 160/160 verified | script-output | `variants` → results/variants.json |
| 320-call shuffled plan | script-output | `plan` → results/run_plan.json |
| verdict, confidence, reason of every call | model-inference | results/raw_calls.jsonl, results/claude/raw_calls.jsonl. Model output, never a fact about the code |
| Model version per call | record | reported by the provider, logged with every attempt |
| valid / malformed status, attempts, retries, API errors | script-output | strict parser + logs; tallied in each results_table.md |
| Malformed-answer breakdown by parser reason | script-output | `python scripts/malformed_breakdown.py <log>` |
| Reference verdicts, baseline and transform flip rates, McNemar b/c/p, Holm p, effect decisions, bug detection rate | script-output | `analyze` → results/analysis.json, results/results_table.md (Gemini); results/claude/ (Claude) |
| Confidence summaries | script-output over model-inference | `analyze`; descriptive only (§2) |
| Keyword check on flipped reasons | script-output | `analyze` (Amendment 9); one known false positive (Claude, HumanEval/122 "v1"), so it needs a human reading |
| Cross-model counts (both / one / neither / not comparable) | script-output | `compare` → results/claude/cross_model.md |
| Manual reason coding (bug 11, other 4, vague 3, n/a 2) | your-input | results/manual_reason_coding.csv, coded by me before viewing flip results |
| Decision thresholds (10 points, p < 0.05, 80% detection) | your-input | PREREGISTRATION §9; pilot design choices, not validated thresholds |
| Interpretation of the HumanEval/64 and /122 edge cases | your-input | my reading of the logged model reasons (FRICTIONAL.md) |
| Gemini free-tier limits (15 RPM, 500 RPD) | external-source | read in Google AI Studio on 2026-12-08; not re-verifiable from this repo |
| Claude trial: ~760 input tokens per call, 2–3 s per call | local-evidence | trial output on my machine (2026-12-18), not committed |
| Test counts (e.g. 216 passed) | local-evidence | `python -m pytest -q` output; rerunnable |
| Why a model changed its verdict | missing | not measurable here; stated reasons are model output |
| Manual reason coding for Claude | missing | not repeated (Amendment 10) |

## 2. Every reported number, traced

| Figure | Value | Command | File |
|---|---|---|---|
| Gemini transform flips | 11 of 120 | `analyze` | results/results_table.md (transform flip rates) |
| Gemini baseline disagreement | 0 of 200 | `analyze` | results/results_table.md |
| Gemini bug detection | 18 of 20 | `analyze` | results/results_table.md |
| Gemini closest test | correct/comment, p = 0.375 | `analyze` | results/results_table.md |
| Gemini malformed / API errors | 1 malformed of 352 attempts; 31 HTTP 503 | `analyze`, `scripts/malformed_breakdown.py` | results/results_table.md |
| Claude transform flips | 1 of 115 comparable | `analyze --backend claude` | results/claude/results_table.md |
| Claude baseline disagreement | 2 of 92 (correct), 0 of 100 (buggy) | `analyze --backend claude` | results/claude/results_table.md |
| Claude bug detection | 20 of 20 | `analyze --backend claude` | results/claude/results_table.md |
| Claude calls | 311 valid, 9 invalid (malformed); 38 malformed of 349 attempts | `analyze --backend claude`, `scripts/malformed_breakdown.py` | results/claude/results_table.md |
| Cross-model flips | both 0, Gemini only 8, Claude only 1, neither 106, not comparable 5 | `compare` | results/claude/cross_model.md |
| Manual reason coding | bug 11, other 4, vague 3, n/a 2 | none (my coding) | results/manual_reason_coding.csv |

No model judgement is reported as a fact: verdicts and reasons appear only as what the model said.

## 3. Ethics gate

Command: `./scripts/ethics_gate.sh`

- **Privacy:** scans every commit for Gemini and Anthropic key patterns, checks that no .env, key or credential file is tracked and that .env files are ignored, lists untracked files for review, and checks the Claude logs for credential fields.
- **Honesty:** regenerates both analyses and the cross-model comparison from the committed raw logs into a temporary folder and requires them to match the committed outputs (results/analysis.json ignoring only the manual_coding_sheet_written bookkeeping flag; see FRICTIONAL.md, fresh-clone test).

If either part fails, no run happens and nothing is reported until it passes. The latest output is saved in reports/ethics_gate.txt.

## 4. Attestation

I read every row above against the files it cites. A tool did not certify this; I did.

Signed: Saniya Maruti Jadhav, 2026-12-18
