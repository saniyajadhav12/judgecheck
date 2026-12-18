"""Tests for the claude -p backend (Amendment 10). subprocess.run is always mocked:
no test calls claude or the network."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from judgecheck import analysis as A
from judgecheck import claude_cli, cli, judge
from test_analysis import C, I, MAL, API, make_fixture, version

VALID = '{"verdict": "correct", "confidence": 0.9, "reason": "Matches the docstring."}'
EXPECTED_ARGV = ["claude", "-p", "--system-prompt", judge.SYSTEM_INSTRUCTION, "--tools", "", "--safe-mode",
                 "--no-session-persistence", "--model", "sonnet", "--output-format", "json"]


def cli_output(result=VALID, is_error=False, **extra):
    out = {"type": "result", "subtype": "success", "is_error": is_error, "duration_ms": 1234,
           "duration_api_ms": 1100, "num_turns": 1, "result": result, "stop_reason": "end_turn",
           "session_id": "sess-1", "total_cost_usd": 0.0,
           "usage": {"input_tokens": 10, "output_tokens": 20, "credential_expires_at": "2026-12-19T00:00:00Z"},
           "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 10, "outputTokens": 20}},
           "credential_expires_at": "2026-12-19T00:00:00Z"}
    out.update(extra)
    return json.dumps(out)


class FakeRun:
    """Stands in for subprocess.run; each script item is (stdout, stderr, returncode) or an exception."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, args, **kw):
        cwd = Path(kw["cwd"])
        self.calls.append({"args": args, **kw, "cwd_existed": cwd.is_dir(), "cwd_listing": os.listdir(cwd)})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        stdout, stderr, code = item
        return subprocess.CompletedProcess(args, code, stdout, stderr)


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    """Any unmocked subprocess.run in these tests fails, and no API key is inherited."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def forbidden(*a, **kw):
        raise AssertionError("subprocess.run was not mocked")
    monkeypatch.setattr(subprocess, "run", forbidden)


def fake(monkeypatch, script):
    run = FakeRun(script)
    monkeypatch.setattr(subprocess, "run", run)
    return run


class FakeClock:
    def __init__(self):
        self.t, self.sleeps = 0.0, []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def judge_one(tmp_path, client, call_id="v1#run1"):
    clock = FakeClock()
    log = judge.JsonlLog(tmp_path / "log.jsonl")
    spec = judge.CallSpec(call_id, "v1", 1, "def f():\n    return 1\n")
    result = judge.judge(client, "sonnet", spec, log, judge.Pacer(clock=clock, sleep=clock.sleep), sleep=clock.sleep)
    return result, judge.read_jsonl(log.path), clock


# --- invocation ----------------------------------------------------------------------------

def test_exact_flags_stdin_timeout_and_empty_temporary_cwd(monkeypatch):
    run = fake(monkeypatch, [(cli_output(), "", 0)])
    resp = claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="MSG", config=object())
    c = run.calls[0]
    assert c["args"] == EXPECTED_ARGV
    assert c["input"] == "MSG"
    assert c["timeout"] == claude_cli.CLI_TIMEOUT_SECONDS
    assert c["capture_output"] is True and c["text"] is True
    assert c["cwd_existed"] and c["cwd_listing"] == []          # empty directory during the call
    assert Path(c["cwd"]).resolve() != Path.cwd().resolve()
    assert not Path(c["cwd"]).exists()                           # removed afterwards
    assert resp.text == VALID


def test_each_call_gets_a_new_directory(monkeypatch):
    run = fake(monkeypatch, [(cli_output(), "", 0), (cli_output(), "", 0)])
    models = claude_cli.ClaudeCliClient().models
    models.generate_content(model="sonnet", contents="a")
    models.generate_content(model="sonnet", contents="b")
    assert run.calls[0]["cwd"] != run.calls[1]["cwd"]


def test_only_sonnet_is_allowed(monkeypatch):
    fake(monkeypatch, [])
    with pytest.raises(ValueError, match="sonnet"):
        claude_cli.ClaudeCliClient().models.generate_content(model="opus", contents="x")


# --- parsing the CLI output --------------------------------------------------------------------

def test_result_field_model_and_session_id(monkeypatch):
    fake(monkeypatch, [(cli_output(), "", 0)])
    r = claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="x")
    assert r.text == VALID
    assert r.model_version == "claude-sonnet-5-5"
    assert r.response_id == "sess-1"
    m = r.cli_metadata
    assert m["duration_ms"] == 1234 and m["stop_reason"] == "end_turn" and m["is_error"] is False
    assert m["usage"] == {"input_tokens": 10, "output_tokens": 20}
    assert m["model"] == "claude-sonnet-5-5"
    assert "result" not in m  # the answer is logged once, as raw_response


def test_credential_expires_at_is_dropped_everywhere(monkeypatch):
    out = cli_output(modelUsage={"claude-sonnet-5-5": {"credential_expires_at": "x", "inputTokens": 1}})
    fake(monkeypatch, [(out, "", 0)])
    r = claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="x")
    assert "credential_expires_at" not in json.dumps(r.cli_metadata)


def test_several_models_in_model_usage_are_all_recorded():
    assert claude_cli.model_from_usage({"b-model": {}, "a-model": {}}) == "a-model,b-model"
    assert claude_cli.model_from_usage({}) is None and claude_cli.model_from_usage(None) is None


# --- errors and their classification ---------------------------------------------------------

@pytest.mark.parametrize("stdout,stderr,code,kind", [
    (cli_output(result="Something broke", is_error=True), "", 1, "is_error"),
    (cli_output(result="Something broke", is_error=True), "", 0, "is_error"),
    (cli_output(), "", 2, "exit_code"),
    ("not json", "boom", 1, "exit_code"),
    ("not json", "", 0, "invalid_json"),
    ("[1, 2]", "", 0, "invalid_json"),
    (cli_output(result="Claude AI usage limit reached|1766000000", is_error=True), "", 1, "usage_limit"),
    (cli_output(result="You've hit your limit · resets 5pm", is_error=True), "", 1, "usage_limit"),
    ("", "Error: usage limit reached", 1, "usage_limit"),
])
def test_cli_failures_raise_claude_cli_error(monkeypatch, stdout, stderr, code, kind):
    fake(monkeypatch, [(stdout, stderr, code)])
    with pytest.raises(claude_cli.ClaudeCliError) as e:
        claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="x")
    assert e.value.kind == kind
    assert e.value.retryable is (kind != "usage_limit")


def test_timeout_is_a_retryable_cli_error(monkeypatch):
    fake(monkeypatch, [subprocess.TimeoutExpired(EXPECTED_ARGV, 300)])
    with pytest.raises(claude_cli.ClaudeCliError) as e:
        claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="x")
    assert e.value.kind == "timeout" and e.value.retryable


@pytest.mark.parametrize("kind,retryable", [("exit_code", True), ("is_error", True), ("invalid_json", True),
                                            ("timeout", True), ("usage_limit", False)])
def test_classify_error_labels_cli_errors(kind, retryable):
    assert judge.classify_error(claude_cli.ClaudeCliError(kind, "m")) == (retryable, f"claude_{kind}")


def test_error_response_logs_full_result_text(monkeypatch):
    long_text = "Unexpected failure " + "x" * 500
    fake(monkeypatch, [(cli_output(result=long_text, is_error=True), "", 1)])
    with pytest.raises(claude_cli.ClaudeCliError) as e:
        claude_cli.ClaudeCliClient().models.generate_content(model="sonnet", contents="x")
    assert e.value.cli_metadata["result"] == long_text
    assert "credential_expires_at" not in json.dumps(e.value.cli_metadata)


# --- ANTHROPIC_API_KEY refusal ------------------------------------------------------------------

def test_refuses_when_api_key_is_set(monkeypatch):
    run = fake(monkeypatch, [(cli_output(), "", 0)])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    with pytest.raises(claude_cli.ApiKeySetError):
        claude_cli.ClaudeCliClient()
    with pytest.raises(claude_cli.ApiKeySetError):
        claude_cli.refuse_if_api_key()
    assert run.calls == []


def test_refuses_api_key_set_after_client_creation(monkeypatch):
    run = fake(monkeypatch, [(cli_output(), "", 0)])
    client = claude_cli.ClaudeCliClient()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    with pytest.raises(claude_cli.ApiKeySetError):
        client.models.generate_content(model="sonnet", contents="x")
    assert run.calls == []


def _one_call_plan(tmp_path):
    plan = {"calls": [{"call_id": "P/correct/original#run1", "variant_id": "P/correct/original", "task_id": "P",
                       "version": "correct", "transform": "original", "kind": "baseline", "run_index": 1,
                       "code": "def f():\n    return 1\n"}]}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    return path


def test_cli_run_claude_refuses_api_key(monkeypatch, tmp_path):
    run = fake(monkeypatch, [(cli_output(), "", 0)])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(claude_cli.ApiKeySetError):
        cli.main(["run", "--backend", "claude", "--plan", str(_one_call_plan(tmp_path)), "--i-confirm-pilot"])
    assert run.calls == [] and not (tmp_path / "results").exists()


# --- judge() with the Claude client ------------------------------------------------------------

def test_judge_logs_cli_metadata_and_result_text(monkeypatch, tmp_path):
    fake(monkeypatch, [(cli_output(), "", 0)])
    result, log, _ = judge_one(tmp_path, claude_cli.ClaudeCliClient())
    assert result["status"] == "valid" and result["model_version"] == "claude-sonnet-5-5"
    att = [r for r in log if r["record"] == "attempt"][0]
    assert att["raw_response"] == VALID and att["response_id"] == "sess-1"
    assert att["model_version"] == "claude-sonnet-5-5"
    assert att["cli"]["stop_reason"] == "end_turn" and att["cli"]["duration_ms"] == 1234
    assert "credential_expires_at" not in (tmp_path / "log.jsonl").read_text()


def test_is_error_is_retried_with_backoff_then_succeeds(monkeypatch, tmp_path):
    fake(monkeypatch, [(cli_output(result="Overloaded", is_error=True), "", 1), (cli_output(), "", 0)])
    result, log, clock = judge_one(tmp_path, claude_cli.ClaudeCliClient())
    assert result["status"] == "valid" and result["n_requests"] == 2
    first = [r for r in log if r["record"] == "attempt"][0]
    assert first["error"].startswith("claude_is_error") and first["retryable"] is True
    assert first["cli"]["result"] == "Overloaded"
    assert judge.BACKOFF_BASE_SECONDS in clock.sleeps


def test_malformed_answer_uses_the_unchanged_retry(monkeypatch, tmp_path):
    fake(monkeypatch, [(cli_output(result="```json\n" + VALID + "\n```"), "", 0), (cli_output(), "", 0)])
    result, log, _ = judge_one(tmp_path, claude_cli.ClaudeCliClient())
    atts = [r for r in log if r["record"] == "attempt"]
    assert result["status"] == "valid" and [a["answer_attempt"] for a in atts] == [1, 2]
    assert atts[0]["parse"]["ok"] is False


def test_usage_limit_stops_run_plan_and_resumes_later(monkeypatch, tmp_path):
    calls = [{"call_id": f"v{i}#run1", "variant_id": f"v{i}", "run_index": 1, "code": "x = 1\n"} for i in range(3)]
    limit = cli_output(result="Claude AI usage limit reached|1766000000", is_error=True)
    run = fake(monkeypatch, [(cli_output(), "", 0), (limit, "", 1)])
    clock = FakeClock()
    log = judge.JsonlLog(tmp_path / "log.jsonl")
    summary = judge.run_plan(claude_cli.ClaudeCliClient(), "sonnet", calls, log,
                             judge.Pacer(clock=clock, sleep=clock.sleep), sleep=clock.sleep)
    assert summary["passes"][0]["aborted"] == "claude_usage_limit"
    assert summary["completed"] == 1 and len(run.calls) == 2   # stopped at once: no backoff retries

    run.script = [(cli_output(), "", 0), (cli_output(), "", 0)]
    summary = judge.run_plan(claude_cli.ClaudeCliClient(), "sonnet", calls, log,
                             judge.Pacer(clock=clock, sleep=clock.sleep), sleep=clock.sleep)
    assert summary["skipped_completed"] == 1 and summary["completed"] == 3


def test_gemini_attempt_records_have_no_cli_key_and_same_fields(tmp_path):
    class Resp:
        text, model_version, response_id = VALID, "gemini-x", "r1"

    class Models:
        def generate_content(self, model, contents, config):
            return Resp()

    class Client:
        models = Models()

    _, log, _ = judge_one(tmp_path, Client())
    att = [r for r in log if r["record"] == "attempt"][0]
    assert list(att) == ["record", "call_id", "variant_id", "run_index", "model", "answer_attempt", "api_attempt",
                         "request_id", "timestamp", "response_id", "model_version", "raw_response", "parse", "error"]


# --- CLI wiring ----------------------------------------------------------------------------------

def test_cli_run_claude_writes_only_to_results_claude(monkeypatch, tmp_path):
    run = fake(monkeypatch, [(cli_output(), "", 0)])
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run", "--backend", "claude", "--plan", str(_one_call_plan(tmp_path)),
                     "--i-confirm-pilot"]) == 0
    assert run.calls[0]["args"] == EXPECTED_ARGV
    assert (tmp_path / "results" / "claude" / "raw_calls.jsonl").exists()
    assert sorted(p.name for p in (tmp_path / "results").iterdir()) == ["claude"]


def test_cli_run_claude_refuses_other_models(monkeypatch, tmp_path):
    fake(monkeypatch, [])
    with pytest.raises(SystemExit, match="sonnet"):
        cli.main(["run", "--backend", "claude", "--model", "opus", "--plan", str(_one_call_plan(tmp_path)),
                  "--i-confirm-pilot"])


@pytest.mark.parametrize("target", ["results/raw_calls.jsonl", "results/dry_run_calls.jsonl"])
def test_cli_run_claude_refuses_gemini_logs(monkeypatch, tmp_path, target):
    fake(monkeypatch, [])
    with pytest.raises(ValueError, match="Gemini"):
        cli.main(["run", "--backend", "claude", "--plan", str(_one_call_plan(tmp_path)), "--log", target,
                  "--i-confirm-pilot"])


def test_cli_dry_run_claude_refuses_pilot_logs(monkeypatch):
    fake(monkeypatch, [])
    with pytest.raises(ValueError, match="raw_calls"):
        cli.main(["dry-run", "--backend", "claude", "--log", "results/claude/raw_calls.jsonl"])


def test_cli_gemini_run_still_requires_model(tmp_path):
    with pytest.raises(SystemExit, match="--model"):
        cli.main(["run", "--plan", str(_one_call_plan(tmp_path)), "--i-confirm-pilot"])


# --- analyze --backend claude and compare --------------------------------------------------------

def _with_model(log, name):
    return [{**r, "model_version": name} if r["record"] == "call_result" else r for r in log]


def _write_inputs(tmp_path, spec, model):
    plan, variants, log = make_fixture(spec)
    paths = {n: tmp_path / "in" / n for n in ("raw.jsonl", "plan.json", "variants.json", "selection.json")}
    paths["raw.jsonl"].parent.mkdir()
    paths["raw.jsonl"].write_text("".join(json.dumps(r) + "\n" for r in _with_model(log, model)))
    paths["plan.json"].write_text(json.dumps(plan))
    paths["variants.json"].write_text(json.dumps(variants))
    paths["selection.json"].write_text(json.dumps({"operator_distribution": {"negation": 1},
        "selected": [{"task_id": "P1", "bug": {"operator": "negation", "diff": "d"}}]}))
    return paths


def test_analyze_claude_writes_only_under_results_claude_and_names_model(tmp_path, monkeypatch):
    paths = _write_inputs(tmp_path, {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5)}},
                          "claude-sonnet-5-5")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["analyze", "--backend", "claude", "--raw", str(paths["raw.jsonl"]),
                     "--plan", str(paths["plan.json"]), "--variants", str(paths["variants.json"]),
                     "--selection", str(paths["selection.json"])]) == 0
    assert sorted(p.name for p in (tmp_path / "results").iterdir()) == ["claude"]
    assert sorted(p.name for p in (tmp_path / "results" / "claude").iterdir()) == ["analysis.json",
                                                                                   "results_table.md"]
    assert not list(tmp_path.rglob("*.csv"))
    table = (tmp_path / "results" / "claude" / "results_table.md").read_text()
    a = json.loads((tmp_path / "results" / "claude" / "analysis.json").read_text())
    assert table.startswith("# JudgeCheck pilot — results (claude-sonnet-5-5)")
    assert "gemini" not in table.lower() and "gemini" not in json.dumps(a).lower()
    assert a["model"] == "claude-sonnet-5-5" and a["manual_coding_sheet_written"] is None


def test_analyze_claude_refuses_coding_and_gemini_outputs(tmp_path):
    with pytest.raises(SystemExit, match="coding"):
        cli.main(["analyze", "--backend", "claude", "--coding", str(tmp_path / "c.csv")])
    with pytest.raises(ValueError, match="Gemini"):
        cli.main(["analyze", "--backend", "claude", "--out", "results/analysis.json"])


def test_gemini_results_table_heading_is_unchanged():
    plan, variants, log = make_fixture({"P1": {"correct": version([C] * 5), "buggy": version([I] * 5)}})
    table = A.results_table(A.analyze(plan, variants, log))
    assert table.startswith("# JudgeCheck pilot — results\n\nComputed by `python -m judgecheck analyze` "
                            "from results/raw_calls.jsonl,")


GEMINI_SPEC = {
    "P1": {"correct": version([C] * 5, comment=I, rename=C, reformat=C),
           "buggy": version([I] * 5, comment=C, rename=I, reformat=API)},
    "P2": {"correct": version([C] * 5), "buggy": version([I] * 5, comment=I, rename=I, reformat=I)},
}
CLAUDE_SPEC = {
    "P1": {"correct": version([C] * 5, comment=I, rename=I, reformat=C),
           "buggy": version([C, C, I, I, MAL])},                       # 4 valid, tied: no reference
    "P2": {"correct": version([C] * 5), "buggy": version([C] * 5, comment=C, rename=C, reformat=I)},
}


def test_cross_model_counts_by_hand():
    plan, _, glog = make_fixture(GEMINI_SPEC)
    _, _, clog = make_fixture(CLAUDE_SPEC)
    c = A.cross_model(plan, glog, clog)
    f = c["flips_per_condition"]
    assert f["correct/comment"] == {"both": 1, "first_only": 0, "second_only": 0, "neither": 1, "not_comparable": 0}
    assert f["correct/rename"] == {"both": 0, "first_only": 0, "second_only": 1, "neither": 1, "not_comparable": 0}
    assert f["correct/reformat"]["neither"] == 2
    # buggy: P1 has no Claude reference (and an api_error Gemini reformat run); P2 compared.
    assert f["buggy/comment"] == {"both": 0, "first_only": 0, "second_only": 0, "neither": 1, "not_comparable": 1}
    assert f["buggy/reformat"] == {"both": 0, "first_only": 0, "second_only": 1, "neither": 0, "not_comparable": 1}
    nc = {n["variant"]: n["reasons"] for n in c["flips_not_comparable"]}
    assert nc["P1/buggy/reformat"] == {"first": "transformed run api_error", "second": "no reference"}
    assert nc["P1/buggy/comment"] == {"second": "no reference"}
    assert c["bug_detection"] == {"both": 0, "first_only": 1, "second_only": 0, "neither": 0, "not_comparable": 1}
    assert c["bug_detection_not_comparable"] == [{"task_id": "P1", "reasons": {"second": "tie"}}]


def test_cli_compare_writes_markdown_with_model_names(tmp_path, monkeypatch):
    plan, variants, glog = make_fixture(GEMINI_SPEC)
    _, _, clog = make_fixture(CLAUDE_SPEC)
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    (tmp_path / "variants.json").write_text(json.dumps(variants))
    (tmp_path / "g.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _with_model(glog, "gemini-3.5-flash-lite")))
    (tmp_path / "c.jsonl").write_text("".join(json.dumps(r) + "\n" for r in _with_model(clog, "claude-sonnet-5-5")))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["compare", "--gemini-raw", "g.jsonl", "--claude-raw", "c.jsonl", "--plan", "plan.json",
                     "--variants", "variants.json"]) == 0
    md = (tmp_path / "results" / "claude" / "cross_model.md").read_text()
    assert "gemini-3.5-flash-lite vs claude-sonnet-5-5" in md
    assert "No significance test" in md and "p-value" not in md.lower()
    assert "claude-sonnet-5-5 only" in md and "Not comparable" in md
    assert "P1/buggy/reformat: gemini-3.5-flash-lite: transformed run api_error; claude-sonnet-5-5: no reference" in md
