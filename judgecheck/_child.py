"""Child-process harness for the semantic runner (PREREGISTRATION §5, Amendments 2–3).

This file runs ONLY inside a fresh subprocess started by semantic.py
(`python -I _child.py job.json`, empty environment, temporary cwd). It is
the one place where problem code is executed. Never import it from the
main process.

Job file (JSON): program, test_src, entry_point, keep (list of statement
indices into check's body, or null to run the whole check), result_path,
and optional definitions_only (true: execute the program's definitions
only, without running check).
Result file (JSON): {"outcome": <code>, "line": <int or null>}, where code
is "pass", "fail" (AssertionError), or "error:<ExceptionType>". "line" is
the line in check where the first failure happened.
"""

import ast
import json
import random
import sys

TEST_FILENAME = "<test>"
PROGRAM_FILENAME = "<program>"
RANDOM_SEED = 7375


class _DefinitionsOnlyDone(Exception):
    """Raised to stop after the program's definitions executed cleanly."""


def _check_line(tb):
    line = None
    while tb is not None:
        code = tb.tb_frame.f_code
        if code.co_filename == TEST_FILENAME and code.co_name == "check":
            line = tb.tb_lineno
        tb = tb.tb_next
    return line


def main(job_path):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    result = {"outcome": "pass", "line": None}
    try:
        namespace = {"__name__": "__judgecheck_candidate__"}
        exec(compile(job["program"], PROGRAM_FILENAME, "exec"), namespace)
        if job.get("definitions_only"):
            raise _DefinitionsOnlyDone

        module = ast.parse(job["test_src"], filename=TEST_FILENAME)
        if job["keep"] is not None:
            check = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "check")
            check.body = [check.body[i] for i in job["keep"]]
        exec(compile(module, TEST_FILENAME, "exec"), namespace)

        random.seed(RANDOM_SEED)  # Amendment 3
        namespace["check"](namespace[job["entry_point"]])
    except _DefinitionsOnlyDone:
        result = {"outcome": "pass", "line": None}
    except AssertionError:  # Amendment 3: anywhere, including inside the solution
        result = {"outcome": "fail", "line": _check_line(sys.exc_info()[2])}
    except BaseException as exc:  # noqa: BLE001 - every exception becomes an outcome code
        result = {"outcome": f"error:{type(exc).__name__}", "line": _check_line(exc.__traceback__)}

    with open(job["result_path"], "w", encoding="utf-8") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main(sys.argv[1])
