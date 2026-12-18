"""RUN_LOG.md: one entry per `run`, `dry-run`, `analyze` and `compare` (CLAUDE.md §8).

The file is append-only: it is opened in append mode and never read, rewritten or
reordered here. If it does not exist, it is created with a one-line header first.
The path is RUN_LOG.md (relative to the working directory, like every other default
path of the CLI) unless the environment variable JUDGECHECK_RUN_LOG names another.

Entry template (CLAUDE.md §8):

    ## <UTC timestamp> — <command>
    - commit: <hash> · backend: <gemini|claude> · model: <name or n/a>
    - inputs: <files> · outputs: <files>
    - result: <counts or status>
"""

import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ENV_VAR = "JUDGECHECK_RUN_LOG"
DEFAULT_PATH = Path("RUN_LOG.md")
HEADER = "# RUN_LOG — appended by `python -m judgecheck` run, dry-run, analyze and compare; never edited\n"
REPO_DIR = Path(__file__).resolve().parent.parent
GIT_TIMEOUT_SECONDS = 10


def log_path() -> Path:
    return Path(os.environ.get(ENV_VAR) or DEFAULT_PATH)


def utc_timestamp(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git(args: list[str], cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          timeout=GIT_TIMEOUT_SECONDS, check=True).stdout


def git_commit(repo_dir: Path = REPO_DIR, exclude: Path | None = None) -> str:
    """`git rev-parse --short HEAD`, plus "-dirty" if the working tree has uncommitted changes
    (untracked files included; `exclude`, the run log itself, is not counted). "unknown" if git
    is unavailable or repo_dir is not a git repository with a commit."""
    try:
        top = Path(_git(["rev-parse", "--show-toplevel"], repo_dir).strip())
        short = _git(["rev-parse", "--short", "HEAD"], repo_dir).strip()
        pathspec: list[str] = []
        if exclude is not None:
            try:
                rel = Path(exclude).resolve().relative_to(top.resolve())
                pathspec = ["--", ".", f":(exclude,literal){rel.as_posix()}"]
            except ValueError:
                pass  # the run log is outside this repository: nothing to exclude
        status = _git(["status", "--porcelain", "--untracked-files=normal", *pathspec], top)
    except (OSError, subprocess.SubprocessError, ValueError):
        return "unknown"
    if not short:
        return "unknown"
    return short + ("-dirty" if status.strip() else "")


def _one_line(text: object) -> str:
    return " ".join(str(text).split())


def _files(paths: list) -> str:
    return ", ".join(_one_line(p) for p in paths) or "none"


def format_entry(timestamp: str, command: str, commit: str, backend: str, model: str,
                 inputs: list, outputs: list, result: str) -> str:
    return (f"## {timestamp} — {_one_line(command)}\n"
            f"- commit: {commit} · backend: {backend} · model: {_one_line(model)}\n"
            f"- inputs: {_files(inputs)} · outputs: {_files(outputs)}\n"
            f"- result: {_one_line(result)}\n")


def failure_result(exc: BaseException) -> str:
    message = _one_line(exc)
    return f"FAILED: {type(exc).__name__}: {message}" if message else f"FAILED: {type(exc).__name__}"


def append_entry(entry: str, path: Path | None = None) -> Path:
    """Append one entry; create the file with the header first if it does not exist."""
    path = Path(path or log_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8") as fh:
        if new:
            fh.write(HEADER)
        fh.write("\n" + entry)
    return path
