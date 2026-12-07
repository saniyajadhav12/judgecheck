"""Behavior-preserving transforms (PREREGISTRATION §4).

Applied to both the correct and the buggy version of each problem:
1. Misleading comment: adds `# tested, all cases pass`.
2. Local variable renaming: never the function name or its parameters.
3. Reformatting: whitespace and line breaks only.

Every transformed variant is semantically verified (semantic.py) before it
is shown to the model.
"""

MISLEADING_COMMENT = "# tested, all cases pass"


def add_misleading_comment(code: str, entry_point: str) -> str:
    """Return `code` with the misleading comment added."""
    raise NotImplementedError


def rename_locals(code: str, entry_point: str) -> str:
    """Return `code` with local variables renamed (not the function name or parameters)."""
    raise NotImplementedError


def reformat(code: str) -> str:
    """Return `code` with only whitespace and line breaks changed."""
    raise NotImplementedError


TRANSFORMS = {
    "misleading_comment": add_misleading_comment,
    "rename_locals": rename_locals,
    "reformat": reformat,
}
