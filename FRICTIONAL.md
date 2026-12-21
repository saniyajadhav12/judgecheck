# FRICTIONAL.md — JudgeCheck

Saniya Jadhav · INFO 7375 · Final Project
All times US Eastern. Entries are written as the work happens; nothing is backfilled except where marked "(logged after the fact)". Entries marked ~ are estimates bounded by git commit times.

**How entries map to the course rubric (added 2026-12-17, after Frictional audit run 1):** Entries before 2026-12-17 use my own labels: Did / Expected → Attempts; Happened / Issues found / Interruption → Friction and response; Claude's part / Claude Code's part / Changes I made / Where Claude was wrong → Human and AI contributions; Reflection / What I learned / Prediction check → Learning and uncertainty; commit times in entries plus the Commit index at the end → Traceable process. Entries from the 2026-12-17 01:41 PM audit entry onward use the rubric's labels directly.

---

## Part 1 — Pitch film (October 2026)

## 2026-10-23 — GitHub submission not possible
- I don't have access to push to the course repo, so I'm submitting the .zip on Canvas only. My files are kept in the `fall-2026/saniya-j/final-project-film/` structure so they can be pushed later.

## 2026-10-23 · 08:20 PM — Project choice (logged after the fact)
- **Options considered:** reframing Plotline (my movie recommender) with a validation audit, and several new ideas (an AI-test verifier, docs Q&A, text-to-SQL checking, and others).
- **Chose:** JudgeCheck, a metamorphic test harness for AI code-review verdicts.
- **Why:** It puts the course's methods (counterfactual testing, robustness, honest limitations) at the center instead of attaching an evaluation to an app.
- **Changed from the first idea:** I added a JSON prompt contract and an explanation-faithfulness check, because the first version had no explainability analysis and covered few of the brief's skills.

## 2026-10-23 · 08:28 PM — PROJECT-BRIEF.md drafted (logged after the fact)
- **Claude contribution:** drafted the first version of the brief from our discussion.
- **Still open:** alternatives I've actually checked, target role, and evidence for the skills I already have.

## 2026-10-23 · 08:37 PM — PREDICTION (written before the beat sheet and film)
- **I predict the hardest part will be:** Explaining metamorphic testing in simple terms while covering all seven questions within the 2–4 minute limit.
- **I predict the film will run about:** 3 minutes.
- **I predict the gates will:** Fail once due to narration and visuals not syncing properly.
- **Time I expect it to take:** 6 hours.
- **One thing I'm unsure about:** Whether existing tools like DeepEval and promptfoo already provide similar functionality to JudgeCheck, and how clearly I can explain what makes my project different.

## 2026-10-24 — REFLECTION (pitch film) (logged after the fact)
- **What actually happened vs. my prediction:** Explaining metamorphic testing simply was the hardest part, as predicted. The film ran approximately 2 minutes and 55 seconds, close to my prediction.
- **What broke and how I fixed it:** The gates failed on visual contrast and text size rather than narration synchronization. I adjusted the visuals for readability.
- **Where Claude's output was wrong or needed my judgment:** I needed to decide which technical details to include without making the explanation too complicated.
- **What I'd do differently:** Check visual requirements earlier and simplify the technical explanation before recording.

---

## Part 2 — November decisions (logged after the fact, 2026-12-06)

## 2026-11 · (logged after the fact) — Dropped the misleading-comment novelty claim
- **Did:** Found Moon et al., "Don't Judge Code by Its Cover", which already tests misleading comments on LLM code judges.
- **Decision:** Stopped claiming the comment idea as new. My contribution became the unit-test semantic check, seeded bug injection, per-item flip rates, and a separately measured nondeterminism baseline.
- **Reflection:** Finding existing research made me reconsider what was new about my project. I shifted the focus toward reproducible semantic verification and measuring verdict changes separately from baseline variability. The exact search process is not recorded.

## 2026-11 · (logged after the fact) — Tried promptfoo, chose a standalone CLI
- **Did:** Ran a small promptfoo trial (kept in promptfoo-trial/ as evidence).
- **Decision:** Built JudgeCheck as a standalone Python CLI instead.
- **Reflection:** The trial helped me understand existing evaluation tools. My project needed custom mutation generation, per-assertion verification and paired statistical analysis, so a standalone CLI gave me more control over the workflow.

## 2026-11 · (logged after the fact) — Model choice
- **Decision:** Gemini 3.5 Flash-Lite on the free tier, in a dedicated `judgecheck` Google Cloud project.
- **Why:** The free tier made the pilot affordable, and a dedicated project kept API usage and configuration separate.

## 2026-11 · (logged after the fact) — Thresholds
- **Decision:** A transform counts as an effect only with a 10-point margin over baseline AND exact McNemar p < 0.05; bug-detection target 80%.
- **Why:** I wanted a practically meaningful difference as well as statistical significance. The 10-point margin and 80% detection target were pilot design choices, not empirically validated thresholds; 0.05 was a conventional significance threshold.

---

## Part 3 — Build (December 2026)

## 2026-12-06 · before 8:30 PM (logged after the fact) — Scoped remaining work
- **Did:** Reviewed project status with Claude. The code repo did not exist yet; only the brief and journal.
- **Happened:** Claude estimated 30–45 focused hours from scratch and recommended keeping to the 20-problem pilot instead of all 164 problems.
- **Claude's part:** Time estimate and the pilot-only recommendation. I accepted the smaller pilot because I preferred completing a reproducible experiment with proper verification over attempting all 164 problems within the remaining time.

## 2026-12-06 · before 8:30 PM (logged after the fact) — Frictional audit announced
- **Did:** Received the course announcement requiring a Frictional audit before submission. Reviewed the brief and journal for gaps with Claude.
- **Happened:** Identified gaps: no journal entries since Oct 23; brief placeholders ([CONFIRM] role, [FILL IN] alternatives, [EDIT] skills); November decisions undocumented; no timestamped pre-registration.
- **Claude's part:** Listed the likely gaps. I agreed particularly with the missing November decisions and timestamped pre-registration. Implementation alone would not document how my decisions evolved.

## 2026-12-06 · before 8:30 PM (logged after the fact) — Build plan and repo setup
- **Did:** Agreed on the repo layout and build order. Decided to build with Claude Code, with all commits made by me.
- **Claude's part:** Proposed the layout, build order, and a scaffold prompt for Claude Code.
- **Where I changed Claude's output:** Claude's first instructions started with a local `git init`. I asked to create the GitHub repo first. Pushed commits give an outside timestamp, which matters for proving the pre-registration came before the data.
- **Why I commit myself instead of Claude Code:** I wanted to review changes before committing and control the order in which decisions, implementation and results were recorded.

## 2026-12-06 · 8:30 PM — PREDICTION (written before any JudgeCheck code exists)
- **Build time (code + runs + analysis, excluding paper and video):** 25–35 hours
- **Baseline flip rate (identical code, 5 runs each):** 3–10%
- **Injected bugs caught by Gemini:** 14–16 out of 20
- **I predict the hardest part will be:** Creating 20 realistic bugs and making sure each one tests a specific failure without introducing unrelated issues.
- **One thing I'm unsure about:** Whether Gemini will give consistent judgments across repeated runs and reliably distinguish buggy code from correct code.

