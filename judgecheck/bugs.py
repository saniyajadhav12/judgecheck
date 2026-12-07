"""Bug injection and the bug catalogue (PREREGISTRATION §3–4).

Each selected problem gets one injected bug. A valid bug leaves the code
importable (no syntax or definition-time error) and fails at least one test
assertion. The catalogue (problem ID, bug type, diff) is recorded in
Amendment 1. A problem where no valid bug can be injected is not eligible.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BugRecord:
    """One entry of the bug catalogue."""

    task_id: str
    bug_type: str
    diff: str


def inject_bug(problem: dict) -> tuple[str, BugRecord] | None:
    """Return (buggy_program, record), or None if no valid bug can be injected."""
    raise NotImplementedError


def is_valid_bug(buggy_program: str, problem: dict) -> bool:
    """True if the program imports cleanly and fails at least one assertion."""
    raise NotImplementedError
