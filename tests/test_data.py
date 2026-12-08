"""Tests for the HumanEval loader and the pre-registered selection order (§3)."""

import json
import random
from pathlib import Path

import pytest

from judgecheck import cli, data

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "HumanEval.jsonl.gz"
EXPECTED_SHA256 = "b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef"


@pytest.fixture(scope="module")
def task_ids():
    return [r["task_id"] for r in data.load_humaneval(DATA_PATH)]


def test_loads_164_unique_records():
    records = data.load_humaneval(DATA_PATH)
    assert len(records) == 164
    assert len({r["task_id"] for r in records}) == 164
    for r in records:
        assert set(r) == set(data.REQUIRED_FIELDS)


def test_dataset_sha256():
    assert data.file_sha256(DATA_PATH) == EXPECTED_SHA256


def test_order_is_deterministic(task_ids):
    assert data.selection_order(task_ids) == data.selection_order(task_ids)


def test_order_is_permutation(task_ids):
    order = data.selection_order(task_ids)
    assert len(order) == 164
    assert sorted(order) == sorted(task_ids)


def test_order_uses_preregistered_text_sort(task_ids):
    # Exact pre-registered expression from PREREGISTRATION §3.
    order = random.Random(7375).sample(sorted(task_ids), 164)
    assert data.selection_order(task_ids) == order

    text_sorted = sorted(task_ids)
    assert text_sorted.index("HumanEval/10") < text_sorted.index("HumanEval/2")

    numeric = sorted(task_ids, key=lambda t: int(t.split("/")[1]))
    assert random.Random(7375).sample(numeric, 164) != order


def test_expression_string_matches_preregistration():
    prereg = (REPO_ROOT / "PREREGISTRATION.md").read_text(encoding="utf-8")
    assert f"`{data.SELECTION_EXPRESSION}`" in prereg


def test_order_rejects_wrong_count(task_ids):
    with pytest.raises(ValueError):
        data.selection_order(task_ids[:163])
    with pytest.raises(ValueError):
        data.selection_order(task_ids[:163] + task_ids[:1])


def test_cli_order_writes_json(tmp_path, task_ids):
    out = tmp_path / "selection_order.json"
    assert cli.main(["order", "--data", str(DATA_PATH), "--out", str(out)]) == 0
    payload = json.loads(out.read_text())
    assert payload["seed"] == 7375
    assert payload["expression"] == data.SELECTION_EXPRESSION
    assert payload["dataset_sha256"] == EXPECTED_SHA256
    assert payload["python_version"]
    assert payload["order"] == data.selection_order(task_ids)


def test_select_problems_rejects_non_preregistered_order():
    records = data.load_humaneval(DATA_PATH)
    ids = [r["task_id"] for r in records]
    with pytest.raises(ValueError):
        data.select_problems(records, sorted(ids))
