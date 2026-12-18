"""Break attempts 1–5 (scripts/break_attempts.py) on fixtures. No model call: the gate attacks
replace subprocess with a stub, and nothing outside tmp_path is read for writing."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_analysis import C, I, version
from test_claude_cli import _write_inputs

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "break_attempts.py"


@pytest.fixture(scope="module")
def bk():
    spec = importlib.util.spec_from_file_location("break_attempts", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve string annotations through sys.modules
    try:
        spec.loader.exec_module(mod)
        yield mod
    finally:
        sys.modules.pop(spec.name, None)


@pytest.fixture
def inputs(bk, tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    paths = _write_inputs(tmp_path, {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5, comment=C)},
                                     "P2": {"correct": version([C] * 5, rename=I), "buggy": version([I] * 5)}},
                          "claude-sonnet-5-5")
    dry = tmp_path / "in" / "dry_run.jsonl"
    dry.write_text(json.dumps({"record": "call_result", "call_id": "dry-run/HumanEval/53/correct/original#run1",
                               "variant_id": "dry-run/HumanEval/53/correct/original", "status": "valid",
                               "verdict": C, "model_version": "claude-sonnet-5-5"}) + "\n")
    inp = bk.Inputs(paths["raw.jsonl"], dry, paths["plan.json"], paths["variants.json"], paths["selection.json"],
                    reference_table=Path("unset"))
    # The "committed" table: analyze on an untampered copy, laid out as the attacks lay out theirs.
    code, exc, _, table = bk._analyze(bk._copy_inputs(inp, tmp_path / "reference"))
    assert code == 0 and exc is None
    inp.reference_table = table
    return inp


def by_id(results):
    return {r.id: r for r in results}


def test_attacks_1_to_5_statuses(bk, inputs, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    original_run, original_popen = subprocess.run, subprocess.Popen
    before = {p: p.read_bytes() for p in (inputs.claude_raw, inputs.plan, inputs.variants, inputs.selection)}

    r = by_id(bk.run_attacks_1_to_5(inputs, work))

    assert subprocess.run is original_run and subprocess.Popen is original_popen   # stub removed
    assert all(p.read_bytes() == b for p, b in before.items())                     # inputs only copied
    assert r["1-control"].status == bk.CONTROL_OK
    assert r["1"].status == bk.BLOCKED and "accepted the edited log" in r["1"].observed
    assert "result lines other than input SHA-256 lines differ: yes" in r["1"].observed
    assert r["2"].status == bk.BLOCKED and "not in the plan" in r["2"].observed
    # Pins today's behaviour (reported, not fixed): a second final result silently replaces the first.
    assert r["3"].status == bk.GOT_THROUGH and "later (appended)" in r["3"].observed
    for gid in ("4a", "4b", "4b-bis", "4c", "4d"):
        assert r[gid].status == bk.BLOCKED, r[gid].line()
        assert "claude called: no" in r[gid].observed and "files written: none" in r[gid].observed
    assert "ApiKeySetError" in r["4a"].observed and "exit code 2" in r["4d"].observed
    assert all(r[p].status == bk.BLOCKED for p in ("5a", "5b", "5c", "5d", "5e", "5f", "5h"))
    assert r["5g"].status == bk.CONTROL_OK
    assert not [x for x in r.values() if x.status in (bk.ERROR, bk.CONTROL_FAILED)]


def test_gate_stub_blocks_and_records_subprocess_calls(bk, tmp_path):
    with bk._sealed(tmp_path) as stub:
        with pytest.raises(OSError, match="blocked"):
            subprocess.run(["claude", "-p"])
    assert stub.non_git() == [["claude", "-p"]]


def test_result_line_format(bk):
    line = bk.Result("9", "An attack", "refuses", "refused", bk.BLOCKED).line()
    assert line == "[9] An attack | expected: refuses | observed: refused | BLOCKED"


def test_summary_counts(bk):
    rs = [bk.Result("1", "a", "e", "o", bk.BLOCKED), bk.Result("2", "a", "e", "o", bk.GOT_THROUGH),
          bk.Result("3", "a", "e", "o", bk.CONTROL_OK)]
    assert bk.summary(rs) == "Summary: 3 lines — 1 BLOCKED, 1 GOT THROUGH, 1 OK (control). Got through: 2."
