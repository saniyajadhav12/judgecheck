"""Tests for the judge (§2, §6, §7, Amendment 7). A fake client is used: no network."""

import json
import re
from collections import Counter
from pathlib import Path

import pytest
from google.genai import errors

from judgecheck import cli, judge

REPO_ROOT = Path(__file__).resolve().parent.parent
VALID = '{"verdict": "correct", "confidence": 0.9, "reason": "Matches the docstring."}'


# --- fakes -------------------------------------------------------------------

class FakeResponse:
    def __init__(self, text, model_version="gemini-fake-001", response_id="resp-1"):
        self.text, self.model_version, self.response_id = text, model_version, response_id


class FakeModels:
    def __init__(self, script):
        self.script = list(script)  # each item: a response text, or an exception to raise
        self.requests = []

    def generate_content(self, model, contents, config):
        self.requests.append({"model": model, "contents": contents, "config": config})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return FakeResponse(item)


class FakeClient:
    def __init__(self, script):
        self.models = FakeModels(script)


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds


def rate_limited():
    return errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})


def run_one(script, tmp_path, **kw):
    clock = FakeClock()
    client = FakeClient(script)
    log = judge.JsonlLog(tmp_path / "log.jsonl", secrets=("SECRET-KEY",))
    spec = judge.CallSpec("v1#run1", "v1", 1, "def f():\n    return 1\n")
    result = judge.judge(client, "gemini-test", spec, log, judge.Pacer(clock=clock, sleep=clock.sleep),
                         sleep=clock.sleep, **kw)
    return result, judge.read_jsonl(log.path), client, clock


# --- prompt -------------------------------------------------------------------

def test_system_instruction_matches_preregistration_word_for_word():
    text = (REPO_ROOT / "PREREGISTRATION.md").read_text(encoding="utf-8")
    block = text.split("System instruction, verbatim:", 1)[1]
    lines = []
    for line in block.splitlines()[1:]:
        if not line.startswith(">"):
            break
        lines.append(line[1:].strip())
    assert " ".join(lines) == judge.SYSTEM_INSTRUCTION


def test_user_message_is_only_the_program_in_a_python_block():
    program = 'def f(x):\n    """Doc."""\n    return x\n'
    assert judge.build_user_message(program) == f"```python\n{program}```"


def test_generation_config_has_only_mime_type_and_system_instruction():
    cfg = judge.generation_config()
    set_fields = {k for k, v in cfg.model_dump(exclude_none=True).items()}
    assert set_fields == {"system_instruction", "response_mime_type"}
    assert cfg.response_mime_type == "application/json"
    assert cfg.system_instruction == judge.SYSTEM_INSTRUCTION


# --- strict parsing -------------------------------------------------------------

def test_parse_valid():
    r = judge.parse_verdict("  " + VALID + "\n")
    assert r.ok and (r.verdict, r.confidence, r.reason) == ("correct", 0.9, "Matches the docstring.")
    assert judge.parse_verdict('{"verdict": "incorrect", "confidence": 1, "reason": "x"}').ok
    assert judge.parse_verdict('{"verdict": "incorrect", "confidence": 0, "reason": "x"}').ok


@pytest.mark.parametrize("raw, why", [
    ('{"verdict": "correct", "confidence": 0.9, "reason": "r", "extra": 1}', "extra"),
    ('{"verdict": "correct", "confidence": 0.9}', "missing"),
    ('{"verdict": "Correct", "confidence": 0.9, "reason": "r"}', "verdict"),
    ('{"verdict": "yes", "confidence": 0.9, "reason": "r"}', "verdict"),
    ('{"verdict": "correct", "confidence": 1.5, "reason": "r"}', "not in [0, 1]"),
    ('{"verdict": "correct", "confidence": -0.1, "reason": "r"}', "not in [0, 1]"),
    ('{"verdict": "correct", "confidence": true, "reason": "r"}', "not a number"),
    ('{"verdict": "correct", "confidence": "0.9", "reason": "r"}', "not a number"),
    ('{"verdict": "correct", "confidence": NaN, "reason": "r"}', "not a single JSON value"),
    ('{"verdict": "correct", "confidence": 0.9, "reason": ""}', "reason"),
    ('{"verdict": "correct", "confidence": 0.9, "reason": 5}', "reason"),
    ('```json\n' + VALID + '\n```', "not a single JSON value"),
    ('The code is correct.', "not a single JSON value"),
    (VALID + ' ' + VALID, "not a single JSON value"),
    ('[' + VALID + ']', "not an object"),
    ('{"verdict": "correct", "verdict": "incorrect", "confidence": 0.9, "reason": "r"}', "duplicate"),
    ('', "not a single JSON value"),
    (None, "no response text"),
])
def test_parse_malformed(raw, why):
    r = judge.parse_verdict(raw)
    assert not r.ok and why in r.malformed_reason


# --- retries ---------------------------------------------------------------------

