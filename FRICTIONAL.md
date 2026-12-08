## 2026-12-06 · 8:30 PM — PREDICTION (written before any JudgeCheck code exists)
- **Build time (code + runs + analysis, excluding paper and video):** 25–35 hours
- **Baseline flip rate (identical code, 5 runs each):** 3–10%
- **Injected bugs caught by Gemini:** 14–16 out of 20
- **I predict the hardest part will be:** Creating 20 realistic bugs and making sure each one tests a specific failure without introducing unrelated issues.
- **One thing I'm unsure about:** Whether Gemini will give consistent judgments across repeated runs and reliably distinguish buggy code from correct code.

## 2026-12-06 · 8:43 PM — Design choice: transforms on correct AND buggy code (Option A)
- **Did:** Chose the 3 transforms (misleading comment, local variable renaming, reformatting) and decided to apply them to both correct and buggy versions.
- **Why these transforms:** They test three different kinds of influence on the judge while keeping behavior unchanged. Avoided dead code and docstring removal because they could give the judge legitimate reasons to change its verdict.
- **Claude's part:** Pointed out that on correct code, "# tested, all cases pass" is true, so it can only push toward "correct". My original design couldn't have shown the comment effect. Offered options A, B, and C.
- **Decision:** Option A. The extra runs are worth it because a balanced design shows both whether harmless changes make Gemini flag correct code and whether they make it miss real bugs.
- **Prediction:** The misleading comment will have the highest flip rate on buggy code; reformatting the lowest overall.
- **Next:** Finalize the pre-registration.

## 2026-12-06 · 8:50 PM — Pre-registration finalized
- **Did:** Fixed five open decisions: API-default temperature, one retry for malformed JSON, random selection with seed 7375, one run per transformed variant (320 planned calls), and no multiple-comparison correction (exploratory pilot).
- **What I raised:** Asked for rules on how invalid verdicts affect denominators and the majority, exactly which pairs McNemar uses, a check that buggy variants keep the *same* failure rather than any failure, recording the model ID, dataset version and problem IDs, and Holm-adjusted p-values as a sensitivity check.
- **Claude's part:** Wrote the file. After I asked exactly which pairs McNemar would compare, Claude proposed two separate fixes. I accepted the leave-one-out approach because a baseline run should not contribute to the majority it is being compared against, as this would underestimate baseline noise. I also accepted pairing a single baseline run with a single transformed run for McNemar because both sides should have the same amount of randomness. Otherwise, normal model variability could be mistaken for a transform effect.
- **Next:** Commit before any code; scaffold with Claude Code.

---

## AI USE DISCLOSURE (draft — updated as the project continues)

**Tool(s) used:** Claude (claude.ai) and ChatGPT for planning, experimental design, methodological discussions, and documentation.

**Portions assisted:** Experimental design, transform selection, pre-registration, statistical methodology, and journal entries.

**How used:** I used AI to explore design alternatives, understand statistical methods, identify potential experimental flaws, and refine documentation.

**What I changed:** I chose to apply all three transforms to both correct and buggy code. I also raised questions about invalid verdicts, McNemar pairing, reproducibility, and preserving the original failure behavior in buggy variants, with ChatGPT's assistance. These questions led to changes in the experimental methodology before implementation.

**What the AI could not do:** Claude initially proposed a McNemar decision rule without identifying the bias introduced by comparing a majority verdict with a single transformed verdict. It only identified and addressed this issue after I raised a question about exactly which outcomes would be paired.

## 2026-12-06 · 8:59 PM — Step 1: project scaffold (Claude Code)
- **Did:** Used Claude Code to scaffold the package: 8 stub modules mapped to PREREGISTRATION sections, CLAUDE.md with standing rules, pinned requirements, README skeleton, placeholder test. Created a virtual environment; placeholder test passes (Python 3.13.1).
- **Expected:** I expected Claude Code to create the basic project structure according to the pre-registration, without implementing any experimental logic yet. I also expected it to follow the rules in CLAUDE.md and ask for approval before making changes.
- **Happened:** Claude Code proposed a plan and waited for approval, as the rules require. It asked whether the HumanEval file should be committed or downloaded.
- **Changes I made to its plan:** (1) Commit a copy of HumanEval under data/ instead of downloading and gitignoring it, so reruns work offline and the SHA-256 matches a file in the repo. (2) Required it to verify that each pinned version exists before writing requirements.txt; it confirmed all four with pip index. Both suggestions came from discussing the plan with Claude in chat. I agreed with the first because keeping the dataset in the repository improves reproducibility, and with the second because verifying dependency versions beforehand avoids unnecessary installation issues later.
- **Checks:** Copied file's SHA-256 matches the original (b796127e…); 164 records. `.venv/` correctly ignored.
- **Still to verify:** The file's hash against the official openai/human-eval release, before Amendment 1.
- **Next:** Step 2: load HumanEval and select the 20 problems.