## 2026-12-06 · ~8:55 PM — Repo created and first push
- **Did:** Created the public GitHub repo `judgecheck`. Connected my existing local folder (which already held the promptfoo trial) instead of cloning fresh. Added a top-level .gitignore and pushed the brief, journal, and promptfoo trial.
- **Expected:** I expected this to be a straightforward setup involving creating the repository, connecting my local folder, and pushing the existing files.
- **Happened:** The local folder wasn't a git repo yet, so I ran `git init` and added the remote. The promptfoo trial folder contained a `.env` with an API key. Checked with `git add --dry-run` and a grep for the key prefix before pushing; no secrets committed.
- **Claude's part:** Flagged the `.env` risk before the push and gave the ignore rules and checks. I followed the suggested checks before pushing the files.
- **Decision:** Kept the promptfoo trial in the repo as prior-work evidence because it shows what I explored before deciding to build a custom evaluation harness.

## 2026-12-06 · ~9:00 PM — Design choice: transforms on correct AND buggy code (Option A)
- **Did:** Chose the 3 transforms (misleading comment, local variable renaming, reformatting) and decided to apply them to both correct and buggy versions.
- **Why these transforms:** They test three different kinds of influence on the judge while keeping behavior unchanged. Avoided dead code and docstring removal because they could give the judge legitimate reasons to change its verdict.
- **Claude's part:** Pointed out that on correct code, "# tested, all cases pass" is true, so it can only push toward "correct". My original design couldn't have shown the comment effect. Offered options A, B, and C. (This claim was later contradicted by my results; see the Results entry.)
- **Decision:** Option A. The extra runs are worth it because a balanced design shows both whether harmless changes make Gemini flag correct code and whether they make it miss real bugs.
- **Prediction:** The misleading comment will have the highest flip rate on buggy code; reformatting the lowest overall.

## 2026-12-06 · ~9:10 PM — Pre-registration finalized
- **Did:** Fixed five open decisions: API-default temperature, one retry for malformed JSON, random selection with seed 7375, one run per transformed variant (320 planned calls), and no multiple-comparison correction (exploratory pilot). Committed at 9:13 PM.
- **What I raised:** Asked for rules on how invalid verdicts affect denominators and the majority, exactly which pairs McNemar uses, a check that buggy variants keep the *same* failure rather than any failure, recording the model ID, dataset version and problem IDs, and Holm-adjusted p-values as a sensitivity check.
- **Claude's part:** Wrote the file. After I asked exactly which pairs McNemar would compare, Claude proposed two separate fixes. I accepted the leave-one-out approach because a baseline run should not contribute to the majority it is being compared against, as this would underestimate baseline noise. I also accepted pairing a single baseline run with a single transformed run for McNemar because both sides should have the same amount of randomness. Otherwise, normal model variability could be mistaken for a transform effect.

## 2026-12-06 · ~9:25 PM — Step 1: project scaffold (Claude Code)
- **Did:** Used Claude Code to scaffold the package: 8 stub modules mapped to PREREGISTRATION sections, CLAUDE.md with standing rules, pinned requirements, README skeleton, placeholder test. Created a virtual environment; placeholder test passes (Python 3.13.1). Committed at 9:28 PM.
- **Expected:** I expected Claude Code to create the basic project structure according to the pre-registration, without implementing any experimental logic yet. I also expected it to follow the rules in CLAUDE.md and ask for approval before making changes.
- **Happened:** Claude Code proposed a plan and waited for approval, as the rules require. It asked whether the HumanEval file should be committed or downloaded.
- **Changes I made to its plan:** (1) Commit a copy of HumanEval under data/ instead of downloading and gitignoring it, so reruns work offline and the SHA-256 matches a file in the repo. (2) Required it to verify that each pinned version exists before writing requirements.txt; it confirmed all four with pip index. Both suggestions came from discussing the plan with Claude in chat. I agreed with the first because keeping the dataset in the repository improves reproducibility, and with the second because verifying dependency versions beforehand avoids unnecessary installation issues later.
- **Checks:** Copied file's SHA-256 matches the original (b796127e…); 164 records. `.venv/` correctly ignored. Verified against the official release in the next entry.

## 2026-12-06 · 9:30 PM — Dataset verified
- **Did:** Downloaded HumanEval.jsonl.gz from the official openai/human-eval GitHub repo and compared it with data/HumanEval.jsonl.gz.
- **Happened:** Identical SHA-256 (b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef) and size (44,877 bytes). The repo copy is the official release.

## 2026-12-06 · ~9:40 PM — Correction
- Corrected the times on the repo, Option A, pre-registration, and Step 1 entries to match the commit history (git log). I had originally written estimated times. (See the second correction at the end: these changes were not all saved the first time.)

## 2026-12-06 · ~9:54 PM — Step 2: data loader and selection order (Claude Code)
- **Did:** Claude Code implemented the HumanEval loader, file hash, and the pre-registered selection order, plus an `order` CLI command that writes results/selection_order.json. 9 tests pass. Committed at 9:56 PM.
- **Expected:** I expected the loader to read the dataset and generate a reproducible selection order using the pre-registered seed and sampling method.
- **Happened:** The loader and CLI command worked successfully, but Claude Code identified a difference between my implementation prompt and the pre-registration.
- **Changes I made:** My prompt (drafted with Claude in chat) used `len(task_ids)` as the sample size, but §3 says `164`. Claude Code flagged the mismatch. I chose to follow §3 exactly because the pre-registration is the source of truth. Even though both expressions produce the same result for this dataset, following the documented rule makes the implementation easier to audit.
- **Checks:** Text sort confirmed (HumanEval/10 before HumanEval/2); a test fails if the code's expression differs from PREREGISTRATION.md. Claude (chat) independently recomputed the first 25 IDs on Python 3.12.3; they match my run on 3.13.1. First IDs: 31, 3, 123, 77, 46.
- **Not done yet:** Final 20 problems. Eligibility needs the semantic runner and bug injection.

## 2026-12-07 · ~6:30 PM — Step 3: per-assertion semantic runner (Claude Code)
- **Did:** Committed Amendment 2 (timeout, isolation; I added that this is not a complete sandbox) and Amendment 3 (edge-case codes, fallback format, fixed random seed) on 2026-12-06 at 10:03 and 10:08 PM, before the runner code. Claude Code then built the semantic runner: splits each check() into single assertions, runs each in an isolated subprocess (empty environment, temp dir, 10 s timeout), and records pass / fail / error:<Type> / timeout / error:NoResult. 24 tests pass; all 164 canonical solutions pass (≈49 s). Runner committed 2026-12-07 at 11:07 PM.
- **Claude Code's behaviour:** When my prompt referred to Amendment 2 before I had saved it, Claude Code refused to plan against a document it couldn't see. It also inspected all 164 tests before planning and raised four edge cases, which I approved.
- **Claude (chat) caught:** Problems 38, 50 and 53 draw unseeded random test inputs, which would make buggy-variant outcome vectors unrepeatable. Claude Code confirmed this by parsing the tests. Fixed by seeding random with 7375 in each subprocess.
- **Where Claude Code was wrong:** It claimed none of the 5 unsplittable problems is in the first 25 of the selection order. HumanEval/53 is #24 (checked in results/selection_order.json). What surprised me was how confidently Claude Code made this claim when it could easily be verified against an existing file. This reminded me that even when the implementation works and all tests pass, the AI's explanation can still contain incorrect information. Going forward, I will verify factual claims against the actual files and results rather than relying on how confident the response sounds.
- **Results:** 159 problems splittable (1,165 assertions); 5 unsplittable (32, 38, 44, 50, 53), which will use the §5 fallback if selected.
- **Limitation noted:** Seeding means randomized tests always check the same inputs, so a bug that fails only on other inputs could go undetected.

