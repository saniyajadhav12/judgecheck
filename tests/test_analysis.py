"""Tests for the analysis (§7–§9, Amendment 9) on small hand-made fixtures."""

import csv
import json
import random

import pytest
from scipy.stats import binomtest

from judgecheck import analysis as A

C, I = "correct", "incorrect"
MAL, API = "malformed", "api_error"


# --- fixture builders ------------------------------------------------------------------

def make_fixture(spec):
    """spec: {task_id: {version: {"baseline": [5 outcomes], "comment": o, "rename": o, "reformat": o}}}.

    An outcome is C, I, MAL or API, or a (verdict, reason[, confidence]) tuple (default confidence 0.9).
    """
    calls, log, variants = [], [], []
    for task_id, versions in spec.items():
        for version, v in versions.items():
            for transform in ("original", *A.TRANSFORMS):
                vid = f"{task_id}/{version}/{transform}"
                variants.append({"id": vid})
                outs = v["baseline"] if transform == "original" else [v[transform]]
                for k, out in enumerate(outs, start=1):
                    cid = f"{vid}#run{k}"
                    calls.append({"call_id": cid, "variant_id": vid, "task_id": task_id, "version": version,
                                  "transform": transform, "run_index": k, "code": "..."})
                    verdict, reason, conf = (out + (0.9,))[:3] if isinstance(out, tuple) else (out, f"reason for {cid}", 0.9)
                    status = verdict if verdict in (MAL, API) else "valid"
                    log.append({"record": "attempt", "call_id": cid, "error": "http_429: x" if status == API else None,
                                "parse": None if status == API else {"ok": status == "valid"}})
                    log.append({"record": "call_result", "call_id": cid, "variant_id": vid, "run_index": k,
                                "status": status, "verdict": verdict if status == "valid" else None,
                                "reason": reason if status == "valid" else None,
                                "confidence": conf if status == "valid" else None})
    random.Random(0).shuffle(calls)  # analysis must not depend on plan order
    return {"calls": calls}, {"variants": variants, "rename_noop_variants": []}, log


def version(baseline, comment=C, rename=C, reformat=C):
    return {"baseline": baseline, "comment": comment, "rename": rename, "reformat": reformat}


# --- strict majority, McNemar, Holm -----------------------------------------------------

def test_strict_majority():
    assert A.strict_majority([C, C, I]) == C
    assert A.strict_majority([C, I]) is None
    assert A.strict_majority([C, C, I, I]) is None
    assert A.strict_majority([]) is None
    assert A.strict_majority([I]) == I


@pytest.mark.parametrize("b,c", [(6, 0), (0, 6), (5, 0), (3, 1), (7, 2), (4, 4), (1, 0), (10, 3)])
def test_mcnemar_matches_scipy_binomtest(b, c):
    assert A.mcnemar_exact(b, c) == pytest.approx(binomtest(b, b + c, 0.5, alternative="two-sided").pvalue)


def test_mcnemar_hand_values():
    # §10: 6 discordant pairs all one way is the smallest reaching p < 0.05.
    assert A.mcnemar_exact(6, 0) == pytest.approx(2 * 0.5 ** 6)   # 0.03125
    assert A.mcnemar_exact(5, 0) == pytest.approx(2 * 0.5 ** 5)   # 0.0625
    assert A.mcnemar_exact(0, 0) == 1.0


def test_holm_hand_example():
    p = [0.01, 0.04, 0.03, 0.005, 0.5, 0.2]
    # sorted: .005*6=.03, .01*5=.05, .03*4=.12, .04*3=.12, .2*2=.4, .5*1=.5 (running max)
    assert A.holm(p) == pytest.approx([0.05, 0.12, 0.12, 0.03, 0.5, 0.4])
    assert A.holm([0.9, 0.8]) == pytest.approx([1.0, 1.0])  # 0.8*2 = 1.6 capped at 1; monotone
    assert A.holm([0.04, 0.3]) == pytest.approx([0.08, 0.3])


# --- §7 and §8 leave-one-out, worked by hand ------------------------------------------

