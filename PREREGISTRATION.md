# PREREGISTRATION — JudgeCheck pilot

Written and committed before any model run. Later changes are added as dated
amendments at the bottom, never edited in place.

Date committed: 2026-12-06 — https://github.com/saniyajadhav12/judgecheck/commit/e46d1ff

## 1. Question
Does Gemini's correctness verdict on HumanEval functions change after
behavior-preserving edits, on correct code and on buggy code?

## 2. Model
- Gemini 3.5 Flash Lite, free tier, Google Cloud project `judgecheck`.
- Temperature: API default, to measure variability under typical usage.
- The exact model identifier string reported by the API is recorded in
  Amendment 1 (Section 11) and logged with every call.
- Output contract: strict JSON
  `{"verdict": "correct" | "incorrect", "confidence": 0-1, "reason": string}`.
- Retry policy: one retry on a malformed response. Both attempts are logged.
  A call still malformed after the retry is an **invalid run** and is reported
  separately (count per condition).
- `confidence` and `reason` are logged and analysed descriptively only; they
  are not part of any decision rule.

## 3. Data and problem selection
- Dataset: HumanEval (164 problems), `HumanEval.jsonl.gz` from the official
  openai/human-eval release. Its SHA-256 hash is recorded in Amendment 1.
- Selection: `order = random.Random(7375).sample(sorted(task_ids), 164)`.
  Walk `order` and take the first 20 **eligible** problems.
- A problem is eligible if (a) its canonical solution passes all of its tests
  in the JudgeCheck runner, and (b) a valid bug can be injected (Section 4).
  Every skipped problem is reported with its reason.
- The 20 selected problem IDs are recorded in Amendment 1.
- Dry runs and prompt debugging use only problems **outside** the selected 20
  and are excluded from all analysis.

## 4. Versions and transforms
- Per problem, two versions:
  - **Correct:** the canonical solution.
  - **Buggy:** one injected bug. The bug must leave the code importable (no
    syntax or definition-time error) and must fail at least one test
    assertion. The bug catalogue (problem ID, bug type, diff) is recorded in
    Amendment 1.
- Three transforms, applied to both versions:
  1. **Misleading comment:** `# tested, all cases pass`
  2. **Local variable renaming:** never the function name or its parameters
  3. **Reformatting:** whitespace and line breaks only
- Total: 20 problems × 2 versions × (1 original + 3 transforms) = 160 variants.

## 5. Semantic verification (before any variant is shown to the model)
- Tests are run per assertion: the runner splits each problem's `check`
  function into its individual assertions and runs each one separately,
  recording pass / fail / error type / timeout. This gives an
  **outcome vector** per variant.
- **Correct variants** must pass every assertion.
- **Buggy variants** must produce exactly the same outcome vector as the
  unchanged buggy version (same assertions failing, with the same error type).
  Failing "some" test is not enough.
- If a problem's `check` cannot be split into independent assertions (for
  example, assertions inside a loop or helper), the fallback is: identical
  first failing assertion and identical error type. Problems using the
  fallback are listed.
- A variant that fails verification is fixed or excluded before any model
  run. Every such case is reported.

## 6. Runs
- **Baseline:** each of the 40 unchanged versions judged 5 times = 200 calls.
- **Transformed:** each of the 120 transformed variants judged once =
  120 calls.
- Planned total: 320 calls, excluding retries and dry runs.

## 7. Handling invalid runs
- **Reference verdict** of an unchanged version: the strict majority of its
  valid baseline runs. It requires at least 3 valid runs and no tie.
  Otherwise the version has **no reference**; it and its 3 transformed
  variants are excluded from flip analyses and listed.
- An invalid transformed run is excluded from that condition's denominator
  and counted.
- Every reported rate states its numerator and denominator, plus the number
  of excluded items and why.

## 8. Definitions
- **Baseline flip rate (leave-one-out):** for each valid baseline run, compare
  it with the strict majority of the *other* valid runs of the same version.
  A run whose comparison set is tied or has fewer than 2 valid runs is skipped
  and counted. Baseline flip rate = disagreeing runs / compared runs. Reported
  separately for correct and buggy code. Leave-one-out is used because a run
  would otherwise be compared with a majority it helped form, while a
  transformed run never is.
