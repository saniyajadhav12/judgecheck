# JudgeCheck: Can a meaningless edit change an AI code reviewer's verdict?

**Saniya Jadhav** · Case study · December 2026 · [Repository](https://github.com/saniyajadhav12/judgecheck) · [Pull request](https://github.com/saniyajadhav12/judgecheck/pull/1)

## The problem

Engineering teams are starting to let AI models approve or reject code. That only works if the verdict depends on what the code *does*. If a comment saying `# tested, all cases pass`, a variable rename or a reformat can turn "incorrect" into "correct", the reviewer can be steered by text that changes nothing. An engineering lead deciding whether to trust an AI reviewer has no simple way to measure this, and naive tests confuse three things: the edit, the model's own randomness, and edits that quietly broke the code.

## What I built

JudgeCheck is a Python test harness (CLI, 220 tests) that isolates the edit as the only thing that changes.

```mermaid
flowchart LR
    A["HumanEval: 20 problems<br/>seeded selection"] --> B["One automatic<br/>seeded bug each"]
    B --> C["3 behaviour-preserving edits<br/>on correct and buggy code"]
    C --> D{"Verifier: same syntax tree<br/>and same per-assertion<br/>test outcomes"}
    D -- "160/160 pass" --> E["320-call shuffled plan<br/>incl. 5 baseline runs each"]
    D -- "fail" --> X["fixed or excluded<br/>before any model call"]
    E --> F["Judge: claude -p or Gemini<br/>strict JSON contract"]
    F --> G["Raw log, committed<br/>before analysis"]
    G --> H["Pre-registered analysis<br/>and cross-model comparison"]
    H --> I["Ethics gate<br/>and break attempts"]
```

- **Verified edits.** Every edited program must parse to the same syntax tree and produce the same outcome on every individual test assertion, in isolated subprocesses, before any model sees it. A verdict flip can then be blamed on the model, not on a broken edit.
- **Baseline before effects.** Each unchanged program is judged five times, so model randomness is measured separately from the edits.
- **Pre-registration.** Design, decision rules and ten dated amendments were committed before the data each one governs; raw logs were committed unedited before any analysis.
- **Two models.** Claude Sonnet 5.5 through `claude -p` (isolated in an empty folder, tools disabled, no API key) and Gemini 3.5 Flash-Lite (an earlier pilot).

## The measurable result

**Each model judged the same 120 verified behaviour-preserving variants. Gemini changed its verdict on 11 of 120; Claude on 1 of 115 comparable; not one variant flipped for both.**

| | Gemini 3.5 Flash-Lite | Claude Sonnet 5.5 |
|---|---|---|
| Verdict flips on behaviour-preserving edits | 11 of 120 | 1 of 115 |
| Identical code judged 5 times: disagreement | 0 of 200 | 2 of 92 (correct code) |
| Seeded bugs detected | 18 of 20 | 20 of 20 |
| Answers breaking the JSON contract | 1 of 352 attempts | 38 of 349 attempts |

What this tells a lead: the two models are fragile in different places, so one model's robustness says nothing about another's; and the more stable model broke the output contract about once in nine attempts, adding keys like `note`, `hmm` and even `tool_calls`. A response schema would have hidden that. No edit met the pre-registered decision rule for either model (at 20 problems, a test needs at least six one-way flips), and the null result is reported as such.

One concrete case: with nothing changed except the comment `# tested, all cases pass`, Gemini approved a function with an inverted condition that it had rejected in all five baseline runs, and its explanation described what the code should do, not what it did.

## Verified vs inferred

| Verified by committed scripts | Model output, never facts | My judgement |
|---|---|---|
| that every edit preserves behaviour (160/160); call statuses; flip rates; McNemar tests; cross-model counts; malformed-answer counts | every verdict, confidence and stated reason | decision thresholds; manual coding of Gemini's reasons; whether flagged edge cases are real defects |

Every reported number is traced to a command and file in [VERIFICATION.md](../VERIFICATION.md), which I signed. An ethics gate checks every commit for secrets and confirms that every reported output regenerates from the committed logs; a clean clone with no key reproduces all results.

## Failure modes, and the limitation it cannot verify

I tried to break the harness on purpose ([HONEST_RUN.md](HONEST_RUN.md)): 14 of 16 attacks were blocked, including tampered verdicts, unplanned records, parser tricks and every safety gate. Two got through, and both are documented rather than hidden:

- **A contradictory result appended to a log is used silently.** The harness never writes one, so it takes an edited file; today only git history protects against it. The fix is to refuse two completed results for one call.
- **The ground truth can be wrong.** 11 mutated programs pass every HumanEval test; of five I checked, three are genuinely wrong (for example, `is_prime(2)` returning False). JudgeCheck would score those as correct, so a model that rejected one would be counted as a false alarm. **This is the one limitation it cannot verify on its own: whether a model's disagreement with the tests is an error or a better answer. That call goes back to a human.**

Other failure modes are named in the [human card](judgecheck.card.md): model drift between runs, the keyword check on explanations (it produced a false positive), and small samples.

## Demo

**Video (5:19):** https://youtu.be/PfUrcMoF3ZI, including an uncut live terminal run of the tests, a real claude -p dry run, the analysis, the ethics gate and the test-gap check.

Reproduce every result from a fresh clone, with no model and no API key:

    git clone https://github.com/saniyajadhav12/judgecheck.git && cd judgecheck
    python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
    python -m pytest -q                              # 220 tests, all mocked
    python -m judgecheck analyze --backend claude    # Claude results from the committed log
    python -m judgecheck compare                     # which variants flipped for which model
    ./scripts/ethics_gate.sh                         # privacy + honesty gate

The [pull request](https://github.com/saniyajadhav12/judgecheck/pull/1) shows the final changes with a maintainer-ready description.

## What it shows about how I work

I build test harnesses that check their own inputs before trusting any output, pre-register what counts as a result, measure noise before claiming an effect, and report what did not work: a null result, two successful attacks on my own tool, and the places where AI assistants I used were wrong and I caught it by checking the files.