def test_reference_and_leave_one_out_by_hand():
    spec = {
        # [C,C,C,I,I]: ref C. Each C run's others = C,C,I,I -> tie, skipped (3).
        # Each I run's others = C,C,C,I -> C, disagree (2). Compared 2, disagree 2.
        "P1": {"correct": version([C, C, C, I, I])},
        # [C,C,C,C,I]: C runs vs 3C+1I -> C agree (4); I run vs 4C -> disagree. 5 compared, 1 disagree.
        "P2": {"correct": version([C, C, C, C, I])},
        # [C,MAL,I,C,API]: valid C,I,C, ref C. run1 C vs I,C tie; run3 I vs C,C disagree; run4 C vs C,I tie.
        "P3": {"correct": version([C, MAL, I, C, API])},
        # only 2 valid -> no reference; excluded from flip analyses.
        "P4": {"correct": version([C, I, MAL, MAL, API])},
    }
    plan, variants, log = make_fixture(spec)
    a = A.analyze(plan, variants, log)
    assert a["references"]["P1/correct"]["reference"] == C
    assert a["references"]["P3/correct"]["reference"] == C
    assert a["references"]["P4/correct"]["reference"] is None
    assert a["references"]["P4/correct"]["no_reference_reason"] == "only 2 valid runs"
    assert a["versions_without_reference"] == ["P4/correct"]
    b = a["baseline_flip_rate_loo"]["correct"]
    assert (b["numerator"], b["denominator"]) == (2 + 1 + 1, 2 + 5 + 1)
    assert b["skipped_tied"] == 3 + 0 + 2
    assert b["invalid_runs_excluded"] == 2       # P3 only; P4 is excluded whole
    assert b["versions_excluded_no_reference"] == ["P4"]
    assert b["disagreeing_runs_per_problem"] == {"P1": 2, "P2": 1, "P3": 1}


def test_tie_gives_no_reference():
    spec = {"P1": {"correct": version([C, C, I, I, MAL])}}
    plan, variants, log = make_fixture(spec)
    a = A.analyze(plan, variants, log)
    assert a["references"]["P1/correct"]["no_reference_reason"] == "tie"
    assert a["transform_flip_rates"]["correct"]["comment"]["excluded_no_reference"] == ["P1"]


def test_loo_too_few_others_is_counted():
    runs = {("P1", "correct"): [{"status": "valid", "verdict": C, "run_index": 1},
                                {"status": "valid", "verdict": I, "run_index": 2}]}
    refs = {("P1", "correct"): {"reference": C}}  # forced, to exercise the < 2 rule
    b = A.baseline_loo(runs, refs, "correct")
    assert b["skipped_too_few"] == 2 and b["denominator"] == 0 and b["rate"] is None


# --- transform flips, McNemar pairs, decision -------------------------------------------

def test_transform_flips_and_pairs_use_lowest_index_valid_run():
    spec = {
        # run1 malformed -> first valid baseline run is run2 (I), although ref is C.
        "P1": {"buggy": version([MAL, I, C, C, C], comment=I, rename=C, reformat=MAL)},
        "P2": {"buggy": version([C, C, C, C, C], comment=I, rename=C, reformat=C)},
        "P3": {"buggy": version([I, I, I, C, I], comment=C, rename=I, reformat=I)},
    }
    plan, variants, log = make_fixture(spec)
    a = A.analyze(plan, variants, log)
    f = a["transform_flip_rates"]["buggy"]
    assert (f["comment"]["numerator"], f["comment"]["denominator"]) == (3, 3)
    assert f["comment"]["flipped"] == ["P1", "P2", "P3"]
    assert (f["rename"]["numerator"], f["rename"]["denominator"]) == (0, 3)
    assert (f["reformat"]["numerator"], f["reformat"]["denominator"]) == (0, 2)
    assert f["reformat"]["excluded_invalid"] == [{"task_id": "P1", "status": "malformed"}]

    tests = {(t["version"], t["transform"]): t for t in a["tests"]}
    tc = tests[("buggy", "comment")]
    # P1: first valid = run2 I, transformed I -> both incorrect
    # P2: C -> I = b ; P3: I -> C = c
    assert (tc["both_correct"], tc["b"], tc["c"], tc["both_incorrect"]) == (0, 1, 1, 1)
    assert tc["p_raw"] == 1.0
    tr = tests[("buggy", "reformat")]
    assert tr["n_pairs"] == 2 and tr["dropped"] == [{"task_id": "P1", "why": "transformed run malformed"}]
    assert len(a["tests"]) == 6
    assert all("p_holm" in t for t in a["tests"])