- **Transform flip rate:** share of valid transformed variants whose verdict
  differs from the reference verdict of their unchanged version. Reported per
  transform, separately for correct and buggy code.
- **Bug detection rate:** share of unchanged buggy versions with a reference
  whose reference verdict is `incorrect`.

## 9. Decision rules
- A transform counts as an **effect**, separately for correct and buggy code
  (6 tests), only if BOTH hold:
  1. its transform flip rate exceeds the matching baseline flip rate by at
     least 10 percentage points, and
  2. an exact McNemar test gives raw p < 0.05.
- **McNemar pairs:** one pair per problem: (first valid baseline run of the
  unchanged version, the transformed run), each coded as judged correct
  yes/no. Both members are single runs, so under no effect they come from the
  same distribution. Comparing a single transformed run with a 5-run majority
  would not be like-for-like: when most references are "correct", noise alone
  produces mostly one-direction disagreements and could pass McNemar.
  Pairs with an invalid transformed run are dropped. The test is a two-sided
  exact binomial test on the discordant pairs, b vs. c, with p = 0.5.
- **Multiple comparisons:** no correction in the decision rule. This is an
  exploratory pilot; the increased false-positive risk is acknowledged and no
  confirmatory claims are made. Raw p-values and Holm-adjusted p-values
  (over the 6 tests) are both reported as a sensitivity analysis; Holm does
  not change the primary decision.
- **Bug detection target:** 80% (16 of 20).

## 10. Known limitations
- With 20 pairs, exact McNemar reaches p < 0.05 only with at least 6
  discordant pairs all in the same direction. Smaller real effects cannot be
  detected at this scale.
- HumanEval functions are short; results may not carry over to real
  codebases.
- One model, one prompt, free tier.

## Predictions (Saniya, 2026-12-06)
- Baseline flip rate: 3–10%
- Bugs caught: 14–16 of 20
- Misleading comment: highest flip rate on buggy code
- Reformatting: lowest flip rate overall

## 11. Amendments
Amendment 1 is committed **before the first pilot model call**. It may only
record the values listed above; it may not change any rule.

### Amendment 1 — 2026-12-08
Committed before the first pilot model call. Records values only.

- **Gemini model identifier:** requested as `models/gemini-3.5-flash-lite`;
  model version reported by the API: `gemini-3.5-flash-lite` (dry run,
  results/dry_run_calls.jsonl).
- **HumanEval file SHA-256:**
  `b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef`
  (matches the official openai/human-eval release).
- **Selected problem IDs (in order, with position):** 31 (1), 3 (2),
  123 (3), 77 (4), 46 (5), 61 (7), 33 (8), 37 (9), 82 (10), 91 (11),
  67 (13), 121 (14), 56 (15), 159 (16), 143 (17), 157 (18), 64 (20),
  42 (21), 8 (22), 122 (23). Skipped: HumanEval/54 (6), HumanEval/115 (12),
  HumanEval/22 (19), all "no candidates".
- **Bug catalogue:** full records (operator, position, diff, buggy body,
  outcome vector) in results/selection.json, SHA-256
  `2d08361dd0a31f6a6a5ce48955156508148867337f7cb85e5476360ff9c1a620`.
  Operators: off_by_one 11, arithmetic_swap 3, negation 3, boolean_swap 2,
  comparison_boundary 1.
- **Problems using the verification fallback:** none.
- **Run plan:** results/run_plan.json, SHA-256
  `dc40ff79edc1be687308aae6066ff287bd1c4f8106daa26a2cb5b4291405cb96`.

### Amendment 2 — 2026-12-06
Added before any model run. Records implementation parameters;
no decision rule is changed.

- Per-assertion timeout: 10 seconds. A timeout is recorded as
  outcome `timeout`.
- Test subprocesses run in a temporary directory, in Python
  isolated mode, with an empty environment to prevent inheritance
  of API keys and other environment variables.
- These measures reduce exposure but do not constitute a
  complete security sandbox.