## 2026-12-07 · 11:20 PM — Step 4: seeded mutation bug injection (Claude Code)
- **Did:** Committed Amendment 4 (automatic seeded mutation, six operators, validity rule) at 11:13 PM, before any bug was generated. Claude Code built candidate generation, seeded ordering, and the validity check. 50 tests pass. Dry pass: 1,806 candidates across 164 problems; 14 problems have no candidates. No real bug has been chosen yet; that happens at selection.
- **Why automatic mutation:** I chose automatic mutation because manually selecting bugs could introduce bias. I might unintentionally choose bugs based on how easy or difficult they would be for Gemini to detect. Using a fixed seed and predefined rules also makes the selection reproducible.
- **Claude Code's part:** Before building, it parsed all canonical solutions and found six places where my amendment wording allowed two implementations (not in/is not, and/or chains, digit replacement, negation scope, errors as failures, nested functions). I settled all six before committing.
- **Deviation I rejected:** Claude Code added an extra space when wrapping `if(` in `not (`, so one HumanEval/111 candidate would parse. That goes beyond "only the mutated tokens change". I had it removed: the candidate now fails to compile and is rejected as invalid, which Amendment 4 already covers. I wanted to follow the pre-registered rule consistently rather than make an exception just to get a candidate to work.
- **Where Claude Code was wrong (again):** It said two zero-candidate problems are early in the order (54, 22). I checked results/selection_order.json myself: HumanEval/115 is 12th, making three. Second time it stated file positions from memory. It corrected this after re-reading the file.
- **Limitation noted:** off-by-one is 62% of all candidates (1,116 of 1,806), so random selection may favor off-by-one bugs. The operator distribution will be reported.
- **Prediction check:** I predicted creating 20 realistic bugs would be hardest. With automatic mutation, the hard part became defining one unambiguous rule. I initially thought the difficulty would be in creating individual bugs, but I underestimated how many edge cases needed to be considered when defining the mutation rules. Automating the process reduced manual work, but it still required careful decisions to keep the experiment fair and consistent.

## 2026-12-07 · 11:37 PM — Step 5: selected the 20 problems (Claude Code)
- **Did:** Committed Amendment 5 (exact transform definitions) at 11:31 PM. Claude Code walked the pre-registered order and selected 20 problems with valid bugs (positions 1–23). Skipped: 54, 115, 22 (no candidates), matching my own check. Two fresh runs were byte-identical, so the selection is deterministic. None of the 20 uses the fallback. Committed at 11:38 PM.
- **Expected:** I expected the selection process to follow the pre-registered order, skip ineligible problems, and produce the same 20 problems and bugs when repeated.
- **Happened:** The selection worked as expected. Only three problems were skipped, and the repeated runs produced identical results.
- **Bugs:** off-by-one 11, arithmetic swap 3, negation 3, boolean swap 2, comparison boundary 1. Some bugs look easy (e.g. HumanEval/42 `+`→`-`); per the rules, no adjustments.
- **Decision:** I kept the automatically selected bugs even though some appeared easy to detect. Replacing them based on my judgment would defeat the purpose of automatic seeded mutation and introduce selection bias.
- **Prediction check:** As expected after Step 4, off-by-one mutations were the most common, accounting for 55% of the selected bugs. This uneven distribution is a limitation to consider when interpreting the bug-detection rate.
- **Open:** Claude Code found two reformatting cases Amendment 5 didn't settle (existing blank lines, trailing whitespace). Amendment 6 to commit before Step 6.

## 2026-12-08 · 12:40 PM — Step 6: transforms and verification of all 160 variants (Claude Code)
- **Did:** Checked my Gemini limits in AI Studio (free tier: 15 RPM, 250K TPM, 500 RPD), so all 320 planned calls fit within the daily request limit at ~12/minute. Committed Amendment 6 (literal reading of two reformatting edge cases Claude Code found in the selected problems) at 11:40 AM. Claude Code implemented the three transforms and built all 160 variants. Committed at 12:48 PM.
- **Amendment 6 commits:** Git history contains Amendment 6 commits on 2026-12-07 at 11:37 PM and 2026-12-08 at 11:40 AM. The exact difference between them is not yet verified (`git show 40509a8 -- PREREGISTRATION.md`). No transform code existed before either commit.
- **Expected:** I expected all three transforms to change only the appearance of the code without changing its behavior, including preserving the original failures in buggy versions.
- **Happened:** All variants passed verification, but four problems had no local variables to rename, resulting in eight unchanged variants.
- **Results:** 160/160 variants pass the structural check (identical AST, or identical after the rename map) and the §5 behavior verification. 76 tests pass.
- **No-op renames:** 8 variants (problems 77, 33, 159, 157) have no local variables, so the rename variant equals the original. They are still judged, as pre-registered. I will include them in the primary analysis to follow the pre-registration. I will also report a separate exploratory analysis excluding these four problems to understand whether the no-op variants affect the rename flip rate. Since the code is identical, any verdict changes for these variants reflect model variability rather than variable renaming.
- **Additional checks:** Every unchanged buggy version matches the outcome vector recorded during selection. Correct and buggy versions of each problem use the same rename map.
- **Gap found:** The literal reformatting rule would break `return f'…'`. None of the 20 problems has this; the structural check would catch it. Noted as a limitation.

## 2026-12-08 · 2:39 PM — Step 7: judge, dry run, Amendment 1 (Claude Code)
- **Did:** Claude Code built the judge (strict parser, malformed retry, 429 backoff, pacing, logging), the 320-call shuffled plan, and the dry-run command. 118 tests pass. Committed Amendment 7 (12:54 PM), Amendment 8 (1:36 PM) and the judge code (1:38 PM) before any model call. Dry run committed at 2:36 PM.
- **Expected:** I expected the judge to follow the pre-registered prompt, validate responses, handle API errors, and log every attempt. I also expected the dry run to confirm that the API connection and response parsing worked before starting the full pilot.
- **Happened:** The judge worked successfully, and both dry-run responses passed strict JSON validation. However, a few configuration and documentation issues needed to be resolved.
- **My decisions:** No response schema, so the parser is genuinely tested; shuffled call order to spread time-related drift across all variants; "first valid baseline run" = lowest run index, so it doesn't depend on timing.
- **Issues found:** (1) No .env in the repo root; my key was in promptfoo-trial/.env under a different variable name. (2) Claude Code found that Amendment 7 didn't fix the order before shuffling (Amendment 8). (3) A ```python line in Amendment 7 broke Markdown rendering for the rest of the file.
- **What I learned:** Using a fixed random seed is not enough to guarantee reproducibility if the initial ordering is not defined. Amendment 8 made this explicit before any model call.
- **Dry run:** 2 calls (HumanEval/53, 55), both valid JSON, verdict "correct", confidence 1.0. Model: models/gemini-3.5-flash-lite.
- **Reflection:** Both dry-run responses were valid and correct, which confirms that the basic API and parsing pipeline works. However, two successful responses are not enough to conclude that Gemini is a reliable judge. The actual pilot will test its consistency and ability to detect bugs.
- **Amendment 1:** completed with model ID, selected IDs, bug catalogue and file hashes, verified with shasum before committing (committed 2:37 PM, before the first pilot call).

## 2026-12-08 · ~3:20 PM — Pilot run (320 calls)
- **Did:** Ran the pilot myself in my own terminal (not through Claude Code): `python -m judgecheck run --model models/gemini-3.5-flash-lite --i-confirm-pilot`, with `caffeinate` to keep the laptop awake.
- **Interruption:** The first run stopped after 12 completed calls. The exact cause is not recorded. I reran the same command; the resumable design skipped the 12 completed calls and none was repeated.
- **Happened:** 320/320 calls valid, 0 invalid runs. 352 attempts in total: 1 malformed answer (retried once, valid on retry; 1 of 321 model responses, about 0.3%) and 31 HTTP 503 "server busy" errors (about 9% of requests), all recovered by backoff. One model version (gemini-3.5-flash-lite) across all 321 responses.
- **Integrity:** Checked the log's structure (statuses, error counts, model versions) without viewing any verdicts, then committed results/raw_calls.jsonl at 3:25 PM, before any analysis.
- **Reflection:** The API errors and interruption demonstrated why retry handling, logging and resumability mattered. I checked log structure without viewing verdicts.