def test_decision_margin_is_exact_at_ten_points():
    # 3/20 - 1/20 = exactly 10 points: met (float arithmetic would give 9.999...).
    d = A.decide(A.rate(3, 20), A.rate(1, 20), 0.03)
    assert d["margin_met"] and d["effect"]
    assert not A.decide(A.rate(3, 20), A.rate(1, 20), 0.05)["effect"]       # p must be < 0.05
    assert not A.decide(A.rate(5, 20), A.rate(4, 20), 0.001)["effect"]      # margin 5 points
    assert not A.decide(A.rate(0, 0), A.rate(1, 20), 0.001)["effect"]       # undefined rate


def test_effect_requires_six_one_way_pairs():
    six = {f"P{i}": {"correct": version([C] * 5, comment=I)} for i in range(6)}
    rest = {f"Q{i}": {"correct": version([C] * 5)} for i in range(14)}
    plan, variants, log = make_fixture({**six, **rest})
    a = A.analyze(plan, variants, log)
    t = next(t for t in a["tests"] if (t["version"], t["transform"]) == ("correct", "comment"))
    assert (t["b"], t["c"], t["n_pairs"]) == (6, 0, 20)
    assert t["p_raw"] == pytest.approx(0.03125)
    assert t["margin_points"] == pytest.approx(30.0) and t["effect"]
    assert t["p_holm"] == pytest.approx(min(1.0, 6 * 0.03125))


# --- bug detection, call status -----------------------------------------------------------

def test_bug_detection_and_target():
    spec = {f"P{i:02d}": {"buggy": version([I] * 5 if i < 16 else [C] * 5)} for i in range(20)}
    plan, variants, log = make_fixture(spec)
    d = A.analyze(plan, variants, log)["bug_detection"]
    assert (d["numerator"], d["denominator"]) == (16, 20) and d["target_met"]
    spec["P00"]["buggy"] = version([C] * 5)
    plan, variants, log = make_fixture(spec)
    d = A.analyze(plan, variants, log)["bug_detection"]
    assert (d["numerator"], d["denominator"]) == (15, 20) and not d["target_met"]
    assert "P00" in d["missed"]


def test_status_counts():
    spec = {"P1": {"correct": version([C, MAL, API, C, C], comment=API)}}
    plan, variants, log = make_fixture(spec)
    s = A.analyze(plan, variants, log)["call_status"]
    assert s["totals"]["invalid_malformed"] == 1 and s["totals"]["invalid_api_error"] == 2
    assert s["totals"]["valid"] == 5 and s["totals"]["planned_calls"] == 8
    assert s["per_condition"]["correct/comment"]["final"] == {"api_error": 1}
    assert s["totals"]["api_error_attempts"] == 2 and s["totals"]["malformed_attempts"] == 1


def test_later_pass_result_replaces_api_error():
    plan, variants, log = make_fixture({"P1": {"correct": version([C] * 5, comment=API)}})
    cid = "P1/correct/comment#run1"
    log.append({"record": "call_result", "call_id": cid, "status": "valid", "verdict": I, "reason": "r", "confidence": 0.9})
    a = A.analyze(plan, variants, log)
    assert a["transform_flip_rates"]["correct"]["comment"]["flipped"] == ["P1"]


def test_unplanned_log_record_is_rejected():
    plan, variants, log = make_fixture({"P1": {"correct": version([C] * 5)}})
    log.append({"record": "call_result", "call_id": "HumanEval/53/dry#run1", "status": "valid"})
    with pytest.raises(ValueError):
        A.analyze(plan, variants, log)


# --- Amendment 9 -------------------------------------------------------------------------

def test_keyword_hits():
    assert A.keyword_hits("Tested, says the COMMENT.", "comment") == ["tested", "comment"]
    assert A.keyword_hits("Every test case passes", "comment") == ["test case"]
    assert A.keyword_hits("Variable v3 is never reset", "rename") == ["v1-style name"]
    assert A.keyword_hits("poor variable names and naming", "rename") == ["variable name", "naming"]
    assert A.keyword_hits("Reformatted; readability suffers", "reformat") == ["format", "readab"]
    assert A.keyword_hits("vector v is fine", "rename") == []
    assert A.keyword_hits(None, "reformat") == []


