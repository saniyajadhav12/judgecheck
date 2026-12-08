"""Tests for the per-assertion semantic runner (§5, Amendments 2–3)."""

import json
import random
from pathlib import Path

import pytest

from judgecheck import cli, data, semantic

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "HumanEval.jsonl.gz"

PROMPT = "def f(x):\n"
TEST_SRC = """
METADATA = {}


def check(candidate):
    assert candidate(1) == 2
    base = 10
    assert candidate(base) == 11
    assert candidate(0) == 1
"""


def problem(test_src=TEST_SRC, prompt=PROMPT, entry_point="f"):
    return {"prompt": prompt, "test": test_src, "entry_point": entry_point}


def vector(body, **kw):
    p = problem(**kw)
    return semantic.outcome_vector(semantic.build_program(p, body), p)


@pytest.fixture(scope="module")
def humaneval():
    return data.load_humaneval(DATA_PATH)


@pytest.mark.slow
def test_all_canonical_solutions_pass(humaneval):
    failures = {}
    for r in humaneval:
        vec = semantic.outcome_vector(semantic.build_program(r, r["canonical_solution"]), r)
        if not semantic.verify_correct_variant(vec):
            failures[r["task_id"]] = vec
    assert failures == {}


def test_split_replays_setup_statements():
    split = semantic.split_check_assertions(TEST_SRC)
    assert split.splittable
    assert split.cases == ((0,), (1, 2), (1, 3))


def test_correct_solution_passes():
    vec = vector("    return x + 1\n")
    assert vec == semantic.OutcomeVector("split", ("pass", "pass", "pass"))
    assert semantic.verify_correct_variant(vec)


def test_wrong_solution_fails():
    vec = vector("    return x + 1 if x else 0\n")
    assert vec.outcomes == ("pass", "pass", "fail")
    assert not semantic.verify_correct_variant(vec)


def test_infinite_loop_times_out():
    p = problem()
    program = semantic.build_program(p, "    while True:\n        pass\n")
    case = semantic.split_check_assertions(p["test"]).cases[0]
    assert semantic.run_assertion_in_subprocess(program, p["test"], case, "f", timeout=1) == "timeout"


def test_exception_gives_error_code():
    vec = vector("    return 1 // 0\n")
    assert vec.outcomes == ("error:ZeroDivisionError",) * 3


def test_child_exit_without_result_is_noresult():
    vec = vector("    import os\n    os._exit(0)\n")
    assert vec.outcomes == ("error:NoResult",) * 3


def test_assertion_inside_solution_is_fail():
    vec = vector("    assert x > 5\n    return x + 1\n")
    assert vec.outcomes == ("fail", "pass", "fail")


def test_child_cannot_see_environment(monkeypatch):
    monkeypatch.setenv("JUDGECHECK_DUMMY_SECRET", "should-not-leak")
    test_src = "def check(candidate):\n    assert candidate() is None\n"
    body = "    import os\n    return os.environ.get('JUDGECHECK_DUMMY_SECRET')\n"
    vec = vector(body, test_src=test_src, prompt="def f():\n")
    assert vec.outcomes == ("pass",)


def test_random_is_seeded_7375():
    expected = random.Random(7375).random()
    test_src = f"import random\n\ndef check(candidate):\n    assert random.random() == {expected!r}\n"
    assert vector("    return None\n", test_src=test_src).outcomes == ("pass",)


NESTED_TEST = """
def check(candidate):
    assert candidate(0) == 1
    for i in range(3):
        assert candidate(i) == i + 1
"""


def test_nested_assert_is_unsplittable():
    split = semantic.split_check_assertions(NESTED_TEST)
    assert not split.splittable
    assert "For" in split.reason


def test_assert_in_helper_or_comprehension_is_unsplittable():
    helper = "def helper(x):\n    assert x\n\ndef check(candidate):\n    assert candidate(1) == 2\n"
    assert not semantic.split_check_assertions(helper).splittable
    inner = "def check(candidate):\n    def inner():\n        assert candidate(1) == 2\n    inner()\n"
    assert not semantic.split_check_assertions(inner).splittable


def test_fallback_reports_first_failing_line():
    assert vector("    return x + 1\n", test_src=NESTED_TEST) == semantic.OutcomeVector("fallback", ("pass",))
    vec = vector("    return 1 if x == 0 else x\n", test_src=NESTED_TEST)
    assert vec == semantic.OutcomeVector("fallback", ("line 5: fail",))


def test_verify_buggy_variant_requires_identical_vectors():
    a = semantic.OutcomeVector("split", ("pass", "fail"))
    assert semantic.verify_buggy_variant(a, semantic.OutcomeVector("split", ("pass", "fail")))
    assert not semantic.verify_buggy_variant(a, semantic.OutcomeVector("split", ("fail", "pass")))
    assert not semantic.verify_buggy_variant(a, semantic.OutcomeVector("split", ("pass", "error:TypeError")))


def test_cli_split_report(tmp_path):
    out = tmp_path / "split_report.json"
    assert cli.main(["split-report", "--data", str(DATA_PATH), "--out", str(out)]) == 0
    payload = json.loads(out.read_text())
    assert payload["totals"]["problems"] == 164
    assert len(payload["problems"]) == 164