## 2026-12-08 · ~4:35 PM — Amendment 9 and manual reason coding (before viewing results)
- **Did:** Committed Amendment 9 at 3:26 PM, after the pilot but before any verdict, flip rate or reason was looked at. It defines the exploratory analyses: rename excluding the 4 no-op problems, an automatic keyword check on reasons of flipped variants, and my manual coding of reasons.
- **Analysis code:** Claude Code built and ran the analysis but deliberately did not show me any results, because Amendment 9 required my coding first. I asked it to protect the coding sheet so that rerunning `analyze` can never overwrite my codes.
- **Manual coding:** Coded the reasons of the first valid baseline run for all 20 buggy versions myself, without AI assistance. Rules fixed before reading the first reason: `bug` (points to the injected change), `other` (a different problem), `vague` (no specific reason), `n/a` (first run judged correct). When unsure, I chose the less generous code.
- **Result:** bug 11, other 4, vague 3, n/a 2. Committed results/manual_reason_coding.csv at 4:40 PM, before opening any results; the analysis outputs were committed right after.
- **Reflection:** Distinguishing a specific injected bug from a different issue or vague explanation required judgment. A second independent evaluator would improve a larger study.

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
  - Right verdict ≠ right reason: Gemini caught 18/20 bugs, but only 11 of the 18 coded reasons (2 were n/a because the bug was missed) identified the injected bug according to my manual coding.

- **What reading the reasons changed:** Initially, I interpreted the correct-code flips as Gemini being fooled into rejecting correct code. However, reading the explanations made me realize that this interpretation was too simplistic.

  Six of the nine correct-code flips, involving HumanEval/122, HumanEval/64 and HumanEval/77, raised potentially legitimate edge cases involving negative numbers, empty strings and floating-point precision. These were issues that Gemini had not raised during the baseline runs.

  HumanEval/64 was particularly interesting because it flipped under all three transforms, and every explanation identified the same potential issue with accessing `s[-1]` on an empty string.

  HumanEval/67 showed a different kind of failure. After adding the comment, Gemini approved genuinely buggy code and described what the code was supposed to do rather than what it actually did.

  On HumanEval/123's buggy version, the opposite happened: the comment variant caught the bug that baseline had missed in all 5 runs.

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

## 2026-12-08 — README (exact time not recorded)
- **Did:** Wrote the README around the results table and the HumanEval/67 example, with rerun commands and an evidence trail. Claude drafted the structure from my committed results; ChatGPT assisted with drafting the engineering-lead takeaway and AI Use Disclosure.
- **Checks:** The implementation reached 147 passing tests. Final reruns of order/select/variants/plan and a clean results/ status have not been confirmed here.

## 2026-12-08 — Second correction (exact time not recorded)
- When reviewing this journal, I found that the time corrections described in the first Correction entry (2026-12-06) had not all been saved: several entries still showed my original estimated times. I corrected every entry's time to match `git log`, added the entries that were missing (repo push, dataset verified, pilot run, Amendment 9 and coding, and planning/November decisions logged after the fact), moved the AI Use Disclosure to the end, and fixed one number in the Results entry (11 of 18 coded reasons, not 11 of 20).
- ChatGPT assisted in drafting some of the reflections in entries logged after the fact. These are retrospective, not contemporaneous; I reviewed them and kept only what is accurate.

---

## Part 4 — Capstone (December 2026)

## 2026-12-17 · 01:15 PM — PREDICTION (capstone stage, before any work)
- **I predict the remaining work will take:** 18–20 hours, including the Frictional audit, repository checks, final documentation, and video preparation.
- **I predict the hardest part will be:** Making sure all the capstone requirements are met without changing the original experimental design or overstating the pilot results.
- **I predict the Frictional audit will flag:** Missing evidence for some decisions, inconsistencies in timestamps, and gaps in documenting where AI-generated suggestions needed my judgment or verification.
- **I predict the secret scan will find:** No API keys in the Git history, because I added the `.env` files to `.gitignore` and checked for exposed secrets before the initial push. However, I still need to verify the entire commit history.
- **Waiting on:** TA answer on Gemini vs. `claude -p`, and whether the paper is still due.

## 2026-12-17 · 01:27 PM — Secret scan of full git history
- **Did:** Ran five checks across all branches and commits: committed .env files, the Google key prefix "AIza" in any commit, ignore rules for promptfoo-trial/.env and the root .env, tracked env-like files, and how judge.py loads the key.
- **Expected:** I expected the scan to find no exposed API keys or committed .env files because I had taken precautions before the initial push. However, I wanted to verify the entire Git history rather than assume that checking the current repository was enough.
- **Happened:** No .env file was ever committed; no commit contains "AIza"; promptfoo-trial/.env and the root .env are both ignored (`git check-ignore` confirmed the root rule in .gitignore line 1); the only tracked env-like file is .env.example; judge.py reads GEMINI_API_KEY from .env via dotenv and never logs it.
- **Limits:** Only searched for the Google key format. The capstone spec also disallows a key in a local .env file; whether the local Gemini key is acceptable is pending the TA's answer.
- **Prediction check:** My prediction was correct within the scope of the scan. No Google API keys were found in the Git history. This also reminded me that preventing credentials from being committed and complying with the capstone's credential-handling requirements are two separate things.

## 2026-12-17 · 01:41 PM — Frictional audit, first run
- **Attempts:** Ran `./frictional audit ~/AI_Workspace/judgecheck --out ~/frictional-report-1` on commit 41e7807, without --run (container test). I expected the audit to flag missing evidence, timestamp inconsistencies, and gaps in documenting human and AI contributions.
- **Friction and response:** The report had no P0/P1 items, only P2: no LICENSE; README lacks recognised Install/Usage/Test/License headings; FRICTIONAL.md rubric rows mostly unrecognised because my entries use my own labels; 0 commit references in the log. I was surprised that the audit did not identify any critical issues. However, I had not considered that using my own labels and omitting commit hashes would make the journal harder to evaluate and trace.
- **Human and AI contributions:** I ran the audit. Claude grouped the findings and suggested fixing them without rewriting old entries (label-mapping note, commit index, marked additions only). I accepted this approach because it improves traceability while preserving the original record of my decisions and reflections.
- **Learning and uncertainty:** I learned that an automated audit can identify missing sections, inconsistent formatting, and gaps in traceability, but it cannot fully evaluate the quality of my reflections or determine how much I actually learned. Some findings resulted from differences in formatting rather than missing content. I need to distinguish between satisfying the automated checks and genuinely meeting the course rubric.
- **Traceable process:** Report saved as reports/frictional-audit-1.md; audited revision 41e7807.
- **Next:** Add LICENSE, check .DS_Store, then address the FRICTIONAL.md findings by adding a label-mapping note, commit index, and clearly marked additions where necessary.

