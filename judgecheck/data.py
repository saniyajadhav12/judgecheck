"""Load HumanEval and select the pilot problems (PREREGISTRATION §3).

- Reads data/HumanEval.jsonl.gz (official openai/human-eval release) and
  computes its SHA-256 for Amendment 1.
- Builds the selection order with the pre-registered expression
  `order = random.Random(7375).sample(sorted(task_ids), 164)`.
  sorted() is a text sort on the task_id strings ("HumanEval/10" comes
  before "HumanEval/2"). This is intentional and pre-registered.
- Walks that order and keeps the first 20 eligible problems: the canonical
  solution passes all tests in the JudgeCheck runner, and a valid bug can be
  injected. Every skipped problem is recorded with its reason.
"""

import gzip
import hashlib
import json
import random
from pathlib import Path

DEFAULT_DATA_PATH = Path("data/HumanEval.jsonl.gz")
SELECTION_SEED = 7375
N_TASKS = 164
N_PROBLEMS = 20
# Exact text from PREREGISTRATION §3. Do not edit.
SELECTION_EXPRESSION = "order = random.Random(7375).sample(sorted(task_ids), 164)"

REQUIRED_FIELDS = ("task_id", "prompt", "canonical_solution", "test", "entry_point")


def load_humaneval(path: Path | str = DEFAULT_DATA_PATH) -> list[dict]:
    """Return all 164 HumanEval problems in file order, with the required fields.

    Raises ValueError if a field is missing, a task ID repeats, or the
    record count is not 164.
    """
    records = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            raw = json.loads(line)
            missing = [k for k in REQUIRED_FIELDS if k not in raw]
            if missing:
                raise ValueError(f"{path}: line {line_no} is missing fields {missing}")
            records.append({k: raw[k] for k in REQUIRED_FIELDS})

    if len(records) != N_TASKS:
        raise ValueError(f"{path}: expected {N_TASKS} records, found {len(records)}")
    ids = [r["task_id"] for r in records]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: task IDs are not unique")
    return records


def file_sha256(path: Path | str = DEFAULT_DATA_PATH) -> str:
    """Return the hex SHA-256 of the dataset file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def selection_order(task_ids: list[str], seed: int = SELECTION_SEED) -> list[str]:
    """Return the pre-registered order (see SELECTION_EXPRESSION).

    Raises ValueError unless there are exactly 164 unique task IDs.
    """
    if len(task_ids) != N_TASKS or len(set(task_ids)) != N_TASKS:
        raise ValueError(
            f"selection_order needs exactly {N_TASKS} unique task IDs, "
            f"got {len(task_ids)} ({len(set(task_ids))} unique)"
        )
    order = random.Random(seed).sample(sorted(task_ids), 164)
    return order


def select_problems(problems: list[dict], n: int = N_PROBLEMS) -> tuple[list[dict], list[dict]]:
    """Walk the selection order and return (selected, skipped_with_reasons)."""
    raise NotImplementedError
