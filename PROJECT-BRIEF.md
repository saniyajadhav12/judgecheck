# PROJECT-BRIEF — JudgeCheck

**Author:** Saniya Jadhav · **Course:** INFO 7375 Computational Skepticism for AI · **Date:** October 2026
**Target role:** [CONFIRM: Software Engineer — SDET / AI evaluation / backend]

## 1. What is it?
JudgeCheck will be a test harness that catches when an AI code reviewer changes its verdict for reasons that should not matter, and misses changes that should.

When it is done, it will be a **GitHub repository** with a Python CLI, a results table (CSV + README summary), and a written failure analysis. It will run on HumanEval, a public set of 164 Python problems that each come with their own tests.

## 2. Why would anyone care?
Teams are starting to let AI approve or reject code. If a comment saying `# tested, all cases pass` can turn a "no" into a "yes," that reviewer can be fooled by text that does not change what the code does.

JudgeCheck will show an engineering lead how often a given model is fooled by meaningless changes and how often it misses real bugs, before they rely on it.

**Alternatives I looked at:** [FILL IN after checking, e.g. promptfoo, DeepEval, CodeRabbit, GitHub Copilot code review — one sentence each on what it does and what it does not do. Only claim differences you confirmed yourself.]

**What is different:** JudgeCheck will check automatically, by rerunning each problem's tests, that every "harmless" change really is harmless. That way a verdict flip can be blamed on the model, not on a change that quietly broke the code.

## 3. Who opens it, and what do they do?
**Reader:** a hiring manager or engineer for an SDET, AI-evaluation, or backend role.
**First 60 seconds:** they will open the README, see one table of flip rates per transformation, and one concrete example of a verdict that flipped, with the model's stated reason next to it.

## 4. What does it prove about me?
- **Verification:** every transformed program will be re-tested before it is shown to the model.
- **Evaluation design:** invariance tests (changes that should not flip the verdict) and sensitivity tests (injected bugs that should flip it), plus a baseline for model randomness.
- **Prompt contracts:** the model must answer in strict JSON (`verdict`, `confidence`, `reason`), and malformed answers will be rejected and counted.
- **Explanation checking:** the harness will compare the model's stated reason with what actually caused the flip, to find explanations that sound right but are not.

**Evidence a reviewer will be able to check:** the repo, the test suite, the raw result files, and a rerun command.

## 5. In, out, first
- **In:** Python functions from HumanEval; 4–6 transformations; one or two LLMs on free tiers.
- **Out (deliberately):** JudgeCheck will **not** review real pull requests or whole repositories, and it will not include agent loops or source grounding. It tests one narrow judgment: "Is this function correct?"
- **First piece to run:** one script on 20 problems with 3 transformations, writing a CSV. Someone will know it ran because the CSV exists and the semantic-check tests pass.

## 6. What could sink it?
**Risk:** the model may give different verdicts on the *same* unchanged input. If so, I would wrongly blame my transformations for random noise.
**What I will do:** run every unchanged input 3–5 times first, report that baseline flip rate, and count a transformation as an effect only if it flips verdicts clearly more often than the baseline.

**Other limitations:** free-tier rate limits (I will start with a subset and spread runs over days), and HumanEval problems are short, so results may not carry over to large real codebases. I will state this in the write-up.

**Prior work:** research has already shown that LLM judges have biases (for example, toward position and length). I am not claiming to discover that; I am applying the idea to code-correctness verdicts with an automatic semantic check.

## 7. Why this project?
[EDIT TO BE TRUE FOR YOU]
- **Skills I already have:** Python, unit testing, software engineering practice. *Evidence:* [e.g., testing work at Capgemini / SS&C Intralinks; Pytest in Plotline].
- **Skills that are new to me:** metamorphic testing, designing LLM evaluations, measuring model nondeterminism, checking explanation faithfulness.
- **Honest reason:** mostly learning, built on a foundation I already have.

---

## Exists today
- This brief and the pitch film.
- [If done: one dated screenshot of a manual Claude test, same buggy function with and without `# tested, all cases pass`.]

## Will exist
- The JudgeCheck repository and Python CLI
- Transformation and bug-injection modules, with semantic-check tests
- Baseline-randomness runs and results CSVs
- JSON prompt contract and malformed-output handling
- Explanation-vs-cause analysis
- README results table and written failure analysis