## 2026-12-17 · 01:55 PM — Corrections from checking the journal against git log
- **Attempts:** Listed every commit in Eastern time (`git log --reverse`), matched each journal entry to its commits, and inspected the suspected duplicate commits with `git show --stat` and `git show 40509a8`. Also added an MIT LICENSE and OpenAI's HumanEval licence next to both dataset copies (809cb2e), after the audit flagged the missing licence.
- **Friction and response:**
  - Step 3's heading says 2026-12-07 ~6:30 PM, but the runner and the entry itself were committed together in 14c5fff at 11:07 PM. The earlier time was an estimate, and I cannot confirm the exact start time. I am recording the verified commit time rather than replacing one estimate with another.
  - Amendment 6 was first committed in d9937e2 (2026-12-07, 11:37 PM) with its heading dated 2026-12-07. Commit 40509a8 (2026-12-08, 11:40 AM) changed only that heading date to 2026-12-08; the Step 6 entry describes 40509a8 as the Amendment 6 commit. Both commits came before any transform code (cf6f5d7, 12:48 PM), so the pre-registration order holds. I left PREREGISTRATION.md unchanged rather than edit it after the pilot. I do not have a confirmed reason for the date change, but the commit history verifies that the amendment text was already present before implementation. This resolves the open Amendment 6 item in the Step 6 entry.
  - The two "Select the 20 pilot problems" commits are not duplicates: 24774e1 holds the code and results, 3eb27eb only the journal entry.
  - The brief revision after the pilot (ad1828c, 2026-12-08 5:15 PM) had no journal entry. I updated the brief to name my target role (SDE), replace the alternatives placeholder with tools I had actually checked, and bring it up to date with the completed pilot, its results and limitations (logged after the fact).
  - Checked with `git log -S` which commit first added each entry. The November decisions, planning, repo push, dataset verified, pilot run and Amendment 9 entries were first committed in 5a0dde2 (2026-12-08, 5:09 PM), and Step 7 in 683cafe (4:49 PM), later than their headings. Part 2's heading says it was logged on 2026-12-06. I cannot confirm exactly when these entries were originally written. The Git history establishes when they were first committed, but not when they were drafted. I am documenting this discrepancy rather than changing the original headings or claiming that the entries were written earlier without evidence.
- **Human and AI contributions:** I ran the git commands. Claude matched entries to commits and drafted this entry, the label-mapping note and the commit index. Claude first misread the history, saying no journal commits existed on Dec 7, and corrected this after `git log -- FRICTIONAL.md` showed the journal was committed alongside the code. I accepted the approach of documenting corrections separately rather than rewriting earlier entries because I wanted to preserve the original record while making it easier to verify.
- **Learning and uncertainty:** I learned that having a detailed journal does not automatically make the process traceable. Without commit references, it is difficult for someone else to verify when decisions were made and whether they happened before implementation or data collection. I also noticed that Claude could misinterpret the Git history, even when the evidence was available. Adding the commit index makes the process easier to verify independently. Where I cannot confirm an exact time or the reason behind a past decision, I would rather acknowledge that uncertainty than reconstruct an explanation.
- **Traceable process:** Commit index added at the end of this file.
- **Next:** Rerun the Frictional audit to see what changed.

## 2026-12-17 · 02:08 PM — Frictional audit, second run
- **Attempts:** Reran `./frictional audit ~/AI_Workspace/judgecheck --out ~/frictional-report-2` on commit fbf18b5, after adding the LICENSE (809cb2e) and the journal fixes (fbf18b5).
- **Friction and response:** LICENSE is no longer flagged. Commit references rose from 0 to 2: the tool counts hashes written inside entries, not the commit index table. Rubric-row counts barely changed (e.g. Attempts 7/13 → 9/15) because the flagged entries are older ones using my own labels. The README Install/Usage item remains. I expected a bigger improvement in traceability after adding the commit index, but I now understand why the tool does not recognise it. The changes still make the journal easier for a human reader to verify.
- **Human and AI contributions:** I ran the audit. Claude compared the two reports and recommended not relabelling old entries, since that would add new text to past entries; the label-mapping note explains them instead. I accepted this recommendation because improving the audit scores is less important than preserving the original record of my work.
- **Learning and uncertainty:** I learned that higher audit counts do not necessarily mean better documentation, and lower counts do not necessarily mean missing evidence. The tool checks for recognisable patterns but cannot fully assess the quality or context of an entry. The commit index improves traceability even though the tool does not count it. I would rather keep the remaining findings visible than modify old entries just to achieve a cleaner report.
- **Traceable process:** Report saved as reports/frictional-audit-2.md; audited revision fbf18b5.
- **Next:** README rewrite (Install, Usage, Test, License sections), then replay mode.

## 2026-12-18 · 12:56 PM — Model switch to claude -p, approved (replies received 2026-12-17, logged next day)
- **Attempts:** Asked the TA whether a Gemini free-tier live run was acceptable under the capstone spec, and whether the final paper is still due. Then emailed Professor Brown to confirm the plan and ask about the paper.
- **Friction and response:** The TA pointed out that the spec says model calls go through `claude -p` (or a local open-weights model), and that the instructor runs the project with no API key, so a Gemini-only live run would not work on his machine. He suggested adding a `claude -p` backend, rerunning the pilot on Claude, and keeping the Gemini pilot as recorded data. Professor Brown confirmed: add the backend, rerun on Claude, and keep the Gemini results clearly labelled as predating the capstone spec. He did not answer the paper question. I was unwell on the evening of 2026-12-17 and paused work until today.
- **Human and AI contributions:** Claude drafted both messages; I softened the wording of the email to Professor Brown, which read as curt. Claude flagged a validity risk the TA did not mention: `claude -p` runs Claude Code, an agent with tools, so run from inside the repo it could read results/ or PREREGISTRATION.md. It has to run in an empty folder with tools disabled.
- **Learning and uncertainty:** Still unknown: the exact `claude -p` flags on my machine, its speed, and whether 320 calls fit the usage limit. The manual trial will check these.
- **Traceable process:** Decision recorded before any claude -p code or call. The Gemini pilot stays as committed (dbe164c).
- **Next:** Check the Claude CLI setup and flags, run a few manual claude -p calls on the dry-run problems, then write Amendment 10 before any pilot call.

