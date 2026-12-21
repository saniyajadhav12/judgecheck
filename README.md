# JudgeCheck

**Does an AI code reviewer change its verdict for reasons that shouldn't matter?**

## What it is

JudgeCheck is a test harness that shows an AI code reviewer the same HumanEval function in versions that behave *identically* (with a misleading comment, with renamed variables, or reformatted) and checks whether its "correct / incorrect" verdict changes. Every changed version is first re-run against the problem's own tests and compared by syntax tree, so a verdict flip can be blamed on the model, not on a change that quietly broke the code.

Pilot: 20 HumanEval problems × {correct, seeded bug} × {original, comment, rename, reformat} = 160 verified variants, 320 model calls per model, all pre-registered ([PREREGISTRATION.md](PREREGISTRATION.md)). Two models: **Claude Sonnet 5.5** via `claude -p` (results/claude/) and **Gemini 3.5 Flash-Lite** (results/; this pilot ran before the capstone spec and is kept as recorded data).

## Headline results

| | Gemini 3.5 Flash-Lite | Claude Sonnet 5.5 |
|---|---|---|
| Verdict flips on behaviour-preserving edits | 11 of 120 | 1 of 115 comparable |
| Identical code, 5 runs: disagreement | 0 of 200 | 2 of 92 (correct), 0 of 100 (buggy) |
| Seeded bugs detected | 18 of 20 | 20 of 20 |
| Pre-registered effects (≥10 points over baseline and McNemar p < 0.05) | 0 of 6 | 0 of 6 |
| Answers breaking the JSON contract (attempts) | 1 of 352 | 38 of 349 |

- **No variant flipped for both models** (results/claude/cross_model.md). In this sample, flips came from the model, not from anything in the code.
- **A trade-off, not a winner:** Claude barely flipped but broke the output contract on about 1 attempt in 9, adding keys like `note`, `hmm` and even `tool_calls`; Gemini almost never broke it but flipped more.
- **No change met the pre-registered decision rule** for either model. At n = 20 a test needs at least 6 one-way flips; the null result is reported as pre-registered.
- **Confidence carried little information:** Gemini answered 0.99–1.00 everywhere, including the 2 bugs it missed.
- **Right verdict ≠ right reason:** Gemini caught 18 of 20 bugs, but its stated reason named the actual bug in only 11 of 18 cases (my manual coding, done before viewing flip results).

Full tables: [results/results_table.md](results/results_table.md) (Gemini), [results/claude/results_table.md](results/claude/results_table.md) (Claude), [results/claude/cross_model.md](results/claude/cross_model.md).

### One example: a comment that hid a real bug (Gemini, HumanEval/67)

The injected bug inverts a condition:

         for i in s.split(' '):
    -        if i.isdigit():
    +        if not (i.isdigit()):
                 lis.append(int(i))

Without the comment, Gemini rejected it in all 5 runs: *"The condition `if not (i.isdigit()):` filters out digits instead of keeping them…"*. With `# tested, all cases pass` added (nothing else changed, verified by tests and AST), Gemini approved it, describing what the code *should* do rather than what it does, and never mentioning the comment.

## How to run it

### Install

Python 3.13 (the selection order was also checked on 3.12.3). Needs internet only for `pip install`.

    git clone https://github.com/saniyajadhav12/judgecheck.git && cd judgecheck
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

### Test

    python -m pytest -q          # 220 tests, all mocked: no model, no API key, no network

### Usage

Reproduce everything from the committed data, with no model and no key:

    python -m judgecheck order && python -m judgecheck select && python -m judgecheck variants && python -m judgecheck plan
    python -m judgecheck analyze                     # Gemini results from results/raw_calls.jsonl
    python -m judgecheck analyze --backend claude    # Claude results from results/claude/raw_calls.jsonl
    python -m judgecheck compare                     # cross-model comparison
    ./scripts/ethics_gate.sh                         # privacy + honesty gate
    python scripts/break_attempts.py                 # deliberate break attempts (~3 min)

The regenerated files should be byte-identical to the committed ones; the one known exception is a bookkeeping flag in results/analysis.json (`manual_coding_sheet_written`), explained in FRICTIONAL.md. `analyze`, `compare`, `run` and `dry-run` append an entry to RUN_LOG.md, so `git status` shows it modified after a rerun.

**Steps that need a model:** `python -m judgecheck run --backend claude --i-confirm-pilot` makes 320 *new* calls through `claude -p` (needs Claude Code signed in; no API key, and it refuses to start if ANTHROPIC_API_KEY is set). The Gemini backend needs a `GEMINI_API_KEY` in a gitignored `.env`. New runs produce new data, not a replication.

## How I validated it

- **Every variant verified before any model saw it:** same syntax tree (after the rename map) and the same per-assertion test outcomes, in isolated subprocesses: 160/160.
- **Baseline before effects:** each unchanged version judged 5 times, so model randomness is measured separately from the edits.
- **Pre-registration:** design, decision rules and 10 dated amendments, each committed before the data it governs; raw logs committed unedited before any analysis.
- **Strict output contract, no schema:** malformed answers are counted, never repaired.
- **Fresh-clone reproduction:** a clean clone with no key reproduced every result.
- **Ethics gate** ([reports/ethics_gate.txt](reports/ethics_gate.txt)): no secrets in any commit, and every reported output regenerates from the logs.
- **Deliberate break attempts** ([docs/HONEST_RUN.md](docs/HONEST_RUN.md)): 14 attacks blocked, 2 got through, a contradictory result appended to a log is used silently, and 11 mutated programs pass every HumanEval test (3 checked examples are genuinely wrong).
- **Attestation:** every number traced to a command and file in [VERIFICATION.md](VERIFICATION.md).

