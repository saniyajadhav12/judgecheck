"""Tests for seeded mutation bug injection (§4, Amendment 4).

All problems here are hand-written; inject_bug is never run on a real
HumanEval problem in the tests, so no catalogue bug is chosen by a test.
"""

import json
import random
from pathlib import Path

import pytest

from judgecheck import bugs, cli, data, semantic

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "HumanEval.jsonl.gz"


def cands(body, prompt="def f(x):\n"):
    return bugs.generate_candidates(prompt, body)


def summary(body, prompt="def f(x):\n", operator=None):
    return [
        (c.operator, c.apply(body))
        for c in cands(body, prompt)
        if operator is None or c.operator == operator
    ]


# --- one test per operator -------------------------------------------------

def test_comparison_boundary():
    got = summary("    return x < 1 and x >= 0\n", operator="comparison_boundary")
    assert sorted(b for _, b in got) == sorted([
        "    return x <= 1 and x >= 0\n",
        "    return x < 1 and x > 0\n",
    ])


def test_off_by_one_digits_and_negative():
    got = {b for _, b in summary("    return x[0] - 2\n", operator="off_by_one")}
    assert got == {"    return x[1] - 2\n", "    return x[-1] - 2\n", "    return x[0] - 3\n", "    return x[0] - 1\n"}


def test_off_by_one_minus_n_changes_only_n():
    got = {b for _, b in summary("    return -2\n", operator="off_by_one")}
    assert got == {"    return -3\n", "    return -1\n"}


def test_off_by_one_excludes_booleans():
    assert summary("    return True\n", operator="off_by_one") == []


def test_arithmetic_swap_binary_and_augmented():
    body = "    y = x + 1\n    y -= 2\n    return -y\n"
    got = {b for _, b in summary(body, operator="arithmetic_swap")}
    assert got == {"    y = x - 1\n    y -= 2\n    return -y\n", "    y = x + 1\n    y += 2\n    return -y\n"}


def test_boolean_swap_one_candidate_per_token():
    got = {b for _, b in summary("    return x and x and x\n", operator="boolean_swap")}
    assert got == {"    return x or x and x\n", "    return x and x or x\n"}


def test_negation_forms():
    body = "    if not x:\n        return 1 if x is not None else 2\n    while x not in []:\n        pass\n"
    got = {b for _, b in summary(body, operator="negation")}
    assert "    if x:\n        return 1 if x is not None else 2\n    while x not in []:\n        pass\n" in got
    assert "    if not x:\n        return 1 if x is None else 2\n    while x not in []:\n        pass\n" in got
    assert "    if not x:\n        return 1 if x is not None else 2\n    while x in []:\n        pass\n" in got
    assert "    if not (not x):\n        return 1 if x is not None else 2\n    while x not in []:\n        pass\n" in got
    assert "    if not x:\n        return 1 if not (x is not None) else 2\n    while x not in []:\n        pass\n" in got
    assert "    if not x:\n        return 1 if x is not None else 2\n    while not (x not in []):\n        pass\n" in got
    assert len(got) == 6


def test_negation_excludes_comprehension_filters_and_asserts():
    body = "    assert x\n    return [y for y in x if y]\n"
    assert summary(body, operator="negation") == []


def test_negation_wrap_inserts_only_not_and_parens():
    got = {b for _, b in summary("    if(x):\n        return 1\n    return 0\n", operator="negation")}
    assert got == {"    if(not (x)):\n        return 1\n    return 0\n"}
    # HumanEval/111 pattern: no space is added, so the candidate does not compile.
    body = "    if(x) and x:\n        return 1\n    return 0\n"
    got = {b for _, b in summary(body, operator="negation")}
    assert got == {"    ifnot ((x) and x):\n        return 1\n    return 0\n"}


def test_non_compiling_wrap_is_rejected_as_definition_error():
    body = "    if(x) and x:\n        return 1\n    return 0\n"
    (cand,) = [c for c in cands(body) if c.operator == "negation"]
    p = problem(body, test_src="def check(candidate):\n    assert candidate(1) == 1\n")
    ok, reason, vec = bugs.is_valid_bug(semantic.build_program(p, cand.apply(body)), p)
    assert (ok, reason, vec) == (False, "definition error:SyntaxError", None)


def test_constant_swap():
    got = {b for _, b in summary("    return True or False\n", operator="constant_swap")}
    assert got == {"    return False or False\n", "    return True or True\n"}


# --- scope and minimal edit ------------------------------------------------

def test_prompt_and_prompt_helpers_never_mutated():
    prompt = (
        "def helper(a, b=1):\n"
        "    return a < b and True\n"
        "\n"
        "def f(x, y=0):\n"
        '    """Docstring with 3 < 4."""\n'
    )
    body = "    return helper(x)\n"
    assert cands(body, prompt) == []


def test_nested_function_and_lambda_in_body_are_mutated():
    body = "    def g(y):\n        return y + 1\n    h = lambda z: z < 2\n    return g(x) and h(x)\n"
    ops = {c.operator for c in cands(body)}
    assert {"arithmetic_swap", "comparison_boundary", "off_by_one", "boolean_swap"} <= ops