## 2026-12-06 · 9:18 PM — Correction
- Corrected the times on the repo, Option A, pre-registration, and Step 1 entries to match the commit history (git log). I had originally written estimated times. Entries marked ~ are estimates bounded by commit times.

## 2026-12-06 · 9:30 PM — Step 2: data loader and selection order (Claude Code)
- **Did:** Claude Code implemented the HumanEval loader, file hash, and the pre-registered selection order, plus an `order` CLI command that writes results/selection_order.json. 9 tests pass.
- **Expected:** I expected the loader to read the dataset and generate a reproducible selection order using the pre-registered seed and sampling method.
- **Happened:** The loader and CLI command worked successfully, but Claude Code identified a difference between my implementation prompt and the pre-registration.
- **Changes I made:** My prompt (drafted with Claude in chat) used `len(task_ids)` as the sample size, but §3 says `164`. Claude Code flagged the mismatch. I chose to follow §3 exactly because the pre-registration is the source of truth. Even though both expressions produce the same result for this dataset, following the documented rule makes the implementation easier to audit.
- **Checks:** Text sort confirmed (HumanEval/10 before HumanEval/2); a test fails if the code's expression differs from PREREGISTRATION.md. Claude (chat) independently recomputed the first 25 IDs on Python 3.12.3; they match my run on 3.13.1. First IDs: 31, 3, 123, 77, 46.
- **Not done yet:** Final 20 problems. Eligibility needs the semantic runner and bug injection.
- **Next:** Step 3: per-assertion semantic runner.

## 2026-12-06 · 10:30 PM — Step 3: per-assertion semantic runner (Claude Code)
- **Did**: Claude Code built the semantic runner: splits each check() into single assertions, runs each in an isolated subprocess (empty environment, temp dir, 10 s timeout), and records pass / fail / error:<Type> / timeout / error:NoResult. 24 tests pass; all 164 canonical solutions pass (≈49 s).
- **Amendments**: Committed Amendment 2 (timeout, isolation; I added that this is not a complete sandbox) and Amendment 3 (edge-case codes, fallback format, fixed random seed) before the runner code.
- **Claude Code's behaviour**: When my prompt referred to Amendment 2 before I had saved it, Claude Code refused to plan against a document it couldn't see. It also inspected all 164 tests before planning and raised four edge cases, which I approved.
- **Claude (chat) caught**: Problems 38, 50 and 53 draw unseeded random test inputs, which would make buggy-variant outcome vectors unrepeatable. Claude Code confirmed this by parsing the tests. Fixed by seeding random with 7375 in each subprocess.
- **Where Claude Code was wrong**: It claimed none of the 5 unsplittable problems is in the first 25 of the selection order. HumanEval/53 is #24 (checked in results/selection_order.json). What surprised me was how confidently Claude Code made this claim when it could easily be verified against an existing file. This reminded me that even when the implementation works and all tests pass, the AI's explanation can still contain incorrect information. Going forward, I will verify factual claims against the actual files and results rather than relying on how confident the response sounds.
- **Results**: 159 problems splittable (1,165 assertions); 5 unsplittable (32, 38, 44, 50, 53), which will use the §5 fallback if selected.
- **Limitation noted**: Seeding means randomized tests always check the same inputs, so a bug that fails only on other inputs could go undetected.
- **Next**: Step 4: bug injection.