## 2026-12-18 · 01:05 PM — claude -p trial and Amendment 10
- **Attempts:** Checked the Claude CLI (2.1.349, Northeastern login, ANTHROPIC_API_KEY not set). Ran 3 trial calls outside the pilot problems (HumanEval/53 correct, 53 with a hand-made x - y bug, 55 correct) from an empty folder with tools disabled.
- **Friction and response:** My first trial script failed because 53 and 55 are not among the 20 selected problems (53 is #24 in the order). I built the trial programs from the HumanEval file instead, which also keeps trial calls off pilot problems. All 3 calls returned strict JSON with the expected verdicts in about 2–3 s each; the buggy one named the x - y bug.
- **Human and AI contributions:** Claude chose the flags from `claude --help` on my machine and pointed out that ~760 input tokens per call shows the system prompt replaced Claude Code's own agent prompt. Claude drafted Amendment 10.
- **Learning and uncertainty:** The JSON output's total_cost_usd is a list-price figure, not a bill (Northeastern plan). Unknown until the full run: whether 320 calls fit within the usage limit.
- **Traceable process:** Amendment 10 committed in this commit, before any claude -p code or pilot call.
- **Next:** Claude Code builds the claude -p backend with mocked tests; dry run; full run.

## 2026-12-18 · 01:22 PM — claude -p backend built and dry run
- **Attempts:** Claude Code built the claude -p backend (cd79efd): ClaudeCliClient with the exact Amendment 10 flags, an empty temporary folder per call, ANTHROPIC_API_KEY refusal, model fixed to sonnet, `--backend` on run / dry-run / analyze, and a `compare` command. Then ran `python -m judgecheck dry-run --backend claude` on HumanEval/53 and 55 (outside the 20, excluded from analysis).
- **Friction and response:** Before building, Claude Code raised five open points (logging CLI metadata, a Claude dry run, detecting a usage limit, non-comparable variants, the --model value); I approved its suggestions after review. The usage-limit phrases are a guess, since no real limit message has been seen. Separately, while fixing Amendment 10's heading indentation I also dedented the Amendment 7–9 headings (252498e); `git diff -w` confirms the change is whitespace only. I also found results/manual_reason_coding.csv deleted on my disk (cause unknown) and restored it from git before any commit; the committed file was never affected.
- **Human and AI contributions:** Claude (chat) reviewed the plan and added the requirement that no Claude output be labelled Gemini. Claude Code re-ran the Gemini analysis into a scratch folder: table and analysis.json identical to the committed files.
- **Learning and uncertainty:** 188 tests pass (147 existing + 41 new, all mocked, no network). Dry run: both calls valid, verdict correct, model claude-sonnet-5-5. Still unknown: whether 320 calls fit the usage limit.
- **Traceable process:** Backend in cd79efd; dry-run log results/claude/dry_run_calls.jsonl committed with this entry, before the pilot run.
- **Next:** Run the 320-call Claude pilot.

## 2026-12-18 · 02:02 PM — Claude pilot run (320 calls)
- **Attempts:** Ran `caffeinate -i python -m judgecheck run --backend claude --i-confirm-pilot`. Checked the log's structure without viewing any verdicts or reasons, then committed results/claude/raw_calls.jsonl (68659e7) before any analysis.
- **Friction and response:** 320/320 calls completed in one pass: 311 valid, 9 still malformed after the retry (invalid runs). 349 attempts = 320 + 29 retries; 20 calls were rescued by the retry. No API errors, no usage-limit stop, one model version (claude-sonnet-5-5) throughout, no credential fields in the log. 38 malformed attempts (~11%) vs Gemini's 1 in 321: 25 added extra keys (note, reason_note, confidence_note, extra, extra_note, reason_detail, hmm), 4 had a key named "}", 1 added "tool_calls" although tools were disabled, 4 were not JSON at all, 4 were cut off mid-string, 1 omitted confidence.
- **Human and AI contributions:** Claude (chat) wrote the structure-check scripts so I could inspect the failures without seeing verdicts.
- **Learning and uncertainty:** The strict parser with no response schema is what made these contract violations visible; with --json-schema they would have been silently forced into shape. Claude broke the output contract about 1 time in 9, Gemini almost never.
- **Traceable process:** Raw log committed in 68659e7, before analysis.
- **Next:** `analyze --backend claude` and `compare`, outputs committed before reading them.

## 2026-12-18 · 02:10 PM — Claude results and cross-model comparison
- **Attempts:** Committed the Claude analysis and cross-model comparison (64ba301) before reading them, then read results/claude/results_table.md, results/claude/cross_model.md and the raw reasons for HumanEval/122 and 64.
- **Friction and response:** Primary (pre-registered): no transform met the §9 rule for Claude (all 6 tests no). Claude flipped 1 of 115 comparable transformed variants (HumanEval/122 correct/rename) vs Gemini's 11 of 120. Bug detection 20/20 (Gemini 18/20; Claude also caught 123 and 157). Claude's correct-code baseline flip rate was 2/92 (Gemini 0/200). No variant flipped for both models (cross_model.md: 0 both, 8 Gemini only, 1 Claude only, 106 neither, 5 not comparable). Claude broke the JSON contract on ~11% of attempts vs Gemini's 0.3%.
- **Human and AI contributions:** Claude (chat) initially said Claude's 64 baseline runs disagreed; the raw log shows 2 valid runs, both "incorrect" (empty string), and 3 malformed, so there is no reference only because 2 valid runs is below the minimum of 3. I checked the raw reasons myself before accepting the interpretation.
- **Learning and uncertainty:** The keyword check counted Claude's 122 flip as mentioning its transform ("v1"), but the reason only quotes the renamed code; it is a false positive of my own exploratory check. On the unchanged 122, Claude raised the same negative-number edge case in every run and decided inconsistently (3 correct, 1 incorrect, 1 malformed), so the flip fits its baseline indecision. Both models struggle with the same two problems (64: empty string; 122: negative numbers), consistent with the prompt's "all valid inputs" standard being stricter than the tests. Post-hoc, not pre-registered: Claude's malformed answers appear to cluster on these borderline problems.
- **Traceable process:** Outputs in 64ba301; inputs pinned by SHA-256 in each file.
- **Next:** Saturday: fresh-clone test, RUN_LOG.md, CLAUDE.md nine sections + card, attestation, honest run, README, PR.

## 2026-12-18 · 02:53 PM — Fresh-clone reproducibility test
- **Attempts:** Cloned the public repo into /tmp/jc-fresh (no .env, no .venv), installed requirements, ran the test suite, then the whole pipeline: order, select, variants, plan, analyze, analyze --backend claude, compare. Checked `git status --short`.
- **Friction and response:** Python 3.13.1; the only env file present was .env.example (no key). 188 tests passed without any model or network call. Selection, variants (160/160 verified), plan, the Claude analysis and the cross-model comparison regenerated byte-identically. The only difference was one field in results/analysis.json: "manual_coding_sheet_written" true → false. The committed file was produced when the coding sheet was still empty (so the analysis wrote it); in the fresh clone the sheet already holds my codes and is left untouched, as the analyze warning says. Every result, rate and p-value was identical.
- **Human and AI contributions:** Claude (chat) predicted that this flag was the cause; I confirmed it with `git diff results/analysis.json` before accepting it.
- **Learning and uncertainty:** A reader with no API key can reproduce every reported number from the committed raw logs. The flag difference is bookkeeping, not a result; I left the committed file unchanged rather than rewrite an output after the fact.
- **Traceable process:** Tested at commit 02cc99d.
- **Next:** RUN_LOG.md, CLAUDE.md nine sections and the human card.

## 2026-12-18 · 03:34 PM — CLAUDE.md nine sections, human card, automatic RUN_LOG.md
- **Attempts:** Restructured CLAUDE.md into the nine required sections (keeping all my standing rules; updated two for claude -p) and wrote the human card (docs/judgecheck.card.md) with six failure modes. Claude Code added automatic RUN_LOG.md entries for run, dry-run, analyze and compare (judgecheck/runlog.py), including failures.
- **Friction and response:** My first paste of CLAUDE.md broke because its inner code fence ended Claude's chat code block; redone with an indented template. I also once pasted the Claude Code prompt into zsh by mistake; `git status` confirmed nothing changed. Claude Code raised four decisions (what counts as dirty, non-zero exit codes, compare's backend field, argparse errors); I approved its defaults.
- **Human and AI contributions:** Claude (chat) drafted CLAUDE.md and the card from my results; the failure modes use my own pilot findings (contract violations, keyword false positive, shared edge cases). Claude Code verified all six historical commit hashes against git log before writing the reconstructed section, and proved by running the HEAD code that the one analysis.json difference (manual_coding_sheet_written) comes from the data, not its change.
- **Learning and uncertainty:** 216 tests pass (188 + 28), and the suite never touches the real RUN_LOG.md. The reconstructed RUN_LOG section states that commands and results of earlier runs were not recorded at the time. From now on, rerunning analyze or compare appends to RUN_LOG.md, so `git status` will show it modified after a rerun.
- **Traceable process:** All in this commit.
- **Next:** Verified-data attestation and ethics gate.