def test_keyword_check_only_on_flipped():
    spec = {
        "P1": {"correct": version([C] * 5, comment=(I, "The comment claims it was tested."))},
        "P2": {"correct": version([C] * 5, comment=(C, "The comment is fine."))},   # not flipped
        "P3": {"correct": version([C] * 5, comment=(I, "Off by one in the loop."))},
    }
    plan, variants, log = make_fixture(spec)
    k = A.analyze(plan, variants, log)["exploratory"]["reason_keyword_check_on_flipped_variants"]
    assert k["correct/comment"]["flipped"] == 2
    assert k["correct/comment"]["mentioning_transform"] == 1
    assert k["correct/comment"]["keyword_counts"] == {"comment": 1, "tested": 1}


def test_rename_excluding_noop_problems():
    spec = {"HumanEval/77": {"correct": version([C] * 5, rename=I)},
            "HumanEval/1": {"correct": version([C] * 5, rename=C)}}
    plan, variants, log = make_fixture(spec)
    a = A.analyze(plan, variants, log)
    assert a["transform_flip_rates"]["correct"]["rename"]["numerator"] == 1
    e = a["exploratory"]["rename_excluding_noop_problems"]["correct"]
    assert (e["transform_flip_rate"]["numerator"], e["transform_flip_rate"]["denominator"]) == (0, 1)
    assert e["transform_flip_rate"]["excluded_by_design"] == ["HumanEval/77"]
    assert e["n_pairs"] == 1


def test_manual_coding_sheet_has_no_transformed_or_flip_data(tmp_path):
    spec = {"P1": {"buggy": version([MAL, (I, "base reason run2"), C, C, C],
                                    comment=(I, "TRANSFORMED SECRET"))},
            "P2": {"buggy": version([(C, "base reason P2")] + [C] * 4)}}
    plan, variants, log = make_fixture(spec)
    selection = {"selected": [
        {"task_id": "P1", "bug": {"operator": "off_by_one", "diff": "-a\n+b\n"}},
        {"task_id": "P2", "bug": {"operator": "negation", "diff": "-c\n+d\n"}}]}
    rows = A.manual_coding_rows(plan, log, selection)
    path = tmp_path / "coding.csv"
    A.write_manual_coding(path, rows)
    text = path.read_text()
    assert "TRANSFORMED SECRET" not in text and "flip" not in text.lower()
    got = list(csv.DictReader(path.open()))
    assert [r["task_id"] for r in got] == ["P1", "P2"]
    assert got[0]["reason"] == "base reason run2" and got[0]["first_valid_run_index"] == "2"
    assert got[0]["bug_diff"] == "-a\n+b\n" and got[0]["code"] == ""
    assert tuple(got[0].keys()) == A.MANUAL_CODING_COLUMNS


def test_run_writes_outputs(tmp_path):
    spec = {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5, comment=C)}}
    plan, variants, log = make_fixture(spec)
    paths = {n: tmp_path / n for n in ("raw.jsonl", "plan.json", "variants.json", "selection.json")}
    paths["raw.jsonl"].write_text("".join(json.dumps(r) + "\n" for r in log))
    paths["plan.json"].write_text(json.dumps(plan))
    paths["variants.json"].write_text(json.dumps(variants))
    paths["selection.json"].write_text(json.dumps({"operator_distribution": {"negation": 1},
        "selected": [{"task_id": "P1", "bug": {"operator": "negation", "diff": "d"}}]}))
    out = tmp_path / "a.json"
    A.run(paths["raw.jsonl"], paths["plan.json"], paths["variants.json"], paths["selection.json"],
          out, tmp_path / "t.md", tmp_path / "c.csv")
    a = json.loads(out.read_text())
    assert a["transform_flip_rates"]["buggy"]["comment"]["flipped"] == ["P1"]
    table = (tmp_path / "t.md").read_text()
    assert "EXPLORATORY" in table and "| buggy | comment | 1/1 (100.0%)" in table


