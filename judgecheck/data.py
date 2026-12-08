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
from dataclasses import asdict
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


def select_problems(
    problems: list[dict], order: list[str], n: int = N_PROBLEMS
) -> tuple[list[dict], list[dict]]:
    """Walk `order` and return (selected, skipped), stopping at n selected (§3, Amendment 4).

    A problem is selected if its canonical solution passes every assertion
    and inject_bug finds a valid bug; otherwise it is skipped with a reason.
    `order` must be the pre-registered selection order (checked here).
    """
    from judgecheck import bugs, semantic  # local import: data.py stays light for loading

    by_id = {p["task_id"]: p for p in problems}
    if order != selection_order(list(by_id)):
        raise ValueError("order does not match the pre-registered selection order")

    selected, skipped = [], []
    for position, task_id in enumerate(order, start=1):
        if len(selected) == n:
            break
        problem = by_id[task_id]
        canonical = semantic.outcome_vector(semantic.build_program(problem, problem["canonical_solution"]), problem)
        if not semantic.verify_correct_variant(canonical):
            skipped.append({"position": position, "task_id": task_id,
                            "reason": "canonical solution fails", "canonical_outcomes": list(canonical.outcomes)})
            continue
        injection = bugs.inject_bug(problem)
        if injection.bug is None:
            skipped.append({"position": position, "task_id": task_id, "reason": injection.skip_reason,
                            "n_candidates": injection.n_candidates, "n_tried": injection.n_tried,
                            "rejections": dict(sorted(injection.rejections.items()))})
            continue
        selected.append({
            "position": position,
            "task_id": task_id,
            "entry_point": problem["entry_point"],
            "outcome_mode": canonical.mode,
            "n_assertions": len(canonical.outcomes) if canonical.mode == "split" else None,
            "uses_fallback": canonical.mode == "fallback",
            "n_candidates": injection.n_candidates,
            "n_tried": injection.n_tried,
            "rejections": dict(sorted(injection.rejections.items())),
            "bug": asdict(injection.bug),
        })
    if len(selected) < n:
        raise ValueError(f"only {len(selected)} eligible problems in the whole order; need {n}")
    return selected, skipped