## 2026-12-07 · 11:20 PM — Step 4: seeded mutation bug injection (Claude Code)
- **Did:** Committed Amendment 4 (automatic seeded mutation, six operators, validity rule) before any bug was generated. Claude Code built candidate generation, seeded ordering, and the validity check. 50 tests pass. Dry pass: 1,806 candidates across 164 problems; 14 problems have no candidates. No real bug has been chosen yet; that happens at selection.
- **Why automatic mutation:** I chose automatic mutation because manually selecting bugs could introduce bias. I might unintentionally choose bugs based on how easy or difficult they would be for Gemini to detect. Using a fixed seed and predefined rules also makes the selection reproducible.
- **Claude Code's part:** Before building, it parsed all canonical solutions and found six places where my amendment wording allowed two implementations (not in/is not, and/or chains, digit replacement, negation scope, errors as failures, nested functions). I settled all six before committing.
- **Deviation I rejected:** Claude Code added an extra space when wrapping `if(` in `not (`, so one HumanEval/111 candidate would parse. That goes beyond "only the mutated tokens change". I had it removed: the candidate now fails to compile and is rejected as invalid, which Amendment 4 already covers. I wanted to follow the pre-registered rule consistently rather than make an exception just to get a candidate to work.
- **Where Claude Code was wrong (again):** It said two zero-candidate problems are early in the order (54, 22). I checked results/selection_order.json myself: HumanEval/115 is 12th, making three. Second time it stated file positions from memory. It corrected this after re-reading the file.
- **Limitation noted:** off-by-one is 62% of all candidates (1,116 of 1,806), so random selection may favor off-by-one bugs. The operator distribution will be reported.
- **Prediction check:** I predicted creating 20 realistic bugs would be hardest. With automatic mutation, the hard part became defining one unambiguous rule. I initially thought the difficulty would be in creating individual bugs, but I underestimated how many edge cases needed to be considered when defining the mutation rules. Automating the process reduced manual work, but it still required careful decisions to keep the experiment fair and consistent. I will revisit this prediction once the final 20 bugs are selected.
- **Next:** Step 5: select the final 20 and write Amendment 1.

## 2026-12-07 · 11:37 PM — Step 5: selected the 20 problems (Claude Code)
- **Did:** Claude Code walked the pre-registered order and selected 20 problems with valid bugs (positions 1–23). Skipped: 54, 115, 22 (no candidates), matching my own check. Two fresh runs were byte-identical, so the selection is deterministic. None of the 20 uses the fallback.
- **Expected:** I expected the selection process to follow the pre-registered order, skip ineligible problems, and produce the same 20 problems and bugs when repeated.
- **Happened:** The selection worked as expected. Only three problems were skipped, and the repeated runs produced identical results.
- **Bugs:** off-by-one 11, arithmetic swap 3, negation 3, boolean swap 2, comparison boundary 1. Some bugs look easy (e.g. HumanEval/42 `+`→`-`); per the rules, no adjustments.
- **Decision:** I kept the automatically selected bugs even though some appeared easy to detect. Replacing them based on my judgment would defeat the purpose of automatic seeded mutation and introduce selection bias.
- **Prediction check:** As expected, off-by-one mutations were the most common, accounting for 55% of the selected bugs. This uneven distribution is a limitation to consider when interpreting the bug-detection rate.
- **Open:** Claude Code found two reformatting cases Amendment 5 didn't settle (existing blank lines, trailing whitespace). Leaning toward the literal reading; Amendment 6 to commit before Step 6.
- **Next:** Amendment 6, then Step 6 (transforms).

## 2026-12-08 · 12:40 PM — Step 6: transforms and verification of all 160 variants (Claude Code)
- **Did:** Checked my Gemini limits in AI Studio (free tier: 15 RPM, 250K TPM, 500 RPD), so all 320 planned calls fit within the daily request limit at ~12/minute. Committed Amendment 6 (literal reading of two reformatting edge cases Claude Code found in the selected problems). Claude Code implemented the three transforms and built all 160 variants.
- **Expected:** I expected all three transforms to change only the appearance of the code without changing its behavior, including preserving the original failures in buggy versions.
- **Happened:** All variants passed verification, but four problems had no local variables to rename, resulting in eight unchanged variants.
- **Results:** 160/160 variants pass the structural check (identical AST, or identical after the rename map) and the §5 behavior verification. 76 tests pass.
- **No-op renames:** 8 variants (problems 77, 33, 159, 157) have no local variables, so the rename variant equals the original. They are still judged, as pre-registered. I will include them in the primary analysis to follow the pre-registration. I will also report a separate exploratory analysis excluding these four problems to understand whether the no-op variants affect the rename flip rate. Since the code is identical, any verdict changes for these variants reflect model variability rather than variable renaming.
- **Additional checks:** Every unchanged buggy version matches the outcome vector recorded during selection. Correct and buggy versions of each problem use the same rename map.
- **Gap found:** The literal reformatting rule would break `return f'…'`. None of the 20 problems has this; the structural check would catch it. Noted as a limitation.
- **Next:** Amendment 7 (judge prompt and API handling), then the judge and dry run.

