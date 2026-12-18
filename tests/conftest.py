"""Shared fixtures. No test, existing or new, may write to the real RUN_LOG.md."""

import hashlib
from pathlib import Path

import pytest

from judgecheck import runlog

REPO_RUN_LOG = Path(__file__).resolve().parent.parent / "RUN_LOG.md"


def _fingerprint(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


@pytest.fixture(scope="session", autouse=True)
def real_run_log_untouched():
    """Fails the session if the repository's RUN_LOG.md is created, changed or deleted by any test."""
    before = _fingerprint(REPO_RUN_LOG)
    yield
    after = _fingerprint(REPO_RUN_LOG)
    if after != before:
        pytest.fail(f"the test suite changed {REPO_RUN_LOG} (sha256 {before} -> {after})", pytrace=False)


@pytest.fixture(autouse=True)
def run_log_in_tmp(tmp_path, monkeypatch):
    """Every RUN_LOG.md entry written during a test goes to tmp_path/RUN_LOG.md.

    git_commit is stubbed so CLI tests neither depend on the repository's git state nor call
    subprocess.run (several tests replace it with a fake that must only see claude calls);
    tests/test_runlog.py tests the real function directly.
    """
    path = tmp_path / "RUN_LOG.md"
    monkeypatch.setenv(runlog.ENV_VAR, str(path))
    monkeypatch.setattr(runlog, "git_commit", lambda *a, **k: "testcommit")
    return path