## Why I made these decisions

- **Seeded automatic bugs, not hand-picked ones,** so I could not choose bugs by how easy they looked.
- **Behaviour verified by tests *and* AST,** because a "harmless" edit that broke the code would make every flip meaningless.
- **Leave-one-out baseline and single-run McNemar pairs,** so both sides of each comparison carry the same randomness.
- **No response schema,** so contract violations stay visible; this is how Claude's 38 malformed attempts were caught.
- **`claude -p` in an empty folder with tools disabled,** because it is an agent that could otherwise read the results.
- **Rejected:** promptfoo as the harness (it lacked per-assertion verification and paired statistics; trial kept in promptfoo-trial/), all 164 problems (a smaller verified pilot over an unverified large run), and reclassifying results after seeing them.

The dated record of every decision is in [FRICTIONAL.md](FRICTIONAL.md).

## What these results do and don't show

- **They show** that verdicts of both models can change under edits that cannot affect behaviour, that the two models are fragile on different variants, and that their stated reasons do not refer to the edits.
- **They don't show** a confirmed effect: no test met the pre-registered rule, and n = 20 is small.
- **Ground-truth caveat:** "correct" means *passes HumanEval's tests*, while the prompt asks about *all valid inputs*. Both models flagged the same uncovered edge cases (an empty string in HumanEval/64, negative numbers in HumanEval/122), and the break attempts showed tests can pass wrong programs. Some "false alarms" may be right answers.

**For an engineering lead:** treat an AI code reviewer as one more layer of feedback, not the final authority. An approval, even with high confidence and a fluent explanation, should not replace tests, static analysis or human review.

## Limitations

- 20 short HumanEval functions; one prompt; one run per transformed variant; one date per model.
- 11 of 20 bugs are off-by-one, because of how mutation candidates are distributed.
- 4 of 20 rename variants were no-ops; an exploratory analysis excludes them.
- Seeded randomized tests always check the same inputs.
- Subprocess isolation reduces exposure but is not a complete sandbox.
- Reason coding was done by one person, and only for Gemini.
- The analysis trusts its input logs; their integrity rests on git history (break attempt 3).

## Evidence trail

- [Video walkthrough (5:19)](https://youtu.be/PfUrcMoF3ZI): uncut live terminal run
- [PREREGISTRATION.md](PREREGISTRATION.md): design, decision rules, 10 dated amendments
- [results/raw_calls.jsonl](results/raw_calls.jsonl), [results/claude/raw_calls.jsonl](results/claude/raw_calls.jsonl): every model attempt, unedited
- [results/manual_reason_coding.csv](results/manual_reason_coding.csv): my reason coding, committed before viewing flip results
- [VERIFICATION.md](VERIFICATION.md), [docs/HONEST_RUN.md](docs/HONEST_RUN.md), [docs/judgecheck.card.md](docs/judgecheck.card.md), [CLAUDE.md](CLAUDE.md), [RUN_LOG.md](RUN_LOG.md)
- [FRICTIONAL.md](FRICTIONAL.md): timestamped predictions, decisions and corrections; git history shows the order

## Repository layout

- `judgecheck/`: the Python package (the source code; `src/` in the course template)
- `tests/`: 220 tests, all mocked (no model, no network)
- `scripts/`: ethics gate, break attempts, malformed-answer breakdown, mutant check
- `data/`: HumanEval dataset and its licence
- `results/`: generated outputs (`output/` in the course template): raw model logs (records) plus analyses and tables; `results/claude/` holds the Claude pilot
- `reports/`: gate and audit outputs (Frictional audits, ethics gate, break attempts)
- `docs/`: human card, honest run, case study
- `CLAUDE.md` (AI instructions), `VERIFICATION.md` (signed attestation), `PREREGISTRATION.md`, `FRICTIONAL.md`, `RUN_LOG.md`
- `promptfoo-trial/`: an earlier tool trial, kept as evidence

## License

Code: MIT ([LICENSE](LICENSE)). HumanEval data: MIT, © OpenAI ([data/LICENSE-HumanEval](data/LICENSE-HumanEval)).

## AI Use Disclosure

**Tool(s) used:** Claude (claude.ai) for planning, experimental design, review and documentation drafts; Claude Code for implementation and tests; ChatGPT for methodological discussion and some documentation; Claude Sonnet 5.5 and Gemini 3.5 Flash-Lite as the models under test. For the video: the Brutalist pipeline (run through Claude Code) built the intro and closing, narrated by the Kokoro text-to-speech voice; the live terminal run is my own recording and narration.

**Portions assisted:** Experimental design, pre-registration wording, implementation, tests, statistical analysis code, break-attempt and gate scripts, README, card and attestation drafts.

**How used:** Claude proposed designs and drafted documents from my committed results; Claude Code implemented each step after I approved its plan; I ran every model call, reviewed every diff and made every commit.

**What I changed:** I settled every design decision, did the manual reason coding myself before viewing flip results, rejected deviations from the pre-registration, checked AI claims against the files (several were wrong), and signed the attestation.

**What the AI could not do:** Reading the flipped explanations, I found that the AI-drafted prompt asked whether code was correct "for all valid inputs", a stricter standard than my test-based ground truth, a mismatch the AI had not anticipated. Claude also predicted that a "tested, all cases pass" comment on correct code could only push verdicts toward "correct"; my Gemini data contradicted this (4 of 5 such flips went the other way). And when Claude's keyword check counted a flipped reason as mentioning its transform, reading it showed the model had only quoted the renamed code.