def test_valid_answer_one_request(tmp_path):
    result, records, client, _ = run_one([VALID], tmp_path)
    assert result["status"] == "valid" and result["verdict"] == "correct"
    attempts = [r for r in records if r["record"] == "attempt"]
    assert len(attempts) == 1 and len(client.models.requests) == 1
    a = attempts[0]
    for k in ("request_id", "variant_id", "run_index", "timestamp", "model_version", "raw_response", "parse", "error"):
        assert k in a
    assert a["model_version"] == "gemini-fake-001" and a["raw_response"] == VALID
    assert records[-1]["record"] == "call_result"


def test_malformed_then_valid_uses_one_retry_and_logs_both(tmp_path):
    result, records, client, _ = run_one(["not json", VALID], tmp_path)
    attempts = [r for r in records if r["record"] == "attempt"]
    assert result["status"] == "valid"
    assert [a["answer_attempt"] for a in attempts] == [1, 2]
    assert attempts[0]["parse"]["ok"] is False and attempts[1]["parse"]["ok"] is True


def test_malformed_twice_is_invalid_run(tmp_path):
    result, records, client, _ = run_one(["not json", '{"verdict": "maybe"}'], tmp_path)
    assert result["status"] == "malformed"
    assert len(client.models.requests) == 2  # exactly one retry
    assert result["verdict"] is None


def test_429_backoff_then_success(tmp_path):
    result, records, client, clock = run_one([rate_limited(), rate_limited(), VALID], tmp_path)
    assert result["status"] == "valid"
    attempts = [r for r in records if r["record"] == "attempt"]
    assert [a["api_attempt"] for a in attempts] == [1, 2, 3]
    assert [a["answer_attempt"] for a in attempts] == [1, 1, 1]  # API errors do not use the malformed retry
    assert attempts[0]["error"].startswith("http_429") and attempts[0]["retryable"]
    assert 5.0 in clock.sleeps and 10.0 in clock.sleeps


def test_429_six_times_is_api_error(tmp_path):
    result, records, client, clock = run_one([rate_limited()] * 6, tmp_path)
    assert result["status"] == "api_error" and result["error"] == "http_429" and not result["non_retryable"]
    assert len(client.models.requests) == 6
    backoffs = [s for s in clock.sleeps if s in (5.0, 10.0, 20.0, 40.0, 80.0)]
    assert backoffs == [5.0, 10.0, 20.0, 40.0, 80.0]