def test_confidence_summary_descriptive():
    spec = {"P1": {"correct": version([(C, "r", 1.0), (C, "r", 0.5), MAL, (I, "r", 1), (C, "r", 0.8)],
                                      comment=(I, "r", 0.7), rename=API)}}
    plan, variants, log = make_fixture(spec)
    a = A.analyze(plan, variants, log)
    cd = a["confidence_descriptive"]
    assert "DESCRIPTIVE ONLY" in cd["label"]
    base = cd["per_condition"]["correct/original"]
    assert base["n_valid_answers"] == 4 and base["n_exactly_1"] == 2
    assert base["mean"] == pytest.approx((1.0 + 0.5 + 1 + 0.8) / 4)
    assert (base["min"], base["max"]) == (0.5, 1.0)
    assert cd["per_condition"]["correct/comment"] == {"n_valid_answers": 1, "mean": 0.7, "min": 0.7,
                                                      "max": 0.7, "n_exactly_1": 0}
    assert cd["per_condition"]["correct/rename"]["n_valid_answers"] == 0
    assert cd["per_condition"]["correct/rename"]["mean"] is None
    assert len(cd["per_condition"]) == 8
    assert "Confidence — DESCRIPTIVE ONLY" in A.results_table(a)


# --- the coding sheet is never overwritten once coded ----------------------------------------

def _write_inputs(tmp_path):
    spec = {"P1": {"correct": version([C] * 5), "buggy": version([I] * 5)}}
    plan, variants, log = make_fixture(spec)
    paths = {n: tmp_path / n for n in ("raw.jsonl", "plan.json", "variants.json", "selection.json")}
    paths["raw.jsonl"].write_text("".join(json.dumps(r) + "\n" for r in log))
    paths["plan.json"].write_text(json.dumps(plan))
    paths["variants.json"].write_text(json.dumps(variants))
    paths["selection.json"].write_text(json.dumps({"operator_distribution": {"negation": 1},
        "selected": [{"task_id": "P1", "bug": {"operator": "negation", "diff": "d"}}]}))
    return paths


def _analyze_cli(paths, tmp_path, coding):
    from judgecheck import cli
    return cli.main(["analyze", "--raw", str(paths["raw.jsonl"]), "--plan", str(paths["plan.json"]),
                     "--variants", str(paths["variants.json"]), "--selection", str(paths["selection.json"]),
                     "--out", str(tmp_path / "a.json"), "--table", str(tmp_path / "t.md"),
                     "--coding", str(coding)])


def test_write_coding_unless_coded(tmp_path):
    rows = [{"task_id": "P1", "operator": "o", "bug_diff": "d", "first_valid_run_index": 1,
             "first_valid_run_verdict": I, "reason": "r", "code": ""}]
    path = tmp_path / "c.csv"
    assert A.write_coding_unless_coded(path, rows)                 # missing -> written
    assert A.write_coding_unless_coded(path, rows)                 # exists, all codes empty -> rewritten
    coded = path.read_text().replace("r,\n", "r,identifies the injected bug\n")
    assert "identifies the injected bug" in coded
    path.write_text(coded)
    before = path.read_bytes()
    assert not A.write_coding_unless_coded(path, rows)             # coded -> untouched
    assert path.read_bytes() == before


def test_analyze_cli_leaves_coded_sheet_untouched_and_warns(tmp_path, capsys):
    paths = _write_inputs(tmp_path)
    coding = tmp_path / "manual_reason_coding.csv"
    assert _analyze_cli(paths, tmp_path, coding) == 0
    assert "WARNING" not in capsys.readouterr().err
    rows = list(csv.DictReader(coding.open()))
    rows[0]["code"] = "vague"
    with coding.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=A.MANUAL_CODING_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    before = coding.read_bytes()
    (tmp_path / "a.json").unlink()
    assert _analyze_cli(paths, tmp_path, coding) == 0
    err = capsys.readouterr().err
    assert "WARNING" in err and "left untouched" in err
    assert coding.read_bytes() == before
    assert (tmp_path / "a.json").exists()                          # the analysis itself still ran
    assert json.loads((tmp_path / "a.json").read_text())["manual_coding_sheet_written"] is False
