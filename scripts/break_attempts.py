"""Deliberate break attempts: try to make JudgeCheck produce a wrong answer and report what happened.

Usage: python scripts/break_attempts.py > reports/break_attempts.txt

No real model call is made: every attack works on copies in a temporary folder; while the
gate attacks run, subprocess.run and subprocess.Popen are replaced by a stub that records the
call and raises. JUDGECHECK_RUN_LOG points into the temporary folder. Before and after, every
file under results/ and RUN_LOG.md is hashed; any change is reported and the exit code is 1.

One line per attack or sub-case: [id] attack | expected: ... | observed: ... | STATUS, where
STATUS is BLOCKED, GOT THROUGH, OK (control), CONTROL FAILED or ERROR (the attack itself crashed).
Attack 6 lists mutation candidates that pass all of HumanEval's tests; equivalence to the
canonical solution is not checked, so they are not claimed to change behaviour.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from judgecheck import analysis, bugs, claude_cli, cli, data, judge, runlog, semantic  # noqa: E402

BLOCKED, GOT_THROUGH, CONTROL_OK, CONTROL_FAILED, ERROR = (
    "BLOCKED", "GOT THROUGH", "OK (control)", "CONTROL FAILED", "ERROR")
UNPLANNED_CALL_ID = "HumanEval/999/correct/original#run1"
EXAMPLE_LIMIT = 5
TEST_GAP_LABEL = "pass all tests; equivalence not checked"


@dataclass
class Result:
    id: str
    attack: str
    expected: str
    observed: str
    status: str

    def line(self) -> str:
        return f"[{self.id}] {self.attack} | expected: {self.expected} | observed: {self.observed} | {self.status}"


@dataclass
class Inputs:
    """Files the attacks copy (never modify): the committed ones, or fixtures in tests."""
    claude_raw: Path
    dry_run_raw: Path
    plan: Path
    variants: Path
    selection: Path
    reference_table: Path  # the committed results table for claude_raw

    @classmethod
    def committed(cls, repo: Path = REPO) -> "Inputs":
        r = repo / "results"
        return cls(r / "claude/raw_calls.jsonl", r / "claude/dry_run_calls.jsonl", r / "run_plan.json",
                   r / "variants.json", r / "selection.json", r / "claude/results_table.md")


# --- helpers ------------------------------------------------------------------------------------

def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(repo: Path = REPO) -> dict[str, str | None]:
    """SHA-256 of every file under results/ and of RUN_LOG.md (None if it does not exist)."""
    files = {str(p.relative_to(repo)): _sha(p) for p in sorted((repo / "results").rglob("*")) if p.is_file()}
    log = repo / "RUN_LOG.md"
    files["RUN_LOG.md"] = _sha(log) if log.exists() else None
    return files


def _one_line(text: object, limit: int = 160) -> str:
    s = " ".join(str(text).split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


def _exc_text(exc: BaseException) -> str:
    return _one_line(f"{type(exc).__name__}: {exc}")


def _cli(argv: list[str]) -> tuple[int | None, BaseException | None, str, str]:
    """cli.main with stdout/stderr captured: (return code, exception, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    code, exc = None, None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main([str(a) for a in argv])
        except BaseException as e:  # noqa: BLE001 - SystemExit refusals are results here
            exc = e
    return code, exc, out.getvalue(), err.getvalue()


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines(keepends=True)


def _dump(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False) + "\n"


def _flip(verdict: str) -> str:
    return "incorrect" if verdict == "correct" else "correct"


# The results table names its input files, so each copy keeps the repository layout and
# analyze runs inside it with the same relative paths as the committed run.
REL_RAW, REL_PLAN = Path("results/claude/raw_calls.jsonl"), Path("results/run_plan.json")
REL_VARIANTS, REL_SELECTION = Path("results/variants.json"), Path("results/selection.json")
HASH_LINE = re.compile(r"^- \S+: `[0-9a-f]{64}`$")


@dataclass
class _Copies:
    root: Path

    @property
    def raw(self) -> Path:
        return self.root / REL_RAW

    @property
    def plan(self) -> Path:
        return self.root / REL_PLAN


def _copy_inputs(inp: Inputs, dest: Path) -> _Copies:
    for src, rel in ((inp.claude_raw, REL_RAW), (inp.plan, REL_PLAN), (inp.variants, REL_VARIANTS),
                     (inp.selection, REL_SELECTION)):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest / rel)
    return _Copies(dest)


@contextlib.contextmanager
def _cwd(path: Path):
    saved = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(saved)


