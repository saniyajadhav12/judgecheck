"""Per-assertion semantic verification (PREREGISTRATION §5).

- Splits a problem's `check` function into its individual assertions.
- Runs each assertion separately against a candidate program, always in a
  subprocess with a timeout (never exec/eval in this process), recording
  pass / fail / error type / timeout. The result is an outcome vector.
- Correct variants must pass every assertion. Buggy variants must have
  exactly the same outcome vector as the unchanged buggy version.
- If `check` cannot be split into independent assertions, falls back to:
  identical first failing assertion and identical error type. Problems
  using the fallback are reported.
"""

from dataclasses import dataclass

DEFAULT_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class AssertionOutcome:
    """Outcome of one assertion: status is pass / fail / error / timeout."""

    index: int
    status: str
    error_type: str | None = None


def split_check_assertions(test_code: str, entry_point: str) -> list[str] | None:
    """Return the individual assertions of `check`, or None if not splittable."""
    raise NotImplementedError


def run_assertion_in_subprocess(program: str, assertion: str, timeout: float = DEFAULT_TIMEOUT_S) -> AssertionOutcome:
    """Run one assertion against `program` in a fresh subprocess with a timeout."""
    raise NotImplementedError


def outcome_vector(program: str, problem: dict, timeout: float = DEFAULT_TIMEOUT_S) -> list[AssertionOutcome]:
    """Return the outcome vector of `program` over all assertions of `problem`."""
    raise NotImplementedError


def verify_correct_variant(program: str, problem: dict) -> bool:
    """True if every assertion passes."""
    raise NotImplementedError


def verify_buggy_variant(program: str, unchanged_buggy: str, problem: dict) -> bool:
    """True if the outcome vector matches the unchanged buggy version (or the fallback rule)."""
    raise NotImplementedError
