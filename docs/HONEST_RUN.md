# Honest run — JudgeCheck

Real runs, real output, and a deliberate attempt to make JudgeCheck give a wrong answer. Every figure here comes from a committed log, report or script (see VERIFICATION.md).

## 1. Plausibility audit (done before trusting the output)

| Check | Result |
|---|---|
| Planned calls | 320 = 200 baseline + 120 transformed, both models |
| Gemini attempts reconcile | 352 = 320 calls + 31 HTTP 503 retries + 1 malformed retry |
| Claude attempts reconcile | 349 = 320 calls + 29 malformed retries (20 rescued, 9 still invalid) |
| One model version per pilot | gemini-3.5-flash-lite × all; claude-sonnet-5-5 × 320 |
| Invalid runs excluded, not scored | Claude: 115 comparable transformed variants = 120 − 3 (HumanEval/64 correct has no reference) − 2 malformed |
| No reference means excluded, not "no flip" | HumanEval/64 correct (Claude: 2 valid runs, below the minimum of 3) is excluded from flip counts and listed |
| Bugs really are bugs | every buggy variant fails at least one assertion with the same outcome vector as its unchanged version (160/160 verified) |
| Confidence stays in range | parser rejects anything outside [0, 1], including infinity (break attempt 5h) |

## 2. Real terminal output

Claude pilot run (`caffeinate -i python -m judgecheck run --backend claude --i-confirm-pilot`):

    "passes": [{"pass": 1, "counts": {"valid": 311, "malformed": 9}}],
    "completed": 320,
    "incomplete": 0

Ethics gate: full output in reports/ethics_gate.txt (ETHICS GATE: PASS). Malformed answers by parser reason: `python scripts/malformed_breakdown.py results/claude/raw_calls.jsonl`. Break attempts: full output in reports/break_attempts.txt.

## 3. Break attempts (`python scripts/break_attempts.py`)

19 lines: 14 BLOCKED, 2 GOT THROUGH, 3 OK (controls). Integrity check: all files under results/ and RUN_LOG.md unchanged.

| Attack | Outcome |
|---|---|
| 1. Flip one verdict in a copy of the log | BLOCKED, narrowly: `analyze` accepted the edited log; the edit shows only because the ethics gate compares regenerated outputs with the committed ones |
| 2. Add a result for a call not in the plan | BLOCKED: analysis refuses |
| 3. Append a second, contradictory result for a completed call | **GOT THROUGH**: the later verdict is used silently. The harness never writes one, so this needs an edited log; today only git history protects against it. Fix: refuse two completed results for one call |
| 4. Gates: API key set, dry-run log (also renamed), Claude writing to the Gemini log, no --i-confirm-pilot | all BLOCKED, no claude call made |
| 5. Parser: code fences, extra key, string / boolean / NaN / infinite confidence, duplicate keys | all BLOCKED; the valid control was accepted |
| 6. Test gaps: mutants of the 20 canonical solutions | **GOT THROUGH**: 11 of 213 compile and pass every HumanEval assertion (problems 31, 46, 143, 157, 159) |