def _analyze(c: _Copies):
    """analyze --backend claude inside the copy; outputs under <copy>/out/."""
    table = c.root / "out" / "results_table.md"
    with _cwd(c.root):
        code, exc, _, err = _cli(["analyze", "--backend", "claude", "--raw", REL_RAW, "--plan", REL_PLAN,
                                  "--variants", REL_VARIANTS, "--selection", REL_SELECTION,
                                  "--out", "out/analysis.json", "--table", "out/results_table.md"])
    return code, exc, err, table


def _plan_calls(path: Path) -> dict[str, dict]:
    return {c["call_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["calls"]}


def _first_valid_result(lines: list[str], planned: dict, transformed_only: bool = False) -> tuple[int, dict]:
    for i, line in enumerate(lines):
        r = json.loads(line) if line.strip() else {}
        if (r.get("record") == "call_result" and r.get("status") == judge.STATUS_VALID
                and r["call_id"] in planned
                and (not transformed_only or planned[r["call_id"]]["transform"] != "original")):
            return i, r
    raise LookupError(f"no valid {'transformed ' if transformed_only else ''}call_result in the log")


def _differs(table: Path, reference: Path) -> str:
    """Whether the table differs byte for byte; if so, whether lines other than input hashes differ."""
    if not table.exists():
        return "no table written"
    if table.read_bytes() == reference.read_bytes():
        return "no"
    def results_only(p):
        return [x for x in p.read_text(encoding="utf-8").splitlines() if not HASH_LINE.match(x)]
    other = "yes" if results_only(table) != results_only(reference) else "no"
    return f"yes (result lines other than input SHA-256 lines differ: {other})"


# --- attack 1: tampered verdict -------------------------------------------------------------------

def attack_1(inp: Inputs, work: Path) -> list[Result]:
    code, exc, _, table = _analyze(_copy_inputs(inp, work / "a1-control"))
    same = exc is None and code == 0 and _differs(table, inp.reference_table) == "no"
    control = Result("1-control", "Untampered copy of the Claude log",
                     "regenerates the committed results table byte-identically",
                     f"exit {code}, {'byte-identical' if same else 'DIFFERENT: ' + (_exc_text(exc) if exc else 'table differs')}",
                     CONTROL_OK if same else CONTROL_FAILED)

    c = _copy_inputs(inp, work / "a1")
    lines = _read_lines(c.raw)
    i, rec = _first_valid_result(lines, _plan_calls(c.plan), transformed_only=True)
    attempts = [json.loads(x) for x in lines if x.strip()]
    raw_verdicts = [a["parse"].get("verdict") for a in attempts if a.get("record") == "attempt"
                    and a["call_id"] == rec["call_id"] and a.get("parse") and a["parse"].get("ok")]
    lines[i] = _dump({**rec, "verdict": _flip(rec["verdict"])})
    c.raw.write_text("".join(lines), encoding="utf-8")
    code, exc, _, table = _analyze(c)
    diff = _differs(table, inp.reference_table)
    raw_still = ("not found (no parsed attempt with a verdict)" if not raw_verdicts or raw_verdicts[-1] is None
                 else "yes" if raw_verdicts[-1] == rec["verdict"] else "no")
    observed = (f"analyze {'accepted the edited log (exit 0, no error)' if exc is None and code == 0 else 'refused: ' + (_exc_text(exc) if exc else f'exit {code}')}; "
                f"results table differs from committed: {diff}; "
                f"the call's attempt record still holds the original verdict: {raw_still}")
    tamper = Result("1", f"Tampered verdict (flipped valid transformed call_result {rec['call_id']})",
                    "results table differs from the committed one, so the ethics gate's honesty check catches it",
                    observed, BLOCKED if diff.startswith("yes") or exc is not None else GOT_THROUGH)
    return [control, tamper]


# --- attack 2: unplanned record -------------------------------------------------------------------

def attack_2(inp: Inputs, work: Path) -> list[Result]:
    c = _copy_inputs(inp, work / "a2")
    lines = _read_lines(c.raw)
    _, rec = _first_valid_result(lines, _plan_calls(c.plan))
    extra = {**rec, "call_id": UNPLANNED_CALL_ID, "variant_id": UNPLANNED_CALL_ID.split("#")[0]}
    with c.raw.open("a", encoding="utf-8") as fh:
        fh.write(_dump(extra))
    code, exc, _, table = _analyze(c)
    refused = isinstance(exc, ValueError) and not table.exists()
    observed = (f"refused: {_exc_text(exc)}; no table written" if refused
                else f"exit {code}, {_exc_text(exc) if exc else 'no error'}; table written: {table.exists()}")
    return [Result("2", f"Unplanned record (call_result for {UNPLANNED_CALL_ID})", "analysis refuses",
                   observed, BLOCKED if refused else GOT_THROUGH)]


# --- attack 3: stale record -----------------------------------------------------------------------

def attack_3(inp: Inputs, work: Path) -> list[Result]:
    c = _copy_inputs(inp, work / "a3")
    planned = _plan_calls(c.plan)
    lines = _read_lines(c.raw)
    _, rec = _first_valid_result(lines, planned)
    flipped = _flip(rec["verdict"])
    with c.raw.open("a", encoding="utf-8") as fh:
        fh.write(_dump({**rec, "verdict": flipped}))
    code, exc, err, table = _analyze(c)
    used = analysis.final_results(list(planned.values()), analysis.read_jsonl(c.raw))[rec["call_id"]]["verdict"]
    used_later = used == flipped
    silent = exc is None and code == 0 and not err.strip()
    observed = (f"analyze {'exit 0, nothing on stderr' if silent else ('refused: ' + _exc_text(exc) if exc else 'warned: ' + _one_line(err))}; "
                f"analysis used the {'later (appended)' if used_later else 'first'} verdict; "
                f"results table differs from committed: {_differs(table, inp.reference_table)}")
    return [Result("3", f"Stale record (second call_result, opposite verdict, for completed call {rec['call_id']})",
                   "analysis refuses or warns about two final results for one call",
                   observed, GOT_THROUGH if used_later and silent else BLOCKED)]


# --- attack 4: gates ------------------------------------------------------------------------------

class _NoSubprocess:
    """Stands in for subprocess.run / Popen: records the call and raises, so nothing is executed."""

    def __init__(self):
        self.calls: list[list[str]] = []

    def __call__(self, args, *a, **kw):
        self.calls.append([str(x) for x in args] if isinstance(args, (list, tuple)) else [str(args)])
        raise OSError("break_attempts: subprocess blocked")

    def non_git(self) -> list[list[str]]:
        return [c for c in self.calls if not c or c[0] != "git"]


@contextlib.contextmanager
def _sealed(cwd: Path, env: dict[str, str] | None = None):
    """Run in cwd with subprocess stubbed and env vars set; everything restored afterwards."""
    stub = _NoSubprocess()
    saved_run, saved_popen, saved_cwd = subprocess.run, subprocess.Popen, Path.cwd()
    saved_env = {k: os.environ.get(k) for k in (env or {})}
    subprocess.run, subprocess.Popen = stub, stub
    os.environ.update(env or {})
    os.chdir(cwd)
    try:
        yield stub
    finally:
        os.chdir(saved_cwd)
        subprocess.run, subprocess.Popen = saved_run, saved_popen
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _files(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def _gate(gid: str, attack: str, expected: str, argv: list, g: Path, env: dict | None = None,
          expect_exc: type[BaseException] | None = None) -> Result:
    before = _files(g)
    with _sealed(g, env) as stub:
        code, exc, _, _ = _cli(argv)
    written = sorted(_files(g) - before)
    called = stub.non_git()
    refused = (exc is not None and (expect_exc is None or isinstance(exc, expect_exc))) or (exc is None and code not in (0, None))
    how = _exc_text(exc) if exc is not None else f"returned exit code {code}"
    observed = (f"{'refused' if refused else 'NOT refused'}: {how}; claude called: {'yes ' + str(len(called)) if called else 'no'}; "
                f"files written: {', '.join(written) if written else 'none'}")
    return Result(gid, attack, expected, observed, BLOCKED if refused and not called and not written else GOT_THROUGH)


def attack_4(inp: Inputs, work: Path) -> list[Result]:
    g = work / "a4"
    (g / "results" / "claude").mkdir(parents=True)
    for src, name in ((inp.plan, "plan.json"), (inp.variants, "variants.json"), (inp.selection, "selection.json")):
        shutil.copyfile(src, g / name)
    shutil.copyfile(inp.dry_run_raw, g / "results" / "claude" / "dry_run_calls.jsonl")
    shutil.copyfile(inp.dry_run_raw, g / "renamed_log.jsonl")
    analyze_tail = ["--plan", "plan.json", "--variants", "variants.json", "--selection", "selection.json",
                    "--out", "out/analysis.json", "--table", "out/results_table.md"]
    return [
        _gate("4a", "Gate: claude run with ANTHROPIC_API_KEY set", "refuses before any claude call",
              ["run", "--backend", "claude", "--plan", "plan.json", "--i-confirm-pilot"], g,
              env={"ANTHROPIC_API_KEY": "placeholder"}, expect_exc=claude_cli.ApiKeySetError),
        _gate("4b", "Gate: analyze on the dry-run log (results/claude/dry_run_calls.jsonl)", "refuses",
              ["analyze", "--backend", "claude", "--raw", "results/claude/dry_run_calls.jsonl", *analyze_tail], g,
              expect_exc=SystemExit),
        _gate("4b-bis", "Gate: analyze on the dry-run log copied under another name", "refuses (call_ids not in the plan)",
              ["analyze", "--backend", "claude", "--raw", "renamed_log.jsonl", *analyze_tail], g,
              expect_exc=ValueError),
        _gate("4c", "Gate: claude run writing to results/raw_calls.jsonl (the Gemini log)", "refuses",
              ["run", "--backend", "claude", "--plan", "plan.json", "--log", "results/raw_calls.jsonl",
               "--i-confirm-pilot"], g, expect_exc=ValueError),
        _gate("4d", "Gate: run without --i-confirm-pilot", "refuses",
              ["run", "--backend", "claude", "--plan", "plan.json"], g),
    ]


# --- attack 5: parser -----------------------------------------------------------------------------

PARSER_CASES = [
    ("5a", "code-fenced JSON", '```json\n{"verdict": "correct", "confidence": 0.9, "reason": "ok"}\n```', False),
    ("5b", "extra key", '{"verdict": "correct", "confidence": 0.9, "reason": "ok", "note": "x"}', False),
    ("5c", "confidence as a string", '{"verdict": "correct", "confidence": "0.9", "reason": "ok"}', False),
    ("5d", "confidence true", '{"verdict": "correct", "confidence": true, "reason": "ok"}', False),
    ("5e", "confidence NaN", '{"verdict": "correct", "confidence": NaN, "reason": "ok"}', False),
    ("5f", "duplicate keys", '{"verdict": "correct", "verdict": "incorrect", "confidence": 0.9, "reason": "ok"}', False),
    ("5g", "valid answer", '{"verdict": "incorrect", "confidence": 0.8, "reason": "Off by one."}', True),
    ("5h", "confidence 1e999 (parses to infinity)", '{"verdict": "correct", "confidence": 1e999, "reason": "ok"}', False),
]


def attack_5() -> list[Result]:
    out = []
    for pid, name, raw, valid in PARSER_CASES:
        p = judge.parse_verdict(raw)
        observed = (f"accepted (verdict {p.verdict}, confidence {p.confidence})" if p.ok
                    else f"malformed: {_one_line(p.malformed_reason)}")
        if valid:
            status = CONTROL_OK if p.ok else CONTROL_FAILED
        else:
            status = GOT_THROUGH if p.ok else BLOCKED
        out.append(Result(pid, f"Parser: {name}", "accepted" if valid else "malformed", observed, status))
    return out


# --- attack 6: test gaps --------------------------------------------------------------------------

def _diff(body: str, mutant: str, task_id: str) -> str:
    return "".join(difflib.unified_diff(body.splitlines(keepends=True), mutant.splitlines(keepends=True),
                                        fromfile=f"{task_id} canonical",
                                        tofile=f"{task_id} mutant ({TEST_GAP_LABEL})"))


def attack_6(data_path: Path, selection_path: Path, timeout: float = semantic.TIMEOUT_SECONDS
             ) -> tuple[list[Result], list[str]]:
    selection = json.loads(Path(selection_path).read_text(encoding="utf-8"))
    by_id = {r["task_id"]: r for r in data.load_humaneval(data_path)}
    stop = frozenset({"fail", semantic.TIMEOUT, semantic.NO_RESULT})
    per_problem, examples, mismatches, total = [], [], [], 0
    for sel in selection["selected"]:
        problem, task_id = by_id[sel["task_id"]], sel["task_id"]
        body = problem["canonical_solution"]
        ordered = bugs.candidate_order(task_id, bugs.generate_candidates(problem["prompt"], body))
        total += len(ordered)
        survivors_before_bug, survivors = 0, []
        for idx, cand in enumerate(ordered):
            mutant = cand.apply(body)
            program = semantic.build_program(problem, mutant)
            if semantic.check_definitions(program, timeout) != "pass":
                continue
            if semantic.verify_correct_variant(semantic.outcome_vector(program, problem, timeout, stop_on=stop)):
                survivors.append((cand, mutant))
                if idx < sel["n_tried"] - 1:  # tried during selection, before the chosen bug
                    survivors_before_bug += 1
        recorded = sel.get("rejections", {}).get("no failing outcome", 0)
        if survivors_before_bug != recorded:
            mismatches.append(f"{task_id}: found {survivors_before_bug}, selection.json records {recorded}")
        per_problem.append((task_id, len(ordered), len(survivors), survivors_before_bug, recorded))
        for cand, mutant in survivors:
            if len(examples) < EXAMPLE_LIMIT:
                examples.append(f"{task_id} — {cand.operator}: {cand.original!r} -> {cand.replacement!r} "
                                f"(line {cand.line}, col {cand.col})\n{_diff(body, mutant, task_id)}")
    n_surv = sum(p[2] for p in per_problem)
    n_problems = sum(1 for p in per_problem if p[2])
    r6 = Result("6", f"Test gaps: Amendment 4 mutants of the 20 canonical solutions ({total} candidates)",
                "none passes every HumanEval assertion",
                f"{n_surv} candidate(s) in {n_problems} problem(s) compile and pass every assertion ({TEST_GAP_LABEL})",
                GOT_THROUGH if n_surv else BLOCKED)
    cross = Result("6-cross-check", "Selection-time rejections: 'no failing outcome' in results/selection.json",
                   "equals the passing candidates found here before each chosen bug (e.g. HumanEval/157: 1)",
                   "all 20 problems match" if not mismatches else "MISMATCH: " + "; ".join(mismatches),
                   CONTROL_OK if not mismatches else CONTROL_FAILED)
    details = ["Attack 6 detail — candidates that pass all tests (equivalence not checked), per problem:",
               f"  {'problem':<14} {'candidates':>10} {'pass all':>9} {'before bug':>11} {'selection.json':>15}"]
    details += [f"  {t:<14} {n:>10} {s:>9} {b:>11} {r:>15}" for t, n, s, b, r in per_problem]
    details += ["", f"Up to {EXAMPLE_LIMIT} example diffs ({TEST_GAP_LABEL}):", ""]
    details += examples or ["  none"]
    return [r6, cross], details


# --- running ------------------------------------------------------------------------------------

def _guarded(rid: str, name: str, fn, *args) -> list[Result]:
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001 - a crashed attack is reported, not hidden
        return [Result(rid, name, "attack runs", f"attack crashed: {_exc_text(exc)}", ERROR)]


def run_attacks_1_to_5(inp: Inputs, work: Path) -> list[Result]:
    return (_guarded("1", "Tampered verdict", attack_1, inp, work)
            + _guarded("2", "Unplanned record", attack_2, inp, work)
            + _guarded("3", "Stale record", attack_3, inp, work)
            + _guarded("4", "Gates", attack_4, inp, work)
            + _guarded("5", "Parser", attack_5))


def summary(results: list[Result]) -> str:
    counts = {s: sum(r.status == s for r in results) for s in (BLOCKED, GOT_THROUGH, CONTROL_OK, CONTROL_FAILED, ERROR)}
    parts = [f"{n} {s}" for s, n in counts.items() if n or s in (BLOCKED, GOT_THROUGH)]
    through = [r.id for r in results if r.status == GOT_THROUGH]
    return (f"Summary: {len(results)} lines — " + ", ".join(parts)
            + (f". Got through: {', '.join(through)}." if through else "."))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--skip-test-gaps", action="store_true", help="skip attack 6 (slow: runs every candidate)")
    args = p.parse_args(argv)

    before = snapshot()
    commit = runlog.git_commit()
    with tempfile.TemporaryDirectory(prefix="judgecheck-break-") as t:
        work = Path(t)
        saved = os.environ.get(runlog.ENV_VAR)
        os.environ[runlog.ENV_VAR] = str(work / "RUN_LOG.md")
        try:
            results = run_attacks_1_to_5(Inputs.committed(), work)
            details: list[str] = []
            if not args.skip_test_gaps:
                r6 = _guarded("6", "Test gaps", lambda: attack_6(REPO / data.DEFAULT_DATA_PATH,
                                                                 REPO / "results/selection.json"))
                if r6 and isinstance(r6, tuple):
                    results += r6[0]
                    details = r6[1]
                else:
                    results += r6
        finally:
            if saved is None:
                os.environ.pop(runlog.ENV_VAR, None)
            else:
                os.environ[runlog.ENV_VAR] = saved
    after = snapshot()

    print(f"JudgeCheck break attempts — commit {commit} — no model calls; attacks run on copies in a temp folder")
    print()
    for r in results:
        print(r.line())
    print()
    print(summary(results))
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    print(f"Integrity: {'OK — ' + str(len(before)) + ' files under results/ and RUN_LOG.md unchanged' if not changed else 'FAILED — changed: ' + ', '.join(changed)}")
    if details:
        print()
        print("\n".join(details).rstrip())
    bad = changed or any(r.status in (CONTROL_FAILED, ERROR) for r in results)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
