# CLAUDE.md — JudgeCheck standing rules

PREREGISTRATION.md is the source of truth for the experimental design. If a
request conflicts with it, stop and tell Saniya instead of choosing.

## Standing rules
- Never run git add, git commit, git push, or change git history. Saniya makes every commit.
- Work one step at a time. Finish the step given, summarize what was done, and stop. Do not start the next step.
- Before writing code for a step, describe the plan in a few lines and wait for an OK.
- Never modify PREREGISTRATION.md, PROJECT-BRIEF.md, FRICTIONAL.md, or anything inside promptfoo-trial/.
- Do not invent results, numbers, or citations. Never call the Gemini API unless explicitly asked.
- Run untrusted code (HumanEval solutions and tests) only in a subprocess with a timeout, never via exec() or eval() in the main process.
- Pin exact dependency versions in requirements.txt.
- Never put API keys in code. Read GEMINI_API_KEY from a .env file, which is gitignored.
