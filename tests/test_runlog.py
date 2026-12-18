"""Tests for RUN_LOG.md (CLAUDE.md §8). No model is called: claude -p is replaced by a fake
subprocess.run wherever a command would call it; only the git tests run a real (local) git."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from judgecheck import cli, runlog
from judgecheck.runlog import git_commit as real_git_commit  # imported before conftest stubs it
from conftest import REPO_RUN_LOG, _fingerprint
from test_analysis import C, I, version
from test_claude_cli import CLAUDE_SPEC, GEMINI_SPEC, _one_call_plan, _with_model, _write_inputs, cli_output, fake
from test_analysis import make_fixture

REPO_ROOT = Path(__file__).resolve().parent.parent
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ENTRY = re.compile(r"^## (?P<ts>\S+) — (?P<command>.+)\n"
                   r"- commit: (?P<commit>\S+) · backend: (?P<backend>\S+) · model: (?P<model>.+)\n"
                   r"- inputs: (?P<inputs>.+) · outputs: (?P<outputs>.+)\n"
                   r"- result: (?P<result>.+)\n$")


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def entries(path: Path) -> list[dict]:
    """Parse the file: the header line, then entries separated by one blank line."""
    text = path.read_text(encoding="utf-8")
    assert text.startswith(runlog.HEADER)
    blocks = text[len(runlog.HEADER):].split("\n## ")
    assert blocks[0] == ""
    out = []
    for b in blocks[1:]:
        m = ENTRY.match("## " + b)
        assert m, f"entry does not follow the template:\n## {b}"
        out.append(m.groupdict())
    return out


# --- format -------------------------------------------------------------------------------------

def test_format_entry_matches_the_claude_md_template():
    e = runlog.format_entry("2026-12-18T10:00:00Z", "python -m judgecheck analyze --backend claude", "abc1234-dirty",
                            "claude", "claude-sonnet-5-5", [Path("results/claude/raw_calls.jsonl"), "results/x.json"],
                            [Path("results/claude/analysis.json")], "planned 320, valid 311, invalid 9")
    assert e == ("## 2026-12-18T10:00:00Z — python -m judgecheck analyze --backend claude\n"
                 "- commit: abc1234-dirty · backend: claude · model: claude-sonnet-5-5\n"
                 "- inputs: results/claude/raw_calls.jsonl, results/x.json · outputs: results/claude/analysis.json\n"
                 "- result: planned 320, valid 311, invalid 9\n")


def test_format_entry_keeps_every_field_on_one_line():
    e = runlog.format_entry("t", "cmd", "c", "gemini", "m", [], [], "FAILED: ValueError: line one\nline two")
    assert e.splitlines()[-1] == "- result: FAILED: ValueError: line one line two"
    assert "- inputs: none · outputs: none" in e


def test_utc_timestamp_format():
    assert TIMESTAMP.match(runlog.utc_timestamp())


def test_log_path_default_and_env(monkeypatch, tmp_path):
    assert runlog.log_path() == tmp_path / "RUN_LOG.md"                # set by the conftest fixture
    monkeypatch.delenv(runlog.ENV_VAR)
    assert runlog.log_path() == Path("RUN_LOG.md")


# --- commands write one entry each ---------------------------------------------------------------

def test_analyze_entry(tmp_path, monkeypatch, run_log_in_tmp):
    paths = _write_inputs(tmp_path, {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5)}},
                          "claude-sonnet-5-5")
    monkeypatch.chdir(tmp_path)
    argv = ["analyze", "--backend", "claude", "--raw", str(paths["raw.jsonl"]), "--plan", str(paths["plan.json"]),
            "--variants", str(paths["variants.json"]), "--selection", str(paths["selection.json"])]
    assert cli.main(argv) == 0
    [e] = entries(run_log_in_tmp)
    t = json.loads((tmp_path / "results/claude/analysis.json").read_text())["call_status"]["totals"]
    assert TIMESTAMP.match(e["ts"])
    assert e["command"] == "python -m judgecheck " + " ".join(argv)
    assert (e["commit"], e["backend"], e["model"]) == ("testcommit", "claude", "claude-sonnet-5-5")
    assert e["inputs"] == ", ".join(str(paths[n]) for n in ("raw.jsonl", "plan.json", "variants.json",
                                                            "selection.json"))
    assert e["outputs"] == "results/claude/analysis.json, results/claude/results_table.md"
    assert e["result"] == (f"planned {t['planned_calls']}, valid {t['valid']}, invalid 0 "
                           f"(malformed 0, api_error 0, missing 0)")


def test_compare_entry_names_both_backends_and_models(tmp_path, monkeypatch, run_log_in_tmp):
    plan, variants, glog = make_fixture(GEMINI_SPEC)
    _, _, clog = make_fixture(CLAUDE_SPEC)
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    (tmp_path / "variants.json").write_text(json.dumps(variants))
    (tmp_path / "g.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _with_model(glog, "gemini-3.5-flash-lite")))
    (tmp_path / "c.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _with_model(clog, "claude-sonnet-5-5")))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["compare", "--gemini-raw", "g.jsonl", "--claude-raw", "c.jsonl", "--plan", "plan.json",
                     "--variants", "variants.json"]) == 0
    [e] = entries(run_log_in_tmp)
    assert e["backend"] == "gemini+claude"
    assert e["model"] == "gemini-3.5-flash-lite + claude-sonnet-5-5"
    assert e["inputs"] == "g.jsonl, c.jsonl, plan.json, variants.json"
    assert e["outputs"] == "results/claude/cross_model.md"
    assert e["result"] == "wrote results/claude/cross_model.md"


def test_run_entry_has_status_counts_and_reported_model(tmp_path, monkeypatch, run_log_in_tmp):
    fake(monkeypatch, [(cli_output(), "", 0)])
    monkeypatch.chdir(tmp_path)
    plan = _one_call_plan(tmp_path)
    assert cli.main(["run", "--backend", "claude", "--plan", str(plan), "--i-confirm-pilot"]) == 0
    [e] = entries(run_log_in_tmp)
    assert (e["backend"], e["model"]) == ("claude", "claude-sonnet-5-5")        # from modelUsage, not "sonnet"
    assert (e["inputs"], e["outputs"]) == (str(plan), "results/claude/raw_calls.jsonl")
    assert e["result"] == "valid 1, malformed 0, api_error 0, completed 1, incomplete 0"


def test_resumed_run_with_nothing_left_logs_the_requested_model(tmp_path, monkeypatch, run_log_in_tmp):
    fake(monkeypatch, [(cli_output(), "", 0)])
    monkeypatch.chdir(tmp_path)
    argv = ["run", "--backend", "claude", "--plan", str(_one_call_plan(tmp_path)), "--i-confirm-pilot"]
    assert cli.main(argv) == 0
    assert cli.main(argv) == 0                                                  # no new calls (none pending)
    first, second = entries(run_log_in_tmp)
    assert second["model"] == "sonnet"
    assert second["result"] == "valid 0, malformed 0, api_error 0, completed 1, incomplete 0"


def test_dry_run_entry(tmp_path, monkeypatch, run_log_in_tmp):
    fake(monkeypatch, [(cli_output(), "", 0), (cli_output(result="not json"), "", 0)])
    log = tmp_path / "dry.jsonl"
    argv = ["dry-run", "--backend", "claude", "--data", str(REPO_ROOT / "data/HumanEval.jsonl.gz"),
            "--order", str(REPO_ROOT / "results/selection_order.json"),
            "--selection", str(REPO_ROOT / "results/selection.json"), "--log", str(log)]
    assert cli.main(argv) == 0
    [e] = entries(run_log_in_tmp)
    assert (e["backend"], e["model"], e["outputs"]) == ("claude", "claude-sonnet-5-5", str(log))
    assert e["result"] == "valid 1, malformed 1, api_error 0, completed 2, incomplete 0"


def test_command_is_logged_as_typed_with_shell_quoting(tmp_path, monkeypatch, run_log_in_tmp):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run", "--model", "m", "--plan", "my plan.json"]) == 2   # refused: no --i-confirm-pilot
    [e] = entries(run_log_in_tmp)
    assert e["command"] == "python -m judgecheck run --model m --plan 'my plan.json'"


# --- failures ------------------------------------------------------------------------------------

def test_nonzero_return_code_is_logged_as_failed(tmp_path, monkeypatch, run_log_in_tmp):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run", "--model", "m", "--plan", "plan.json"]) == 2
    [e] = entries(run_log_in_tmp)
    assert e["result"] == "FAILED: exit code 2"
    assert (e["backend"], e["model"]) == ("gemini", "m")                        # requested model: no call made


def test_exception_is_logged_then_reraised(tmp_path, monkeypatch, run_log_in_tmp):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError):
        cli.main(["compare", "--gemini-raw", "missing.jsonl", "--plan", "nope.json"])
    [e] = entries(run_log_in_tmp)
    assert e["result"].startswith("FAILED: FileNotFoundError: ")
    assert "nope.json" in e["result"]
    assert e["model"] == "n/a + n/a"


def test_system_exit_refusal_is_logged_then_reraised(tmp_path, run_log_in_tmp):
    with pytest.raises(SystemExit, match="coding"):
        cli.main(["analyze", "--backend", "claude", "--coding", str(tmp_path / "c.csv")])
    [e] = entries(run_log_in_tmp)
    assert e["result"].startswith("FAILED: SystemExit: --coding is not used with --backend claude")


def test_keyboard_interrupt_is_logged_then_reraised(tmp_path, monkeypatch, run_log_in_tmp):
    fake(monkeypatch, [KeyboardInterrupt()])
    monkeypatch.chdir(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["run", "--backend", "claude", "--plan", str(_one_call_plan(tmp_path)), "--i-confirm-pilot"])
    [e] = entries(run_log_in_tmp)
    assert e["result"] == "FAILED: KeyboardInterrupt"


def test_argparse_errors_are_not_logged(run_log_in_tmp):
    with pytest.raises(SystemExit):
        cli.main(["run", "--backend", "nope"])
    assert not run_log_in_tmp.exists()


def test_unlogged_commands_write_no_entry(tmp_path, run_log_in_tmp):
    assert cli.main(["plan", "--variants", str(REPO_ROOT / "results/variants.json"),
                     "--out", str(tmp_path / "plan.json")]) == 0
    assert not run_log_in_tmp.exists()


# --- append only ---------------------------------------------------------------------------------

def test_header_written_once_and_earlier_bytes_never_change(tmp_path, monkeypatch, run_log_in_tmp):
    monkeypatch.chdir(tmp_path)
    cli.main(["run", "--model", "m", "--plan", "a.json"])
    first = run_log_in_tmp.read_bytes()
    cli.main(["run", "--model", "m", "--plan", "b.json"])
    second = run_log_in_tmp.read_bytes()
    assert second.startswith(first) and len(second) > len(first)
    assert second.decode().count(runlog.HEADER) == 1
    assert [e["command"] for e in entries(run_log_in_tmp)] == ["python -m judgecheck run --model m --plan a.json",
                                                               "python -m judgecheck run --model m --plan b.json"]


def test_existing_file_is_appended_to_without_a_new_header(tmp_path):
    path = tmp_path / "log.md"
    existing = "# my own header\n\n## Reconstructed from git log\n- 2026-12-08 · abc1234 · a run\n"
    path.write_text(existing, encoding="utf-8")
    runlog.append_entry("## entry\n", path)
    assert path.read_text(encoding="utf-8") == existing + "\n## entry\n"


def test_missing_file_is_created_with_the_header(tmp_path):
    path = tmp_path / "sub" / "log.md"
    runlog.append_entry("## entry\n", path)
    assert path.read_text(encoding="utf-8") == runlog.HEADER + "\n## entry\n"


# --- the real RUN_LOG.md -------------------------------------------------------------------------

def test_real_run_log_untouched_when_a_command_runs_from_the_repo_root(tmp_path, monkeypatch, run_log_in_tmp):
    """From the repository root, the default path would be the real RUN_LOG.md; the fixture redirects it."""
    before = _fingerprint(REPO_RUN_LOG)
    paths = _write_inputs(tmp_path, {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5)}}, "m")
    monkeypatch.chdir(REPO_ROOT)
    assert cli.main(["analyze", "--backend", "claude", "--raw", str(paths["raw.jsonl"]),
                     "--plan", str(paths["plan.json"]), "--variants", str(paths["variants.json"]),
                     "--selection", str(paths["selection.json"]), "--out", str(tmp_path / "a.json"),
                     "--table", str(tmp_path / "t.md")]) == 0
    assert _fingerprint(REPO_RUN_LOG) == before
    assert len(entries(run_log_in_tmp)) == 1


# --- commit and dirty flag (real git, in a temporary repository) ----------------------------------

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo,
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q")
    (r / "a.py").write_text("x = 1\n")
    (r / "RUN_LOG.md").write_text("# log\n")
    _git(r, "add", ".")
    _git(r, "commit", "-q", "-m", "init")
    return r


@needs_git
def test_clean_tree_gives_the_short_hash(repo):
    assert real_git_commit(repo, exclude=repo / "RUN_LOG.md") == _git(repo, "rev-parse", "--short", "HEAD")


@needs_git
def test_modified_file_is_dirty(repo):
    (repo / "a.py").write_text("x = 2\n")
    assert real_git_commit(repo, exclude=repo / "RUN_LOG.md") == _git(repo, "rev-parse", "--short", "HEAD") + "-dirty"


@needs_git
def test_untracked_file_is_dirty(repo):
    (repo / "new.txt").write_text("n\n")
    assert real_git_commit(repo, exclude=repo / "RUN_LOG.md").endswith("-dirty")


@needs_git
def test_changes_to_the_run_log_itself_are_not_dirty(repo):
    with (repo / "RUN_LOG.md").open("a") as fh:
        fh.write("\n## entry\n")
    assert not real_git_commit(repo, exclude=repo / "RUN_LOG.md").endswith("-dirty")
    assert real_git_commit(repo).endswith("-dirty")                             # without the exclusion it would be


@needs_git
def test_untracked_run_log_is_not_dirty(repo):
    _git(repo, "rm", "-q", "--cached", "RUN_LOG.md")
    _git(repo, "commit", "-q", "-m", "untrack")
    assert not real_git_commit(repo, exclude=repo / "RUN_LOG.md").endswith("-dirty")


@needs_git
def test_run_log_outside_the_repo_is_ignored(repo, tmp_path):
    assert not real_git_commit(repo, exclude=tmp_path / "elsewhere.md").endswith("-dirty")


@needs_git
def test_not_a_git_repository_is_unknown(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert real_git_commit(plain) == "unknown"


def test_git_unavailable_is_unknown(monkeypatch, tmp_path):
    def no_git(*a, **kw):
        raise FileNotFoundError("git")
    monkeypatch.setattr(subprocess, "run", no_git)
    assert real_git_commit(tmp_path) == "unknown"
