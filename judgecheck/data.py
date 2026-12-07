"""Load HumanEval and select the pilot problems (PREREGISTRATION §3).

- Reads data/HumanEval.jsonl.gz (official openai/human-eval release) and
  computes its SHA-256 for Amendment 1.
- Builds the selection order with
  `random.Random(7375).sample(sorted(task_ids), 164)`.
- Walks that order and keeps the first 20 eligible problems: the canonical
  solution passes all tests in the JudgeCheck runner, and a valid bug can be
  injected. Every skipped problem is recorded with its reason.
"""

from pathlib import Path

DEFAULT_DATA_PATH = Path("data/HumanEval.jsonl.gz")
SELECTION_SEED = 7375
N_PROBLEMS = 20


def load_humaneval(path: Path = DEFAULT_DATA_PATH) -> list[dict]:
    """Return all HumanEval problems as dicts, in file order."""
    raise NotImplementedError


def file_sha256(path: Path = DEFAULT_DATA_PATH) -> str:
    """Return the hex SHA-256 of the dataset file."""
    raise NotImplementedError


def selection_order(task_ids: list[str], seed: int = SELECTION_SEED) -> list[str]:
    """Return the preregistered order: Random(seed).sample(sorted(task_ids), len)."""
    raise NotImplementedError


def select_problems(problems: list[dict], n: int = N_PROBLEMS) -> tuple[list[dict], list[dict]]:
    """Walk the selection order and return (selected, skipped_with_reasons)."""
    raise NotImplementedError