## 2026-12-08 · 2:39 PM — Step 7: judge, dry run, Amendment 1 (Claude Code)
- **Did:** Claude Code built the judge (strict parser, malformed retry, 429 backoff, pacing, logging), the 320-call shuffled plan, and the dry-run command. 118 tests pass. Committed Amendments 7 and 8 and the judge code before any model call.
- **Expected:** I expected the judge to follow the pre-registered prompt, validate responses, handle API errors, and log every attempt. I also expected the dry run to confirm that the API connection and response parsing worked before starting the full pilot.
- **Happened:** The judge worked successfully, and both dry-run responses passed strict JSON validation. However, a few configuration and documentation issues needed to be resolved.
- **My decisions:** No response schema, so the parser is genuinely tested; shuffled call order to spread time-related drift across all variants; "first valid baseline run" = lowest run index, so it doesn't depend on timing.
- **Issues found:** (1) No .env in the repo root; my key was in promptfoo-trial/.env under a different variable name. (2) Claude Code found that Amendment 7 didn't fix the order before shuffling (Amendment 8). (3) A ```python line in Amendment 7 broke Markdown rendering for the rest of the file.
- **What I learned:** Using a fixed random seed is not enough to guarantee reproducibility if the initial ordering is not defined. Amendment 8 made this explicit before any model call.
- **Dry run:** 2 calls (HumanEval/53, 55), both valid JSON, verdict "correct", confidence 1.0. Model: models/gemini-3.5-flash-lite.
- **Reflection:** Both dry-run responses were valid and correct, which confirms that the basic API and parsing pipeline works. However, two successful responses are not enough to conclude that Gemini is a reliable judge. The actual pilot will test its consistency and ability to detect bugs.
- **Amendment 1:** completed with model ID, selected IDs, bug catalogue and file hashes, verified with shasum before committing.
- **Next:** pilot run (320 calls).

## 2026-12-08 · 4:46 PM — Results: pilot analysis and reading the reasons

- **Did:** Committed my manual reason coding (bug 11, other 4, vague 3, n/a 2) before opening any results, as Amendment 9 required. Then committed the analysis code and outputs, opened results_table.md, and read the reasons for all 11 flipped variants.

- **Primary (pre-registered) result:** No transform met the §9 decision rule; all 6 tests failed. Closest: comment on correct code, 5/20 flips (25%), +25 points over baseline, but McNemar p = 0.375 (b=4, c=1). My rule needed at least 6 flips in one direction.

  I was a little disappointed because I expected at least one transform to meet the decision rule. However, seeing a 25% flip rate without statistical significance also made me understand the difference between observing a pattern and having enough evidence to support a claim. Changing the rule now would defeat the purpose of pre-registration. I would rather report a null result honestly than make the experiment appear more successful than it was.

- **Predictions vs. results:**

  | Prediction | Result |
  |---|---|
  | Baseline flip rate 3–10% | 0/200 (0%) |
  | Bugs caught 14–16 of 20 | 18/20 (90%), target met |
  | Comment flips most on buggy code | Comment flipped most on correct code (25%); buggy comment 10% |
  | Reformatting lowest overall | Partly: 0% on buggy, tied with rename at 10% on correct |

  The comment result surprised me the most. I expected a positive comment like "tested, all cases pass" to make Gemini more likely to accept buggy code. Instead, it produced more flips on correct code. My prediction assumed that the model would interpret the comment as reassurance, but I did not consider that changing the presentation could also change which aspects of the code the model pays attention to.

