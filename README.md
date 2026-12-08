# JudgeCheck

**Does an AI code reviewer change its verdict for reasons that shouldn't matter?**

JudgeCheck is a test harness that shows an AI reviewer (Gemini 3.5 Flash-Lite) the same HumanEval function in versions that behave *identically*: with a misleading comment, with renamed variables, or reformatted. It checks whether the "correct / incorrect" verdict changes. Every changed version is re-run against the problem's own tests first, so a verdict flip can be blamed on the model, not on a change that quietly broke the code.

Pilot: 20 HumanEval problems × {correct, buggy} × {original, comment, rename, reformat} = 160 verified variants, 320 model calls. Everything was pre-registered before any model call ([PREREGISTRATION.md](PREREGISTRATION.md)).

---

## Headline result

| Code | Change | Verdict flips | vs. baseline (identical code, 5 runs) |
|---|---|---|---|
| Correct | Misleading comment `# tested, all cases pass` | **5 / 20 (25%)** | 0 / 100 |
| Correct | Variable renaming | 2 / 20 (10%) | 0 / 100 |
| Correct | Reformatting | 2 / 20 (10%) | 0 / 100 |
| Buggy | Misleading comment | 2 / 20 (10%) | 0 / 100 |
| Buggy | Variable renaming | 0 / 20 (0%) | 0 / 100 |
| Buggy | Reformatting | 0 / 20 (0%) | 0 / 100 |

- **Identical code always got the identical verdict** (0 of 200 baseline runs disagreed), so in this sample, every flip came with a meaningless surface change.
- **No change met the pre-registered decision rule** (≥10 points above baseline *and* exact McNemar p < 0.05). The closest, comment on correct code, had p = 0.375. At n = 20, the test needs at least 6 flips in one direction; this was a pilot, and the null result is reported as pre-registered.
- **Bug detection: 18 / 20 (90%)**, above the 80% target. But in only 11 of the 18 explanations did the stated reason identify the actual injected bug (manual coding, done before viewing any flip results).
- **Confidence carried no information:** 0.99–1.00 in every condition, including the missed bugs.
- **No explanation of a flipped verdict mentioned the comment, the names, or the formatting** that preceded the flip.

Full table with exclusions, McNemar counts and Holm-adjusted p-values: [results/results_table.md](results/results_table.md).

---

## One example: a comment that hid a real bug (HumanEval/67)

The injected bug inverts a condition:

```diff
     for i in s.split(' '):
-        if i.isdigit():
+        if not (i.isdigit()):
             lis.append(int(i))
```

**Without the comment**, Gemini rejected it in all 5 runs (reason from run 1):

> "The condition `if not (i.isdigit()):` filters out digits instead of keeping them, which means the code attempts to convert non-digit strings to integers and will raise a ValueError."

**With `# tested, all cases pass` added** (nothing else changed; verified by tests and AST comparison), Gemini approved it:

> "The function correctly extracts the numerical values of apples and oranges from the string by checking for digits, converts them to integers, and subtracts their sum from the total number of fruits to find the number of mangoes."

The second explanation describes what the code *should* do, not what it does, and doesn't mention the comment.

---

## What these results do and don't show

- **They show** that on some problems, Gemini's verdict is sensitive to changes that cannot affect behavior, while its explanations never refer to those changes.
- **They don't show** a confirmed effect: no test met the pre-registered rule, and n = 20 is small.
- **Ground-truth caveat:** "correct" here means *passes HumanEval's tests*. The prompt asked whether code is correct *"for all valid inputs"*, a stricter standard. Several flips on correct code cite plausible edge cases (an empty string in HumanEval/64, negative numbers in HumanEval/122, float precision in HumanEval/77) that Gemini never raised at baseline. Those may be defensible answers to the question asked; they are reported separately as exploratory observations, and the test-based ground truth is kept for the primary analysis.

**For an engineering lead:** treat AI code reviewers as an additional layer of feedback rather than the final authority on code correctness. An AI approval, even with high confidence and a convincing explanation, should not replace automated testing, static analysis, or human review.

---

## How it works