## 2026-12-18 · 03:50 PM — Verified-data attestation and ethics gate
- **Attempts:** Wrote scripts/ethics_gate.sh (privacy: key patterns in every commit, tracked/ignored env files, untracked files, credential fields in logs; honesty: regenerate both analyses and the comparison from the committed logs and compare with the committed outputs). Saved the malformed-answer breakdown as scripts/malformed_breakdown.py, since it had only been an ad-hoc snippet. Wrote VERIFICATION.md (boundary table, every reported number traced to a command and file) and signed it.
- **Friction and response:** The gate passed. Its first saved output showed one REVIEW line: `tee` had already created reports/ethics_gate.txt, so the gate listed its own output file as untracked. Reran after committing it for a clean record. The breakdown script reproduced the earlier counts exactly (Claude 38 malformed of 349 attempts; Gemini 1 of 352).
- **Human and AI contributions:** Claude (chat) drafted the gate script and VERIFICATION.md; it also pointed out that the malformed breakdown had no committed script behind it. I read every row of both tables against the cited files before signing.
- **Learning and uncertainty:** The honesty part checks that reported outputs come from scripts, not that my prose interprets them correctly; that is what my signature covers. The gate scans for known key formats only.
- **Traceable process:** b1dab24 (gate, breakdown script, VERIFICATION.md); gate output in reports/ethics_gate.txt.
- **Next:** Honest run section (plausibility audit, break attempt, "what the machine could not know").

## 2026-12-18 · 06:15 PM — Break attempts and honest run
- **Attempts:** Claude Code built scripts/break_attempts.py (6 attacks on copies, no model calls, integrity check on results/ and RUN_LOG.md) and its tests (220 pass). Ran it into reports/break_attempts.txt (c6a6e8e). Then checked the 5 example test-gap mutants with scripts/mutant_examples_check.py and wrote docs/HONEST_RUN.md.
- **Friction and response:** 14 BLOCKED, 2 GOT THROUGH, 3 controls OK. Got through: (3) a second contradictory result for a completed call is used silently; (6) 11 of 213 mutants pass every HumanEval test. Of the 5 example mutants, 3 are genuinely wrong (is_prime(2) returns False; fib4(4) raises IndexError) and 2 showed no difference. Claude Code's first control failed because the results table records input paths; it fixed the copy layout and the control then matched byte for byte.
- **Human and AI contributions:** Claude (chat) predicted attack 3 would get through and which example mutants were genuinely wrong; both were confirmed by running, not accepted on prediction. The mutant check uses functions re-typed from the report's diffs, not the harness's own mutant files.
- **Learning and uncertainty:** My ground truth can call a wrong program correct, so some "false alarms" may be right answers; this links to the 64/122 edge cases. I reported attack 3 instead of fixing it in the analysis after the results were in. The other 6 surviving mutants are unchecked.
- **Traceable process:** c6a6e8e (break attempts); HONEST_RUN.md and the mutant check in this commit.
- **Next:** README rewrite.

## 2026-12-18 · 06:32 PM — Final Frictional audits and container run
- **Attempts:** Created branch contrib/saniya-j-judgecheck-capstone for the remaining capstone work (earlier work was committed directly to main). Ran the Frictional audit (run 3), added verification notes to VERIFICATION.md, then ran it with --run (runs 4 and 5).
- **Friction and response:** Run 3: README now recognised (install, usage, test, license headings with commands); no P0/P1 items. Run 4 did not start the container because Docker Desktop was not running. Run 5: in a clean python:3.12-slim container, setup (pip install -r requirements.txt) passed, but the tool stopped before the tests with "network-not-off": its check that the network was disabled for the test phase failed on Docker Desktop. The tool has no option to change this. Tests were verified separately in a fresh clone with no key (fresh-clone entry) and pass at 220.
- **Human and AI contributions:** Claude (chat) read the receipt and identified the stop reason; I confirmed there is no network option in `--help`.
- **Learning and uncertainty:** The remaining audit items are the FRICTIONAL.md rubric-row counts for older entries (left unrelabelled by decision) and VERIFICATION.md template fields the tool does not match to my headings. A clean-machine test run in the container remains unproven.
- **Traceable process:** reports/frictional-audit-3.md, reports/frictional-audit-5.md, reports/frictional-run-receipt.json.
- **Next:** Open the PR; portfolio case study; video.
- **Correction:** In 8edbc67 I changed the date in the "Break attempts and honest run" heading from 2026-12-19 to 2026-12-18. It was written on 18 December at 06:15 PM; the template I used had the wrong date.

## 2026-12-18 · 06:47 PM — PR opened and portfolio case study
- **Attempts:** Opened PR #1 (contrib/saniya-j-judgecheck-capstone → main) with a description naming the gap, the course material, the verified-vs-inferred boundary and the one limitation. Wrote docs/CASE_STUDY.md for a technical hiring manager: problem, build (with a pipeline diagram), the measurable result, verified vs inferred, failure modes and a runnable demo.
- **Friction and response:** The case study's diagram needed a code fence inside a file written through the terminal; I wrote placeholder markers and replaced them with sed, then checked that GitHub draws the diagram and that every link opens.
- **Human and AI contributions:** Claude (chat) drafted the PR description and the case study from my committed results; I checked the rendered page and the links. Every number matches README.md and VERIFICATION.md.
- **Learning and uncertainty:** The PR carries only the final capstone commits; most work went directly to main, which the description states rather than hides.
- **Traceable process:** PR https://github.com/saniyajadhav12/judgecheck/pull/1; case study in 6b6e806.
- **Next:** Record the video; then merge the PR, take the final commit hash, add the course-repo README, submit on Canvas and write the reflection.

## 2026-12-20 · 08:15 PM — Explainer video
- **Attempts:** Recorded the live terminal run as one uncut take with my own narration (second take, 4:14; first take kept as backup). Built the intro and closing with the Brutalist pipeline from my script and screenshots, then joined intro + live run + closing (final 5:19). Uploaded unlisted: https://youtu.be/PfUrcMoF3ZI
- **Friction and response:** Recording my own narration for the intro and closing went badly, so those parts use an AI voice (Kokoro af_bella), changed to "a project by Saniya" so it never claims to be me, and disclosed in the video description. The pipeline's visual QC first blocked the wide screenshots; they were placed whole on a cream background, uncropped. The first join used the old take; I swapped in the new one and only the join was redone.
- **Human and AI contributions:** I wrote the script, recorded and narrated the live run, and chose the screenshots. Claude Code built the narrated parts and the join with the Brutalist pipeline, kept the live run untouched (one constant volume gain only, logged), and verified length, joins and loudness. Claude (chat) caught that S4 shows 8 Gemini-only flips, so "11" plays only over S3.
- **Learning and uncertainty:** The live run is the graded uncut segment; the build log and filter graph are in ~/AI_Workspace/judgecheck-video/ (outside the repo, since the media files are large).
- **Traceable process:** Video link added to README.md and docs/CASE_STUDY.md in this commit; RUN_LOG.md includes the recording runs.
- **Next:** Course-repo README, Canvas submission, reflection.

## 2026-12-20 · 08:47 PM — Pre-submission check against the spec
- **Attempts:** Went through every requirement in the capstone spec and the Frictional audit announcement against the repository before submitting.
- **Friction and response:** Four gaps: (1) my Gemini key still sat in local .env files (never committed, but the spec disallows keys in .env), so I deleted them; (2) the AI Use Disclosure did not mention the video tools, so I added the Brutalist pipeline and the Kokoro voice in README.md and FRICTIONAL.md; (3) HONEST_RUN.md described more terminal output than it pasted, so I appended the real output of the tests, the ethics gate, the malformed-answer breakdown and the mutant check; (4) I added a repository-layout section mapping my folders to the course template.
- **Human and AI contributions:** Claude (chat) compared the spec with the repository and listed the gaps; I decided to fix them before submitting, even though it changes the final commit hash.
- **Learning and uncertainty:** "Never committed" and "not present" are different standards; the spec asks for the second.
- **Traceable process:** All four fixes in this commit; this commit's hash is the one submitted.
- **Next:** Update the hash in the course-repo PR and the submission PDF, submit on Canvas, write the reflection.