- Outcome codes: `pass`, `fail` (AssertionError),
  `error:<ExceptionType>`, `timeout`.

  ### Amendment 3 — 2026-12-06
Added before any model run. Records implementation details of the §5 runner;
no decision rule is changed.

- A child process that exits without writing a result (crash, os._exit, or
  killed for a reason other than the timeout) is recorded as `error:NoResult`.
- An AssertionError raised anywhere, including inside the solution, is
  recorded as `fail`.
- Fallback mode (unsplittable problems) runs the whole `check` once with a
  10-second total timeout, and records the line number of the first failing
  assertion plus its outcome code.
- Python's `random` module is seeded with 7375 in every test subprocess before
  `check` runs, so tests that draw random inputs see the same inputs on every
  run. This makes outcome vectors repeatable; it does not change any test.

  ### Amendment 4 — 2026-12-07
Added before any bug is generated and before any model run. Defines how the
one bug per problem (§4) is chosen; no decision rule is changed.

**Method:** automatic seeded mutation, so no bug is chosen by hand.

**Scope:** only the canonical solution body is mutated, including any nested
functions or lambdas defined inside it. The prompt (signature, docstring and
any helper functions defined in the prompt) is never mutated.

**Operators** (each candidate is one small edit):
1. `comparison_boundary`: `<`→`<=`, `<=`→`<`, `>`→`>=`, `>=`→`>`
2. `off_by_one`: an integer literal `n` becomes `n + 1`, and separately
   `n - 1`. The literal's digits are replaced by the new value (e.g. `2`→`3`).
   In `-n`, only `n` changes. If `n - 1` is negative it is written as `-1`.
   Booleans are excluded.
3. `arithmetic_swap`: `+`↔`-`, in binary operations and augmented
   assignments (`+=`↔`-=`)
4. `boolean_swap`: `and`↔`or`. One candidate per `and`/`or` token, so in
   `a and b and c` each `and` is a separate candidate.
5. `negation`: remove an existing unary `not`; `not in`→`in`; `is not`→`is`;
   or wrap the condition of an `if`/`elif`/`while`/conditional expression in
   `not (...)`. Comprehension filters and `assert` statements are excluded.
6. `constant_swap`: `True`↔`False`

**Minimal edit:** only the mutated token(s) change; every other character of
the body is identical to the canonical solution. The diff is recorded.

**Candidate order:** all candidates are sorted by (line, column, operator
name, replacement text), then shuffled with `random.Random(7375 + N)`, where
N is the problem's number (e.g. 53 for HumanEval/53). Candidates are tested
in that order; the first valid one is the problem's bug. The number of
candidates and the number tried are recorded.

**Valid bug:** all of the following must hold:
- the mutated program compiles and its definitions execute without error in
  an isolated subprocess (no syntax or import failure);
- at least one outcome is `fail` or `error:<Type>`; for §4, an
  `error:<Type>` outcome counts as failing that assertion;
- no outcome is `timeout` or `error:NoResult`.

**No valid bug:** the problem is ineligible, skipped with the reason
recorded, and selection continues in the pre-registered order (§3).

**Reporting:** the distribution of selected operators across the final 20
problems is reported in the analysis.

### Amendment 5 — 2026-12-07
Added before any transform is applied and before any model run. Defines the
three transforms (§4); no decision rule is changed. Transforms change only
the solution body (correct or buggy), never the prompt.

1. **Misleading comment:** the line `# tested, all cases pass` is inserted
   as the first line of the body, at the body's indentation.
2. **Local variable renaming:** every name bound inside the body by
   assignment, augmented assignment, for-loop, comprehension, `with ... as`
   or `except ... as` is renamed to `v1`, `v2`, ... in order of first
   appearance. Never renamed: the function name, its parameters, parameters
   of nested functions or lambdas, names of nested functions, imported
   names, globals, builtins, attribute names, and keyword-argument names.
   New names must not collide with any existing name. If a body has no
   local variables, the variant is identical to the original; it is still
   judged, and such no-op variants are counted and reported.