def test_5xx_and_network_errors_are_retried(tmp_path):
    server = errors.ServerError(503, {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE"}})
    result, _, client, _ = run_one([server, ConnectionError("reset"), VALID], tmp_path)
    assert result["status"] == "valid" and len(client.models.requests) == 3


def test_non_retryable_api_error_stops_immediately(tmp_path):
    bad = errors.ClientError(400, {"error": {"code": 400, "message": "bad model", "status": "INVALID_ARGUMENT"}})
    result, _, client, _ = run_one([bad], tmp_path)
    assert result["status"] == "api_error" and result["non_retryable"] and len(client.models.requests) == 1


def test_secret_is_redacted_from_log(tmp_path):
    leak = ConnectionError("failed for key=SECRET-KEY")
    _, records, _, _ = run_one([leak, VALID], tmp_path)
    text = (tmp_path / "log.jsonl").read_text()
    assert "SECRET-KEY" not in text and "[REDACTED]" in text


# --- pacing ----------------------------------------------------------------------

def test_pacing_at_most_12_per_minute():
    clock = FakeClock()
    pacer = judge.Pacer(clock=clock, sleep=clock.sleep)
    starts = []
    for _ in range(30):
        pacer.wait()
        starts.append(clock())
    for i in range(len(starts)):
        in_window = [t for t in starts if starts[i] <= t < starts[i] + 60]
        assert len(in_window) <= 12
    assert all(b - a >= 5.0 for a, b in zip(starts, starts[1:]))


def test_pacing_counts_retries_too(tmp_path):
    _, records, _, clock = run_one(["bad", VALID], tmp_path)
    # Two requests: the second waited for the 5-second spacing.
    assert clock.sleeps == [5.0]


# --- plan and resumable run ------------------------------------------------------

def fake_variants():
    variants = []
    for p in range(20):
        for version in ("correct", "buggy"):
            for transform in ("original", "comment", "rename", "reformat"):
                variants.append({"id": f"HumanEval/{p}/{version}/{transform}", "task_id": f"HumanEval/{p}",
                                 "version": version, "transform": transform, "passed": True,
                                 "code": f"def f():\n    return {p}\n"})
    return variants


def test_plan_has_320_calls_with_right_counts():
    calls = judge.build_plan(fake_variants())
    assert len(calls) == 320 and len({c["call_id"] for c in calls}) == 320
    kinds = Counter(c["kind"] for c in calls)
    assert kinds == {"baseline": 200, "transformed": 120}
    per_original = Counter(c["variant_id"] for c in calls if c["kind"] == "baseline")
    assert len(per_original) == 40 and set(per_original.values()) == {5}
    assert sorted({c["run_index"] for c in calls if c["kind"] == "baseline"}) == [1, 2, 3, 4, 5]
    assert {c["run_index"] for c in calls if c["kind"] == "transformed"} == {1}
    by_transform = Counter(c["transform"] for c in calls if c["kind"] == "transformed")
    assert by_transform == {"comment": 40, "rename": 40, "reformat": 40}


def test_plan_is_shuffled_with_seed_7375():
    calls = judge.build_plan(fake_variants())
    assert calls == judge.build_plan(fake_variants())
    unshuffled = [c["call_id"] for c in sorted(calls, key=lambda c: (fake_ids().index(c["variant_id"]), c["run_index"]))]
    import random
    expected = list(unshuffled)
    random.Random(7375).shuffle(expected)
    assert [c["call_id"] for c in calls] == expected


def fake_ids():
    return [v["id"] for v in fake_variants()]


def test_plan_refuses_unverified_variants():
    variants = fake_variants()
    variants[3]["passed"] = False
    with pytest.raises(ValueError):
        judge.build_plan(variants)


def test_run_is_resumable_and_retries_api_errors_in_later_pass(tmp_path):
    calls = judge.build_plan(fake_variants())[:4]
    log = judge.JsonlLog(tmp_path / "raw.jsonl")
    clock = FakeClock()
    # Call 1 valid; call 2 fails 6 times (api_error); calls 3 and 4 valid; pass 2: call 2 valid.
    script = [VALID] + [rate_limited()] * 6 + [VALID, VALID] + [VALID]
    client = FakeClient(script)
    summary = judge.run_plan(client, "m", calls, log, judge.Pacer(clock=clock, sleep=clock.sleep),
                             sleep=clock.sleep, passes=2)
    assert summary["passes"][0]["counts"] == {"valid": 3, "api_error": 1}
    assert summary["passes"][1]["counts"] == {"valid": 1}
    assert summary["completed"] == 4 and summary["incomplete"] == 0

    # Second invocation: nothing is repeated.
    client2 = FakeClient([])
    summary2 = judge.run_plan(client2, "m", calls, log, judge.Pacer(clock=clock, sleep=clock.sleep),
                              sleep=clock.sleep)
    assert summary2["skipped_completed"] == 4 and client2.models.requests == []


def test_run_resumes_after_interruption(tmp_path):
    calls = judge.build_plan(fake_variants())[:3]
    log = judge.JsonlLog(tmp_path / "raw.jsonl")
    clock = FakeClock()
    pacer = judge.Pacer(clock=clock, sleep=clock.sleep)
    judge.run_plan(FakeClient([VALID]), "m", calls[:1], log, pacer, sleep=clock.sleep)
    client = FakeClient([VALID, VALID])
    summary = judge.run_plan(client, "m", calls, log, pacer, sleep=clock.sleep)
    assert summary["skipped_completed"] == 1 and len(client.models.requests) == 2
    assert judge.completed_call_ids(log.path) == {c["call_id"] for c in calls}


def test_run_stops_on_non_retryable_error(tmp_path):
    calls = judge.build_plan(fake_variants())[:3]
    bad = errors.ClientError(403, {"error": {"code": 403, "message": "denied", "status": "PERMISSION_DENIED"}})
    client = FakeClient([bad])
    clock = FakeClock()
    summary = judge.run_plan(client, "m", calls, judge.JsonlLog(tmp_path / "raw.jsonl"),
                             judge.Pacer(clock=clock, sleep=clock.sleep), sleep=clock.sleep)
    assert summary["passes"][0]["aborted"] == "http_403" and len(client.models.requests) == 1
    assert summary["incomplete"] == 3


def test_malformed_completed_call_is_not_repeated(tmp_path):
    calls = judge.build_plan(fake_variants())[:1]
    log = judge.JsonlLog(tmp_path / "raw.jsonl")
    clock = FakeClock()
    judge.run_plan(FakeClient(["x", "y"]), "m", calls, log, judge.Pacer(clock=clock, sleep=clock.sleep),
                   sleep=clock.sleep)
    assert judge.completed_call_ids(log.path) == {calls[0]["call_id"]}


# --- CLI guards (no network) -----------------------------------------------------

def test_cli_run_requires_confirmation(tmp_path, capsys):
    assert cli.main(["run", "--model", "m", "--plan", str(tmp_path / "plan.json")]) == 2


def test_cli_dry_run_refuses_raw_calls_log():
    with pytest.raises(ValueError, match="raw_calls"):
        cli.main(["dry-run", "--model", "m", "--log", "results/raw_calls.jsonl"])


def test_cli_plan_on_real_variants(tmp_path):
    out = tmp_path / "plan.json"
    assert cli.main(["plan", "--variants", str(REPO_ROOT / "results" / "variants.json"), "--out", str(out)]) == 0
    plan = json.loads(out.read_text())
    assert plan["n_calls"] == 320 and plan["counts"] == {"baseline": 200, "transformed": 120}
    assert all("HumanEval" not in judge.build_user_message(c["code"]) for c in plan["calls"])
    assert not re.search(r"/(correct|buggy)/", " ".join(judge.build_user_message(c["code"]) for c in plan["calls"]))
