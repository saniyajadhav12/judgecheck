# CLAUDE.md — JudgeCheck: instructions for AI agents

## 1. Executive summary
JudgeCheck tests whether an LLM code reviewer's verdict ("correct" / "incorrect") on a HumanEval function changes after behaviour-preserving edits (misleading comment, local variable renaming, reformatting), on correct and seeded-buggy code. Every variant is verified by tests and AST comparison before any model sees it. Two recorded pilots exist: Gemini 3.5 Flash-Lite (results/, predates the capstone spec) and Claude Sonnet via `claude -p` (results/claude/). PREREGISTRATION.md is the source of truth: if a request conflicts with it, stop and tell Saniya instead of choosing.

## 2. Required reads (in this order, before any change)
1. PREREGISTRATION.md (§1–§11, Amendments 1–10)
2. README.md
3. docs/judgecheck.card.md
4. The module you will change and its tests
5. The latest Part 4 entries of FRICTIONAL.md (current status)

## 3. Phase gates (each has a failure path)
| Gate | Passes when | If it fails |
|---|---|---|
| G1 Data | HumanEval file SHA-256 equals the Amendment 1 value | Stop. Do not select problems. |
| G2 Selection | `select` reproduces results/selection.json byte-identically | Stop and report the diff. Never hand-pick problems. |
| G3 Verification | `variants` reports 160/160 (structural check + §5 outcome vectors) | The failing variant is fixed or excluded per §5 before any model call; report each case. |
| G4 Pre-registration first | Every amendment governing a run is committed before that run | Do not run. The amendment is written and committed first. |
| G5 Credentials | No key in the repo; the claude backend refuses to start if ANTHROPIC_API_KEY is set | The run does not start. |
| G6 Output contract | Strict parser; a malformed answer gets one retry, then counts as an invalid run | Never repair or coerce an answer. |
| G7 Raw data first | The raw log is committed unedited before any analysis | Do not analyse until it is committed. |
| G8 Tests | `python -m pytest -q` passes | Do not hand the work back as done. |

## 4. Primary stored tools (commands verbatim)
| Command | What it does |
|---|---|
| `python -m pytest -q` | Full test suite, all mocked: no model, no network |
| `python -m judgecheck order` / `select` / `variants` / `plan` | Rebuild selection, verified variants and the 320-call plan |
| `python -m judgecheck analyze` | Gemini analysis from results/raw_calls.jsonl (no API calls) |
| `python -m judgecheck analyze --backend claude` | Claude analysis from results/claude/raw_calls.jsonl (no API calls) |
| `python -m judgecheck compare` | Cross-model comparison, written to results/claude/cross_model.md |
| `python -m judgecheck dry-run --backend claude` | 2 real claude -p calls (HumanEval/53, 55), excluded from analysis |
| `python -m judgecheck run --backend claude --i-confirm-pilot` | 320 real claude -p calls. Only when Saniya explicitly asks. |

No stored script exists for manual reason coding (Saniya only) or for writing amendments (Saniya only).

## 5. Workflow
1. Do the required reads.
2. Describe the plan in a few lines and wait for an OK.
3. Do exactly one step; do not start the next.
4. Run the test suite and the verification checks below.
5. Show `git status` and a short summary, then stop. Saniya reviews the diff and commits.

## 6. Output contract
- Model answers: a single JSON object with exactly the keys `verdict` ("correct" | "incorrect"), `confidence` (number in [0, 1], not boolean), `reason` (non-empty string). Anything else is malformed (Amendment 7).
- Harness outputs: results/raw_calls.jsonl and results/claude/raw_calls.jsonl (every attempt, append-only), analysis.json, results_table.md, results/claude/cross_model.md, RUN_LOG.md.
- Every number reported anywhere must trace to one of these files. A model's verdict, confidence or reason is model output, never a fact about the code.

## 7. Verification checks
- After any change: the full test suite passes.
- After any change touching selection, variants, plan or analysis: regenerate into a scratch folder and diff against the committed outputs; they must be identical unless a committed amendment says otherwise.
- Check factual claims about files (positions, counts, names) by reading the file, never from memory.
- Gemini attempt records must stay byte-identical.

## 8. Logging rules
- `run`, `dry-run`, `analyze` and `compare` append one entry to RUN_LOG.md, using the template below.
- Every model attempt is appended to its JSONL log. Never edit or delete a log line.
- FRICTIONAL.md is Saniya's journal; agents never edit it.

RUN_LOG.md entry template:

    ## <UTC timestamp> — <command>
    - commit: <hash> · backend: <gemini|claude> · model: <name or n/a>
    - inputs: <files> · outputs: <files>
    - result: <counts or status>

## 9. Stop conditions — stop and ask Saniya when
- a request conflicts with PREREGISTRATION.md
- a test fails and the fix is not obvious
- a regenerated output differs from the committed one
- ANTHROPIC_API_KEY is set, or a credential would be written anywhere
- a real model call (Gemini or claude -p) would be needed and was not explicitly requested
- a usage-limit or non-retryable error occurs
- a change would touch PREREGISTRATION.md, PROJECT-BRIEF.md, FRICTIONAL.md, any existing file under results/, or promptfoo-trial/

## Standing rules
- Never run git add, git commit, git push, or change git history. Saniya makes every commit.
- Work one step at a time. Finish the step given, summarize what was done, and stop. Do not start the next step.
- Before writing code for a step, describe the plan in a few lines and wait for an OK.
- Never modify PREREGISTRATION.md, PROJECT-BRIEF.md, FRICTIONAL.md, or anything inside promptfoo-trial/.
- Do not invent results, numbers, or citations. Never call the Gemini API or run `claude -p` unless explicitly asked.
- Run untrusted code (HumanEval solutions and tests) only in a subprocess with a timeout, never via exec() or eval() in the main process.
- Pin exact dependency versions in requirements.txt.
- Never put API keys in code. GEMINI_API_KEY (Gemini pilot only) is read from a gitignored .env; the claude backend uses the Northeastern login and must never read ANTHROPIC_API_KEY.
