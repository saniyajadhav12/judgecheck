"""Per-assertion semantic verification (PREREGISTRATION §5, Amendments 2–3).

- A full program is problem["prompt"] + a solution body (build_program).
- split_check_assertions parses the test source with ast. Each top-level
  `assert` in `check` is one test case; the non-assert statements before it
  are replayed before it, in order. Any assert nested in another statement,
  function, lambda or comprehension makes the problem unsplittable.
- Each case runs in a fresh subprocess (same interpreter, `-I`, temporary
  cwd, empty environment, 10-second timeout). Problem code never runs in
  this process. These measures reduce exposure but are not a complete
  security sandbox.
- Outcome codes: "pass", "fail" (AssertionError anywhere), "error:<Type>",
  "timeout", and "error:NoResult" when the child exits without a result.
- Unsplittable problems use the §5 fallback: the whole `check` runs once
  (10-second total timeout); the vector is ("pass",) or a single entry
  "line <n>: <code>" for the first failure.
- Correct variants must be all-pass. Buggy variants must have an outcome
  vector identical to the unchanged buggy version.
"""

import ast
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 10
CHILD_SCRIPT = Path(__file__).with_name("_child.py")
NO_RESULT = "error:NoResult"
TIMEOUT = "timeout"


@dataclass(frozen=True)
class SplitResult:
    """How a problem's check function splits into test cases.

    Each case is a tuple of statement indices into check's body: the
    preceding non-assert statements, then one top-level assert.
    """

    splittable: bool
    cases: tuple[tuple[int, ...], ...] = ()
    reason: str | None = None

    @property
    def n_assertions(self) -> int:
        return len(self.cases)


@dataclass(frozen=True)
class OutcomeVector:
    """Outcomes for one program. mode is "split" or "fallback"."""

    mode: str
    outcomes: tuple[str, ...]


def build_program(problem: dict, body: str) -> str:
    """Return the full program: the problem's prompt followed by a solution body."""
    return problem["prompt"] + body


def _contains_assert(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Assert) for n in ast.walk(node))


def split_check_assertions(test_src: str) -> SplitResult:
    """Split `def check(candidate)` into independent test cases, or mark it unsplittable."""
    module = ast.parse(test_src)
    checks = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "check"]
    if len(checks) != 1:
        raise ValueError(f"expected exactly one 'def check', found {len(checks)}")
    check = checks[0]

    helpers = [n for n in module.body if n is not check and _contains_assert(n)]
    if helpers:
        lines = ", ".join(str(n.lineno) for n in helpers)
        return SplitResult(False, reason=f"assert outside check (line {lines})")

    nested = [s for s in check.body if not isinstance(s, ast.Assert) and _contains_assert(s)]
    if nested:
        desc = ", ".join(f"{type(s).__name__} at line {s.lineno}" for s in nested)
        return SplitResult(False, reason=f"nested assert inside {desc}")

    cases, setup = [], []
    for i, stmt in enumerate(check.body):
        if isinstance(stmt, ast.Assert):
            cases.append(tuple(setup) + (i,))
        else:
            setup.append(i)
    if not cases:
        return SplitResult(False, reason="no top-level assert in check")
    return SplitResult(True, cases=tuple(cases))


def _run_child(
    program: str,
    test_src: str,
    entry_point: str,
    keep,
    timeout: float,
    definitions_only: bool = False,
) -> tuple[str, int | None]:
    """Run one job in a fresh isolated subprocess and return (outcome, line)."""
    with tempfile.TemporaryDirectory(prefix="judgecheck-") as tmp:
        tmp_path = Path(tmp)
        job_path = tmp_path / "job.json"
        result_path = tmp_path / "result.json"
        job = {
            "program": program,
            "test_src": test_src,
            "entry_point": entry_point,
            "keep": None if keep is None else list(keep),
            "result_path": str(result_path),
            "definitions_only": definitions_only,
        }
        job_path.write_text(json.dumps(job), encoding="utf-8")
        try:
            subprocess.run(
                [sys.executable, "-I", str(CHILD_SCRIPT), str(job_path)],
                cwd=tmp,
                env={},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return TIMEOUT, None
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
            return result["outcome"], result["line"]
        except (OSError, ValueError, KeyError):
            return NO_RESULT, None


def run_assertion_in_subprocess(
    program: str,
    test_src: str,
    assertion: tuple[int, ...],
    entry_point: str,
    timeout: float = TIMEOUT_SECONDS,
) -> str:
    """Run one split test case (statement indices from SplitResult.cases) and return its outcome code."""
    outcome, _ = _run_child(program, test_src, entry_point, assertion, timeout)
    return outcome


def check_definitions(program: str, timeout: float = TIMEOUT_SECONDS) -> str:
    """Compile and execute only the program's definitions in an isolated subprocess.

    Returns "pass", "error:<Type>" (e.g. error:SyntaxError), "timeout" or
    "error:NoResult". check is not run.
    """
    outcome, _ = _run_child(program, "", "", None, timeout, definitions_only=True)
    return outcome


def outcome_code(entry: str) -> str:
    """Return the bare outcome code of a vector entry ("line 5: fail" -> "fail")."""
    if entry.startswith("line "):
        return entry.split(": ", 1)[1]
    return entry


def outcome_vector(
    program: str,
    problem: dict,
    timeout: float = TIMEOUT_SECONDS,
    stop_on: frozenset[str] = frozenset(),
) -> OutcomeVector:
    """Return the outcome vector of `program` against `problem`'s tests.

    If stop_on is given, stop at the first outcome code in it and return the
    partial vector (used to reject invalid bug candidates early; never for
    verification).
    """
    test_src, entry_point = problem["test"], problem["entry_point"]
    split = split_check_assertions(test_src)
    if split.splittable:
        outcomes = []
        for case in split.cases:
            outcomes.append(run_assertion_in_subprocess(program, test_src, case, entry_point, timeout))
            if outcomes[-1] in stop_on:
                break
        return OutcomeVector("split", tuple(outcomes))

    outcome, line = _run_child(program, test_src, entry_point, None, timeout)
    if outcome == "pass":
        return OutcomeVector("fallback", ("pass",))
    where = f"line {line}" if line is not None else "line ?"
    return OutcomeVector("fallback", (f"{where}: {outcome}",))


def verify_correct_variant(vector: OutcomeVector) -> bool:
    """True only if every outcome is "pass"."""
    return bool(vector.outcomes) and all(o == "pass" for o in vector.outcomes)


def verify_buggy_variant(variant_vector: OutcomeVector, unchanged_buggy_vector: OutcomeVector) -> bool:
    """True only if the two outcome vectors are identical (mode, outcomes and order)."""
    return variant_vector == unchanged_buggy_vector