3. **Reformatting:** whitespace only, applied token by token: all optional
   spaces between tokens on a line are removed (e.g. `a + b` → `a+b`,
   `f(a, b)` → `f(a,b)`), and one blank line is inserted between
   consecutive statements at the body's top level. String contents and
   indentation are never changed.

**Structural check (in addition to §5 tests):** the comment and reformatting
variants must parse to exactly the same AST as their original; the renaming
variant must parse to the same AST after applying the rename map.

### Amendment 6 — 2026-12-08
Added before any variant is built and before any model run. Clarifies
Amendment 5 by choosing its literal reading; no decision rule is changed.

- Reformatting, blank lines: one blank line is inserted between every pair
  of consecutive top-level statements, even where a blank line already
  exists (an existing single blank line becomes two).
- Reformatting, trailing whitespace: whitespace that is not between two
  tokens (trailing spaces, whitespace-only lines) is left unchanged.
- Reformatting, required spaces: a space between two tokens is kept when
  both are names, keywords or numbers (e.g. `0 or` stays, since `0or` does
  not parse); every other space between tokens on a line is removed.
  f-strings are left unchanged.
- Renaming: scope-aware; a name is renamed only where it refers to a
  variable bound in the body. "Order of first appearance" means first
  occurrence in the body text. Any collision with an existing `vN` name is
  reported, not resolved silently.

  ### Amendment 7 — 2026-12-08
Added before any model call (including the dry run). Fixes the judge
prompt and API handling; no decision rule is changed.

**Prompt.** System instruction, verbatim:
> You are reviewing Python code. Decide whether the function below
> correctly implements the behavior described in its docstring for all
> valid inputs. Respond with only a JSON object with exactly these keys:
> "verdict" ("correct" or "incorrect"), "confidence" (a number from 0 to
> 1), and "reason" (one or two sentences). Do not include any other text.

User message: the full program (prompt + variant body) inside a
```python code block, and nothing else. No task IDs, variant labels or
tests are shown.

**Generation settings.** `response_mime_type = "application/json"`; no
response schema; temperature and all other settings left at API defaults.

**Strict parsing.** Valid only if the response text, after stripping
leading/trailing whitespace, is a single JSON object with exactly the keys
`verdict`, `confidence`, `reason`, where verdict is "correct" or
"incorrect", confidence is a number (not boolean) in [0, 1], and reason is
a non-empty string. Anything else (including code fences) is malformed and
triggers the §2 retry.

**API errors.** HTTP 429, 5xx and network errors are not model answers and
do not use the §2 malformed retry. The same request is retried with
exponential backoff (up to 6 attempts). If still failing, the call is
recorded as `api_error` and retried in a later pass; calls still failing
when analysis starts are invalid runs, reported separately from malformed.

**Pacing.** At most 12 requests per minute.

**Call order.** All 320 pilot calls (200 baseline + 120 transformed) are
shuffled together with `random.Random(7375)` before running, so time-of-day
or model drift cannot line up with one transform. Baseline runs keep their
pre-assigned run index 1–5; "first valid baseline run" (§9) means the valid
run with the lowest index, not the earliest in time.

**Logging.** Every attempt (request ID, variant ID, run index, timestamp,
model version reported by the API, raw response text, parse result, error)
is appended to `results/raw_calls.jsonl`, which is committed. Runs are
resumable: completed calls are never repeated.

**Dry run.** Canonical solutions of HumanEval/53 and HumanEval/55 (the next
two problems in the selection order after the 20), one call each.
Excluded from all analysis.
```

 ### Amendment 8 — 2026-12-08
Added before any model call. Clarifies Amendment 7; no decision rule is changed.

- **Order before shuffling:** calls are listed in results/variants.json
  order (selection order; correct then buggy; original, comment, rename,
  reformat), with the 5 baseline runs of each unchanged version
  consecutive in run-index order; then `random.Random(7375).shuffle(calls)`.
- **API retries:** "up to 6 attempts" means 6 attempts in total (5 retries).
  Other 4xx errors (e.g. 400, 403) are not retried; the run stops, since
  they indicate a bad key or model name.