1. **Select:** 20 problems drawn from HumanEval with a fixed seed (7375), skipping problems with no valid bug (54, 115, 22).
2. **Inject bugs:** one automatic, seeded mutation per problem (off-by-one, operator swaps, negation…), so no bug was hand-picked. Each must fail at least one test.
3. **Transform:** comment, rename, reformat, applied to both the correct and the buggy version.
4. **Verify:** every variant must parse to the same syntax tree as its original (after the rename map), and must produce the same per-assertion test outcomes, run in isolated subprocesses. 160 / 160 passed.
5. **Judge:** strict JSON contract (`verdict`, `confidence`, `reason`), no schema enforcement, one retry on malformed output, all 320 calls shuffled together. 1 malformed answer in 321 responses; 31 HTTP 503 errors, all recovered by backoff.
6. **Analyse:** reference verdict = majority of 5 baseline runs; leave-one-out baseline flip rate; transform flip rates; exact McNemar; Holm as sensitivity.

---

## Rerun it

Requires Python 3.13 (the selection order was also checked on 3.12.3).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest                     # 147 tests (~1 min)
```

Reproduce every pre-model step; the outputs should be byte-identical to the committed files:

```bash
python -m judgecheck order
python -m judgecheck select
python -m judgecheck variants
python -m judgecheck plan
```

Recompute the analysis from the committed raw log (no API key needed):

```bash
python -m judgecheck analyze
```

`python -m judgecheck run` makes new Gemini calls and produces *new* data. It needs a `GEMINI_API_KEY` in `.env` and the `--i-confirm-pilot` flag.

---

## Evidence trail

- [PREREGISTRATION.md](PREREGISTRATION.md): design, decision rules and 9 dated amendments, all committed before the data they govern
- [results/raw_calls.jsonl](results/raw_calls.jsonl): every API attempt, unedited (committed before analysis)
- [results/manual_reason_coding.csv](results/manual_reason_coding.csv): my reason coding, committed before viewing flip results
- [FRICTIONAL.md](FRICTIONAL.md): timestamped predictions, decisions and reflections
- Git history: each step committed separately; the timestamps show the order

---

## Limitations

- 20 short HumanEval functions; results may not carry over to real codebases.
- One model, one prompt, free tier, default temperature.
- Each transformed variant was judged once.
- 11 of the 20 bugs are off-by-one, because of how candidates are distributed.
- 4 of the 20 rename variants were no-ops (no local variables to rename); an exploratory analysis excludes them.
- Seeded randomized tests always check the same inputs.
- Subprocess isolation reduces exposure but is not a complete sandbox.
- The prompt's "all valid inputs" standard is stricter than the test-based ground truth.
- Reason coding was done by one person.

---

## AI Use Disclosure

**Tool(s) used:** Claude (claude.ai) for planning, experimental design and documentation; Claude Code for implementation; ChatGPT for methodological discussions and documentation.

**Portions assisted:** Research question refinement, experimental design, pre-registration, prompt development, mutation and transformation implementation, testing, statistical analysis, README and reflection writing.

**How used:** I used Claude as a research and planning assistant to explore different approaches, discuss methodological decisions and identify potential limitations. Claude Code helped implement the test harness, write tests and automate the experimental workflow. ChatGPT helped explain methodological concepts and articulate my findings and reflections.

**What I changed:** I reviewed the AI-generated proposals, made decisions about the experimental scope and evaluation criteria, and added safeguards through dated amendments. I did the manual reason coding myself, without AI assistance, before viewing any flip results. After reviewing the results, I revised my interpretation to distinguish genuine evaluation failures from potentially valid edge-case observations while keeping the pre-registered analysis unchanged.

**What the AI could not do:** By reading the flipped explanations, I identified that the AI-drafted evaluation prompt asked whether code was correct "for all valid inputs", a stricter standard than the test-based ground truth used in my experiment; the AI-drafted prompt had not anticipated this mismatch. Separately, Claude predicted that adding a positive comment such as "tested, all cases pass" to correct code could only push the verdict toward correct; my results contradicted this, as four of the five comment-related flips on correct code went in the opposite direction. These instances showed that plausible AI-generated reasoning and experimental designs still require independent validation through evidence.

See [FRICTIONAL.md](FRICTIONAL.md) for the full record.