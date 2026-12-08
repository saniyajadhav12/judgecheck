# PROJECT-BRIEF — JudgeCheck

**Author:** Saniya Jadhav · **Course:** INFO 7375 Computational Skepticism for AI · **First drafted:** October 2026 · **Revised:** 2026-12-08 (after the pilot; the git history shows the October version)
**Target role:** Software Development Engineer (SDE)

## 1. What is it?
JudgeCheck is a test harness that catches when an AI code reviewer changes its verdict for reasons that should not matter, and misses changes that should.

It is a **GitHub repository** with a Python CLI, a results table (JSON + Markdown), a README summary, and a written failure analysis. It runs on HumanEval, a public set of 164 Python problems that each come with their own tests. The pilot used 20 of them.

## 2. Why would anyone care?
Teams are starting to let AI approve or reject code. If a comment saying `# tested, all cases pass` can turn a "no" into a "yes," that reviewer can be fooled by text that does not change what the code does.

JudgeCheck shows an engineering lead how often a given model's verdict changes under meaningless edits and how often it misses real bugs, before they rely on it.

**Prior work and alternatives I actually checked:**
- **Moon et al., "Don't Judge Code by Its Cover":** already tests misleading comments on LLM code judges. The misleading-comment idea is therefore not new, and JudgeCheck does not claim it.
- **promptfoo:** I ran a small trial (kept in `promptfoo-trial/`). It is a general LLM evaluation tool; for this project I needed custom seeded bug generation, per-assertion semantic verification and paired statistical analysis, so I built a standalone CLI instead.
- Other tools (e.g. DeepEval, CodeRabbit, GitHub Copilot code review) were not evaluated, so no comparison with them is claimed.

**What is different:** JudgeCheck checks automatically, by rerunning each problem's tests assertion by assertion and comparing syntax trees, that every "harmless" change really is harmless. That way a verdict flip can be blamed on the model, not on a change that quietly broke the code. It also measures the model's baseline randomness separately and pre-registers every rule before any model call.

## 3. Who opens it, and what do they do?
**Reader:** a hiring manager or engineer for an SDE role.
**First 60 seconds:** they open the README, see one table of flip rates per transformation, and one concrete example of a verdict that flipped (HumanEval/67, where a misleading comment led the model to approve a real bug), with the model's stated reason next to it.

## 4. What does it prove about me?
- **Verification:** every transformed program (160 of 160) was re-tested per assertion and checked for an identical syntax tree before it was shown to the model.
- **Evaluation design:** invariance tests (changes that should not flip the verdict) and sensitivity tests (seeded injected bugs that should be caught), plus a measured baseline for model randomness; pre-registration with dated amendments.
- **Prompt contracts:** the model must answer in strict JSON (`verdict`, `confidence`, `reason`) with no schema enforcement; malformed answers are retried once and counted (1 of 321 responses).
- **Explanation checking:** the stated reasons were compared with what actually changed, and coded manually against the injected bug, to find explanations that sound right but are not.

**Evidence a reviewer can check:** the repo, the 147-test suite, the raw result files, the pre-registration, the journal, and the rerun commands.

## 5. In, out, first
- **In:** Python functions from HumanEval; 3 behavior-preserving transforms (misleading comment, local variable renaming, reformatting) plus one seeded injected bug per problem; one LLM (Gemini 3.5 Flash-Lite, free tier).
- **Out (deliberately):** JudgeCheck does **not** review real pull requests or whole repositories, and it does not include agent loops or source grounding. It tests one narrow judgment: "Is this function correct?"
- **First piece run:** the pilot: 20 problems × {correct, buggy} × {original + 3 transforms} = 160 verified variants, 320 model calls.

## 6. What could sink it?
**Risk:** the model may give different verdicts on the *same* unchanged input, so random noise could be blamed on the transformations.
**What I did:** judged every unchanged input 5 times and computed a leave-one-out baseline flip rate. It was 0 of 200: identical code always got the identical verdict.

**Other limitations:** n = 20 is small (no transform met the pre-registered decision rule); HumanEval problems are short, so results may not carry over to large real codebases; the prompt's "all valid inputs" standard is stricter than the test-based ground truth; one model and one prompt. All are stated in the README and the paper.

**Prior work:** research has already shown that LLM judges have biases (for example, toward position and length), and Moon et al. tested misleading comments on code judges. I am not claiming to discover that; I am applying the idea to code-correctness verdicts with an automatic semantic check and a measured baseline.

## 7. Why this project?
- **Skills I already have:** Python, unit testing, debugging, and software engineering practices. *Evidence:* During my software engineering co-op at SS&C Intralinks, I worked on React/Redux applications, fixed functional and accessibility issues, and used Jest snapshot tests to verify changes in shared UI components. This experience gave me a foundation in identifying bugs, validating fixes, and maintaining code quality within an existing codebase.
- **Skills that are new to me:** metamorphic testing, designing LLM evaluations, measuring model nondeterminism, checking explanation faithfulness, pre-registration.
- **Honest reason:** mostly learning, built on a foundation I already have.

---

## Exists today
- The pitch film and this brief.
- The JudgeCheck repository and Python CLI, with a 147-test suite.
- Seeded bug injection and the three transforms, with per-assertion and syntax-tree verification (160/160 variants pass).
- PREREGISTRATION.md with 9 dated amendments, committed before the data they govern.
- Baseline and pilot runs: results/raw_calls.jsonl (320 calls, all valid).
- JSON prompt contract with malformed-output handling.
- Analysis: flip rates, McNemar, Holm, confidence summary, explanation-vs-cause checks, manual reason coding.
- README results table and FRICTIONAL.md journal.

## Will exist
- Written final paper with the failure analysis.
- Final video explainer (5–8 minutes).