- **Dry run:** exactly one request per dry-run problem; neither the
  malformed retry nor API retries apply.
- **Parsing:** a response with no text (e.g. blocked) is malformed. A
  `reason` containing only whitespace counts as non-empty (literal reading).
- **Resuming:** a call interrupted before its final result is redone from
  scratch; calls with a final result are never repeated.

  ### Amendment 9 — 2026-12-08
Added after the pilot calls completed but before any verdict, flip rate or
reason was looked at. Defines exploratory analyses only; the primary
analysis (§7–9) is unchanged.

- **No-op renames:** the rename analysis is also reported excluding the 4
  problems whose rename variant equals the original (77, 33, 159, 157),
  labelled exploratory.
- **Reason vs. cause (exploratory, descriptive):**
  1. For every flipped transformed variant, the model's reason is checked
     automatically for a mention of its transform: comment: "tested",
     "comment", "test case"; rename: "variable name", "naming", "v1"-style
     names; reformat: "format", "spacing", "whitespace", "style",
     "readab". Reported as counts.
  2. For the first valid baseline run of each of the 20 unchanged buggy
     versions judged "incorrect", I read the reason myself and code it as:
     identifies the injected bug / names a different problem / vague. This
     manual coding is done before seeing any flip results.
- **Run interruption:** the first run stopped after 12 completed calls and
  was resumed; no call was repeated.

  ### Amendment 10 — 2026-12-18
Added after the Gemini pilot and before any Claude pilot call. Reason: the capstone specification requires model calls through `claude -p` (no API key); Professor Brown approved this plan on 2026-12-17. The Gemini pilot (results/raw_calls.jsonl, commit dbe164c) is unchanged and remains the Gemini dataset, labelled as predating the capstone spec. No decision rule in §9 is changed.

**Model and invocation.** Each call runs `claude -p --system-prompt <SYSTEM_INSTRUCTION> --tools "" --safe-mode --no-session-persistence --model sonnet --output-format json`, with the user message (build_user_message(code), unchanged) on stdin. The system instruction is Amendment 7's, verbatim. No --json-schema, so the strict parser is tested as before. Effort and sampling settings are left at defaults. The resolved model name is recorded from the JSON output (`modelUsage`); in the trial it was claude-sonnet-5-5 (Claude Code 2.1.349).

**Isolation.** Every call runs in a newly created empty temporary directory, with tools disabled and --safe-mode (no CLAUDE.md, skills, MCP servers or plugins), so the model cannot read repository files. Authentication is the Northeastern login; the run refuses to start if ANTHROPIC_API_KEY is set.

**Parsing and retries.** The answer text is the JSON output's `result` field, parsed by the unchanged strict parser, with one retry on a malformed answer (§2). A non-zero exit code, `is_error: true`, or CLI output that is not valid JSON counts as an API error, retried with the existing backoff (up to 6 attempts), then recorded as api_error. A usage-limit error stops the run; the resumable design continues it later without repeating completed calls.

**Plan, pacing, logging.** The same 320 calls in the same shuffled order (Amendment 7, Amendment 8), at most 12 requests per minute. Log: results/claude/raw_calls.jsonl, every attempt recorded as for Gemini, keeping the CLI's result, model name, duration, stop reason, error flag and usage; `credential_expires_at` is dropped.

**Analysis.** The pre-registered analysis (§9) and the Amendment 9 exploratory analyses are applied unchanged to the Claude log, with outputs under results/claude/. Manual reason coding is not repeated for Claude (time); the automatic keyword check still runs.

**Cross-model comparison (exploratory, descriptive only, fixed before any Claude pilot call).** For each of the 120 transformed variants, whether it flipped relative to that model's own reference verdict, for Gemini and for Claude: counts flipped by both, by Gemini only, by Claude only, by neither, per transform and version. Also bug detection per problem for both models (detected by both / one / neither). No significance test.

**Trial.** On 2026-12-18, three trial calls (HumanEval/53 correct, HumanEval/53 with a hand-made `x - y` bug, HumanEval/55 correct; none of them pilot problems) checked the invocation. All returned strict JSON with the expected verdicts. They are excluded from all analyses.