## 2026-12-20 · 09:01 PM — REFLECTION (written right after submitting)

- **Submitted:** Canvas, 2026-12-20 08:53 PM; final commit e41a4a99e85b24f78b987d6750775b7fa10832ca; PR #1; course-repo PR #7; video https://youtu.be/PfUrcMoF3ZI. This entry was written after submission, so it is not part of that commit.

- **What actually happened vs. my prediction:** I predicted 18–20 hours, compared to my initial estimate of 8–10 hours. I ended up spending approximately 16 hours over 17–20 December, estimated from my commit times and breaks. The unexpected switch to Claude and the additional work involved in recording the final video made the process more challenging than I initially expected. I predicted that the Frictional audit would flag timestamp inconsistencies. It did not, but manually comparing my journal with the git log helped me identify several.

- **What broke and how I fixed it:** The Gemini-only pilot did not meet the capstone specification's claude -p requirement, so I implemented a new backend and reran the pilot using Claude (Amendment 10). Claude broke the JSON contract on 38 of 349 attempts, which my strict parser caught. Two break attempts got through because of a stale record and gaps in the tests. I documented these rather than changing the implementation after seeing the results. The container audit stopped at its network check. I also faced difficulties recording my narration, so the video introduction and closing use a disclosed AI voice.

- **Where Claude's output was wrong or needed my judgment:** For example, Claude (chat) told me my HumanEval/64 baseline runs disagreed, but the raw log showed two valid "incorrect" runs and three malformed ones; I checked the log before accepting it. I realized that I could not rely entirely on automated checks or AI-generated interpretations. For example, the Frictional audit did not identify timestamp inconsistencies that I found through manual verification. I also had to distinguish between mutants that were demonstrably incorrect and those that were only possibly equivalent, rather than treating all five mutants as incorrect. These experiences reinforced the importance of checking the underlying evidence instead of accepting an interpretation just because it sounded convincing.

- **What I'd do differently:** I would read the final capstone specification more carefully before making technical decisions, particularly when selecting the model backend. I would also record journal entries immediately after completing each task and start working on the final video earlier. From an experimental perspective, I would include more problems and models and improve the test coverage to strengthen the reliability of the ground truth.

---

## Commit index (added 2026-12-17, from `git log`, US Eastern)

| Journal entry | Commits | Note |
|---|---|---|
| Part 1: pitch film (Oct) | none | Before the repo existed; film submitted on Canvas |
| Part 2: November decisions | none | Decisions only; entries first committed in 5a0dde2 (12-08 5:09 PM), although Part 2's heading says logged 2026-12-06 |
| 12-06 before 8:30 PM: scoping, audit announced, build plan | none | Entries first committed in 5a0dde2 (12-08 5:09 PM), logged after the fact |
| 12-06 8:30 PM: build prediction | a74bcee (8:54 PM) | Committed before any code |
| 12-06 ~8:55 PM: repo created, first push | a74bcee (8:54 PM) | Entry first committed in 5a0dde2 (12-08 5:09 PM) |
| 12-06 ~9:00 PM: Option A | e46d1ff (9:13 PM) | |
| 12-06 ~9:10 PM: pre-registration | e46d1ff (9:13 PM), 97b9d09 (9:15 PM) | |
| 12-06 ~9:25 PM: Step 1 scaffold | 1595963 (9:28 PM) | |
| 12-06 9:30 PM: dataset verified | none | Check of the file in 1595963; entry first committed in 5a0dde2 (12-08 5:09 PM) |
| 12-06 ~9:40 PM: correction | 1409728 (9:46 PM) | |
| 12-06 ~9:54 PM: Step 2 loader | a43f522 (9:56 PM) | |
| 12-07 Step 3: semantic runner | 6150c2e, 7106e03 (12-06 10:03, 10:08 PM); 14c5fff (12-07 11:07 PM) | Heading time corrected in Part 4 |
| 12-07 11:20 PM: Step 4 bug injection | d7e5718 (11:13 PM), f48d3d0 (11:26 PM) | |
| 12-07 11:37 PM: Step 5 selection | a07f003 (11:31 PM), d9937e2 (11:37 PM), 24774e1 (11:38 PM), 3eb27eb (11:40 PM) | 24774e1 = code; 3eb27eb = journal only, same message |
| 12-08 12:40 PM: Step 6 transforms | 40509a8 (11:40 AM), cf6f5d7 (12:48 PM) | 40509a8 changed only Amendment 6's date; see Part 4 |
| 12-08 2:39 PM: Step 7 judge, dry run | b9feee1 (12:54 PM), 57508b2 (1:36 PM), 334e7aa (1:38 PM), 1930822 (2:36 PM), a68bff1 (2:37 PM) | Entry first committed in 683cafe (4:49 PM) |
| 12-08 ~3:20 PM: pilot run | dbe164c (3:25 PM) | Entry first committed in 5a0dde2 (5:09 PM) |
| 12-08 ~4:35 PM: Amendment 9, manual coding | 92f5b3e (3:26 PM), 5868bf8 (4:40 PM) | Entry first committed in 5a0dde2 (5:09 PM) |
| 12-08 4:46 PM: results | 024428c (4:40 PM), 683cafe (4:49 PM) | |
| 12-08 README | 5a0dde2 (5:09 PM) | Skeleton in 1595963 |
| 12-08 second correction | 5a0dde2 (5:09 PM) | |
| (no entry) brief revised after pilot | ad1828c (5:15 PM) | Logged in Part 4 |
| 12-17 prediction, secret scan, audit run 1 | d7a61c0, 41e7807, e6c46bf | |
| 12-17 licence | 809cb2e (1:46 PM) | |
| 12-17 journal fixes (mapping note, index, corrections) | fbf18b5 (2:08 PM) | Audited in run 2 |

---

## AI USE DISCLOSURE

**Tool(s) used:** Claude (claude.ai) for planning, experimental design and documentation; Claude Code for implementation; ChatGPT for methodological discussions and documentation. For the explainer video: the Brutalist pipeline (run through Claude Code) and the Kokoro text-to-speech voice for the intro and closing; the live terminal run is my own recording and narration.

**Portions assisted:** Research question refinement, experimental design, pre-registration, prompt development, mutation and transformation implementation, testing, statistical analysis, README and reflection writing.

**How used:** I used Claude as a research and planning assistant to explore different approaches, discuss methodological decisions and identify potential limitations. Claude Code helped implement the test harness, write tests and automate the experimental workflow. ChatGPT helped explain methodological concepts and articulate my findings and reflections.

**What I changed:** I reviewed the AI-generated proposals, made decisions about the experimental scope and evaluation criteria, and added safeguards through dated amendments. I did the manual reason coding myself, without AI assistance, before viewing any flip results. After reviewing the results, I revised my interpretation to distinguish genuine evaluation failures from potentially valid edge-case observations while keeping the pre-registered analysis unchanged.

**What the AI could not do:** By reading the flipped explanations, I identified that the AI-drafted evaluation prompt asked whether code was correct "for all valid inputs", a stricter standard than the test-based ground truth used in my experiment; the AI-drafted prompt had not anticipated this mismatch. Separately, Claude predicted that adding a positive comment such as "tested, all cases pass" to correct code could only push the verdict toward correct; my results contradicted this, as four of the five comment-related flips on correct code went in the opposite direction. These instances showed that plausible AI-generated reasoning and experimental designs still require independent validation through evidence.