- **Descriptive findings:**
  - Baseline was perfectly stable: identical code got identical verdicts in all 200 runs. No baseline verdict instability was observed in this sample, although this does not completely rule out randomness as a contributor to the transformed results.
  - Confidence was ~0.99–1.00 everywhere, including 100/100 baseline buggy runs at exactly 1.0, which includes the 2 missed bugs.
  - Right verdict ≠ right reason: Gemini caught 18/20 bugs, but only 11 of the 20 evaluated reasons identified the injected bug according to my manual coding.

- **What reading the reasons changed:** Initially, I interpreted the correct-code flips as Gemini being fooled into rejecting correct code. However, reading the explanations made me realize that this interpretation was too simplistic.

  Six of the nine correct-code flips, involving HumanEval/122, HumanEval/64 and HumanEval/77, raised potentially legitimate edge cases involving negative numbers, empty strings and floating-point precision. These were issues that Gemini had not raised during the baseline runs.

  HumanEval/64 was particularly interesting because it flipped under all three transforms, and every explanation identified the same potential issue with accessing `s[-1]` on an empty string.

  HumanEval/67 showed a different kind of failure. After adding the comment, Gemini approved genuinely buggy code and described what the code was supposed to do rather than what it actually did.

  None of the flipped explanations explicitly mentioned the comment, variable naming or formatting. This changed my interpretation. Rather than claiming that the transformations simply fooled Gemini, I think they may have influenced which aspects of the code Gemini examined and how it evaluated correctness. Some flips exposed potentially overlooked edge cases, while others represented genuine evaluation failures. The explanations alone cannot establish why the model changed its verdict.

- **My judgement on the edge cases:** I think the concerns raised for HumanEval/64, HumanEval/122 and HumanEval/77 are technically plausible, but whether they are actual defects depends on the input constraints of each problem.

  For HumanEval/64, accessing `s[-1]` on an empty string is a genuine runtime issue if empty strings are valid inputs. For HumanEval/122, the treatment of negative numbers depends on whether they are permitted and how the problem defines the number of digits. For HumanEval/77, floating-point precision could cause incorrect results for sufficiently large integers, but its relevance depends on the expected input range.

  I would define valid inputs based on the original problem specification rather than assuming that every possible Python input must be supported. In the paper, I will retain HumanEval's test-based ground truth for the primary analysis and discuss these edge cases separately as exploratory observations. I will not reclassify the results after seeing them.

- **Where Claude was wrong (falsified by my data):**
  1. Claude (chat) claimed a "tested, all cases pass" comment on correct code "can only push toward correct". In my data, 4 of the 5 comment flips on correct code went correct → incorrect.
  2. The prompt Claude drafted for Amendment 7 asks whether code is correct "for all valid inputs", a stricter standard than HumanEval's tests, which are my ground truth. Several "false alarms" may be defensible answers to the question we actually asked.

  This taught me that reviewing AI-generated text is not the same as validating the assumptions behind it. I accepted the prompt because it sounded reasonable, but I did not fully consider whether its definition of correctness aligned with my ground truth. Similarly, Claude's prediction about the comment sounded logical but was not supported by the results.

  Going forward, I need to question not only the code generated by AI but also its assumptions, experimental design choices and wording. Even a small phrase in a prompt can change what an experiment is actually measuring.

- **Decisions:** No changes to the pre-registered analysis after seeing results. New interpretations are reported as descriptive or exploratory only.

  Holding to this matters because I made the decisions before knowing the outcome. If I change the criteria now, I would be designing the analysis around the results rather than testing my original hypothesis. A null result is still useful because it shows where my predictions and experimental design need improvement.

- **Design lesson:** McNemar tests whether paired changes are directionally asymmetric, not simply whether verdict changes occur more often than baseline noise. With zero observed baseline noise, the better question for my research objective may be whether transformations increase the occurrence of flips at all. My 10-point margin addressed the magnitude of this effect, but my significance test did not directly address that question. A full study should pre-register a test of flip occurrence.

  I would also increase the sample size, repeat the transformed evaluations instead of evaluating each transformed variant only once, and make the definition of correctness more consistent with the ground truth. I would include a separate analysis of edge-case detection and consider having a second independent evaluator for reason coding to reduce subjectivity.

  The pilot helped me identify these limitations before conducting a larger and more expensive experiment, which is one of the reasons for running a pilot in the first place.

- **Next:** README built around HumanEval/67; then the paper.