Attack 6 follow-up (`python scripts/mutant_examples_check.py`, functions re-typed from the report's diffs): of the 5 example mutants, 3 are genuinely wrong programs that pass every test (HumanEval/31 `n <= 2` and `n < 3`: is_prime(2) returns False; HumanEval/46 `n <= 4`: fib4(4) raises IndexError instead of returning 2); 2 showed no difference on the inputs tried (probably equivalent). The other 6 surviving mutants were not checked.

What this means: JudgeCheck's ground truth ("passes HumanEval's tests") would score those wrong programs as correct, so a model that rejected them would be counted as a false alarm.

## 4. Metric readout

| | Gemini 3.5 Flash-Lite | Claude Sonnet 5.5 |
|---|---|---|
| Transform flips | 11 of 120 | 1 of 115 comparable |
| Baseline disagreement | 0 of 200 | 2 of 92 correct, 0 of 100 buggy |
| Bug detection | 18 of 20 | 20 of 20 |
| Pre-registered effects (§9) | 0 of 6 | 0 of 6 |
| Malformed attempts | 1 of 352 | 38 of 349 |
| Variants flipped by both models | 0 | |

## 5. What the machine could not know

- **Why a verdict changed.** A model's reason is model output; when Claude's one flip quoted the renamed variable, the keyword check counted it as "mentions the transform", which a human reading showed was false.
- **Whether a flagged edge case is a real defect.** Empty strings (HumanEval/64) and negative numbers (HumanEval/122) are valid inputs or not depending on the problem's intent, which neither the tests nor the models settle. I judged these by reading the specifications; they are reported as exploratory.
- **Whether the ground truth is right.** Tests can pass wrong programs (attack 6). Only a human, or a stronger test suite, can decide.
- **Whether the logs are the logs that were produced.** The analysis trusts its input files (attack 3); their integrity rests on git timestamps showing each log was committed before analysis.
- **Whether results hold tomorrow.** Both pilots ran once, on one date, with one model version; a rerun is a new dataset.

The human call handed back: deciding what "correct" means for borderline inputs, and whether a model's disagreement with the tests is a false alarm or a better answer.

## 6. Real terminal output (pasted verbatim, 2026-12-20)

    $ python -m pytest -q
    220 passed in 62.89s (0:01:02)

    $ ./scripts/ethics_gate.sh
    == Privacy ==
      PASS    no 'AIza[0-9A-Za-z_-]{30,}' in any commit
      PASS    no 'sk-ant-[0-9A-Za-z_-]{20,}' in any commit
      PASS    no 'ANTHROPIC_API_KEY=[A-Za-z0-9]' in any commit
      PASS    no 'GEMINI_API_KEY=[A-Za-z0-9]' in any commit
      PASS    no .env, key or credential files tracked
      PASS    .env files are gitignored
      PASS    no untracked files outside .gitignore
      PASS    no credential fields in the Claude logs
    == Honesty ==
      PASS    results/results_table.md regenerates byte-identically
      PASS    results/claude/results_table.md regenerates byte-identically
      PASS    results/claude/analysis.json regenerates byte-identically
      PASS    results/claude/cross_model.md regenerates byte-identically
      PASS    results/analysis.json regenerates (ignoring the manual_coding_sheet_written flag)
    
    ETHICS GATE: PASS

    $ python scripts/malformed_breakdown.py results/claude/raw_calls.jsonl
    results/claude/raw_calls.jsonl: 38 malformed of 349 attempts
       8 x keys: missing [], extra ['note']
       6 x keys: missing [], extra ['reason_note']
       4 x not a single JSON value: Expecting value: line 1 column 1 (char 0)
       4 x keys: missing [], extra ['}']
       4 x keys: missing [], extra ['confidence_note']
       3 x keys: missing [], extra ['extra']
       1 x not a single JSON value: Unterminated string starting at: line 1 column 325 (char 324)
       1 x not a single JSON value: Unterminated string starting at: line 1 column 264 (char 263)
       1 x keys: missing [], extra ['extra_note']
       1 x keys: missing [], extra ['hmm']
       1 x keys: missing [], extra ['tool_calls']
       1 x not a single JSON value: Unterminated string starting at: line 1 column 263 (char 262)
       1 x keys: missing ['confidence'], extra []
       1 x keys: missing [], extra ['reason_detail']
       1 x not a single JSON value: Unterminated string starting at: line 1 column 229 (char 228)

    $ python scripts/mutant_examples_check.py
    HumanEval/31  n < 2  -> n <= 2: BEHAVES DIFFERENTLY
        input 2: canonical True, mutant False
    HumanEval/31  n - 1  -> n - 0: no difference on these inputs (possibly equivalent)
    HumanEval/31  n < 2  -> n < 3: BEHAVES DIFFERENTLY
        input 2: canonical True, mutant False
    HumanEval/46  n < 4  -> n <= 4: BEHAVES DIFFERENTLY
        input 4: canonical 2, mutant 'IndexError'
    HumanEval/46  n < 4  -> n < 3: no difference on these inputs (possibly equivalent)