def test_minimal_edit_on_all_canonical_bodies():
    """Parse only: every candidate keeps the prompt, changes only its spans, and is AST-verified."""
    for r in data.load_humaneval(DATA_PATH):
        body = r["canonical_solution"]
        for c in bugs.generate_candidates(r["prompt"], body):
            mutated = c.apply(body)
            assert mutated != body
            first = min(e[0] for e in c.edits)
            last = max(e[1] for e in c.edits)
            assert mutated[:first] == body[:first]
            assert mutated[len(mutated) - (len(body) - last):] == body[last:]


def test_verify_rejects_a_wrong_splice():
    src = bugs._Source("def f(x):\n", "    return x + 1\n")
    wrong = bugs.Candidate("arithmetic_swap", 1, 13, "+", "-", ((13, 14, "*"),))
    idx = next(i for i, n in enumerate(bugs.ast.walk(src.tree)) if isinstance(n, bugs.ast.BinOp))

    def to_sub(n):
        n.op = bugs.ast.Sub()
        return n

    with pytest.raises(ValueError):
        bugs._verify(src, wrong, idx, to_sub)


# --- order -----------------------------------------------------------------

def test_candidate_order_is_sorted_then_seeded_shuffle():
    body = "    if x < 1 and x > 0:\n        return x + 2\n    return True\n"
    cs = cands(body)
    assert [c.sort_key for c in cs] == sorted(c.sort_key for c in cs)
    expected = sorted(cs, key=lambda c: c.sort_key)
    random.Random(7375 + 53).shuffle(expected)
    assert bugs.candidate_order("HumanEval/53", cs) == expected
    assert bugs.candidate_order("HumanEval/53", list(reversed(cs))) == expected
    assert bugs.candidate_order("HumanEval/54", cs) != expected


def test_problem_number():
    assert bugs.problem_number("HumanEval/53") == 53


# --- validity (runs hand-written programs in isolated subprocesses) -------

TEST_SRC = "def check(candidate):\n    assert candidate(1) == 2\n    assert candidate(5) == 6\n"


def problem(body, task_id="HumanEval/999", test_src=TEST_SRC):
    return {"task_id": task_id, "prompt": "def f(x):\n", "canonical_solution": body,
            "test": test_src, "entry_point": "f"}


def test_valid_bug_accepted_and_error_counts_as_failing():
    p = problem("    return x + 1\n")
    ok, reason, vec = bugs.is_valid_bug("def f(x):\n    return x - 1\n", p)
    assert ok and vec.outcomes == ("fail", "fail")
    ok, _, vec = bugs.is_valid_bug("def f(x):\n    return x / 0\n", p)
    assert ok and vec.outcomes == ("error:ZeroDivisionError",) * 2


def test_equivalent_mutant_rejected():
    p = problem("    return x + 1\n")
    assert bugs.is_valid_bug("def f(x):\n    return x + 1\n", p)[:2] == (False, "no failing outcome")


def test_definition_error_rejected():
    p = problem("    return x + 1\n")
    ok, reason, _ = bugs.is_valid_bug("def f(x):\n    return x + 1\nraise ImportError\n", p)
    assert not ok and reason == "definition error:ImportError"
    ok, reason, _ = bugs.is_valid_bug("def f(x):\n    return x +\n", p)
    assert not ok and reason == "definition error:SyntaxError"


def test_timeout_candidate_rejected_and_stops_early():
    p = problem("    return x + 1\n")
    ok, reason, vec = bugs.is_valid_bug("def f(x):\n    while True:\n        pass\n", p, timeout=1)
    assert not ok and reason == "timeout"
    assert vec.outcomes == ("timeout",)  # stopped after the first timeout


def test_noresult_candidate_rejected():
    p = problem("    return x + 1\n")
    ok, reason, _ = bugs.is_valid_bug("def f(x):\n    import os\n    os._exit(0)\n", p)
    assert not ok and reason == "error:NoResult"


def test_inject_bug_takes_first_valid_in_order():
    # Candidates: + -> -, 1 -> 2, 1 -> 0. All three change the result.
    p = problem("    return x + 1\n")
    result = bugs.inject_bug(p)
    first = bugs.candidate_order(p["task_id"], cands(p["canonical_solution"]))[0]
    assert result.bug is not None and result.n_candidates == 3 and result.n_tried == 1
    assert (result.bug.operator, result.bug.replacement) == (first.operator, first.replacement)
    assert result.bug.buggy_body == first.apply(p["canonical_solution"])
    assert result.bug.diff.startswith("--- HumanEval/999 canonical")


def test_inject_bug_skips_when_no_valid_candidate():
    # The only candidate (True -> False) changes a value the result never uses.
    p = problem("    unused = True\n    return x.__add__(x // x)\n")
    result = bugs.inject_bug(p)
    assert result.bug is None and result.skip_reason == "no valid candidate"
    assert result.n_tried == result.n_candidates == 1
    assert result.rejections == {"no failing outcome": 1}


def test_inject_bug_no_candidates():
    p = problem("    return x.__add__(x // x)\n")
    result = bugs.inject_bug(p)
    assert (result.bug, result.skip_reason, result.n_candidates) == (None, "no candidates", 0)


def test_cli_bugs_dry_pass(tmp_path):
    out = tmp_path / "bug_candidates.json"
    assert cli.main(["bugs", "--data", str(DATA_PATH), "--out", str(out)]) == 0
    payload = json.loads(out.read_text())
    assert payload["totals"]["problems"] == 164
    assert payload["shuffle_expression"] == bugs.SHUFFLE_EXPRESSION
