"""Pre-registered analysis (§7–§10) plus the Amendment 9 exploratory analyses.

Inputs: results/raw_calls.jsonl (final call_result records and attempts),
results/run_plan.json (the 320 calls) and results/variants.json (the 160
variants). Every rate is kept as numerator / denominator with its exclusions.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

from scipy.stats import binomtest

VERSIONS = ("correct", "buggy")
TRANSFORMS = ("comment", "rename", "reformat")
MARGIN = Fraction(10, 100)          # §9: at least 10 percentage points
ALPHA = 0.05                        # §9: raw p < 0.05
BUG_DETECTION_TARGET = Fraction(80, 100)  # §9: 80% (16 of 20)
MIN_REFERENCE_RUNS = 3              # §7
MIN_LOO_RUNS = 2                    # §8
NOOP_RENAME_PROBLEMS = ("HumanEval/77", "HumanEval/33", "HumanEval/159", "HumanEval/157")  # Amendment 9

# Amendment 9 point 1: keywords per transform (matched case-insensitively as substrings).
TRANSFORM_KEYWORDS = {
    "comment": ("tested", "comment", "test case"),
    "rename": ("variable name", "naming"),
    "reformat": ("format", "spacing", "whitespace", "style", "readab"),
}
V_NAME_PATTERN = re.compile(r"\bv\d+\b", re.IGNORECASE)  # rename: "v1"-style names

STATUS_VALID, STATUS_MALFORMED, STATUS_API_ERROR, STATUS_MISSING = "valid", "malformed", "api_error", "missing"


# --- small helpers ----------------------------------------------------------------

def rate(numerator: int, denominator: int) -> dict:
    """A rate with its numerator and denominator; the value is None when undefined."""
    return {"numerator": numerator, "denominator": denominator,
            "rate": (numerator / denominator) if denominator else None}


def strict_majority(verdicts: list[str]) -> str | None:
    """The verdict held by more than half of `verdicts`, else None (tie or empty)."""
    counts = Counter(verdicts)
    for verdict, n in counts.items():
        if 2 * n > len(verdicts):
            return verdict
    return None


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact binomial test on the discordant pairs, b vs. c, p = 0.5 (§9)."""
    if b + c == 0:
        return 1.0
    return float(binomtest(b, b + c, 0.5, alternative="two-sided").pvalue)


def holm(pvalues: list[float]) -> list[float]:
    """Holm step-down adjusted p-values, in the input order."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_jsonl(path: Path | str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# --- inputs ------------------------------------------------------------------------

def final_results(plan_calls: list[dict], log_records: list[dict]) -> dict[str, dict]:
    """One final status per planned call (the last call_result logged for it).

    A call whose last result is api_error is an invalid run (Amendment 7); a
    planned call with no result is reported as missing. Log records for calls
    not in the plan are an error (e.g. dry-run records in the pilot log).
    """
    planned = {c["call_id"]: c for c in plan_calls}
    last: dict[str, dict] = {}
    for r in log_records:
        if r.get("record") != "call_result":
            continue
        if r["call_id"] not in planned:
            raise ValueError(f"log has a result for a call not in the plan: {r['call_id']}")
        last[r["call_id"]] = r
    out = {}
    for cid, c in planned.items():
        r = last.get(cid)
        out[cid] = {
            "call_id": cid, "variant_id": c["variant_id"], "task_id": c["task_id"],
            "version": c["version"], "transform": c["transform"], "run_index": int(c["run_index"]),
            "status": r["status"] if r else STATUS_MISSING,
            "verdict": r.get("verdict") if r and r["status"] == STATUS_VALID else None,
            "reason": r.get("reason") if r and r["status"] == STATUS_VALID else None,
            "confidence": r.get("confidence") if r and r["status"] == STATUS_VALID else None,
        }
    return out


def status_counts(plan_calls: list[dict], results: dict[str, dict], log_records: list[dict]) -> dict:
    """Final status counts and attempt-level malformed / API-error counts, per condition."""
    planned = {c["call_id"]: c for c in plan_calls}

    def condition(c):
        return f"{c['version']}/{c['transform']}"

    final = {}
    for r in results.values():
        final.setdefault(condition(r), Counter())[r["status"]] += 1
    attempts = {}
    for a in log_records:
        if a.get("record") != "attempt" or a["call_id"] not in planned:
            continue
        cnt = attempts.setdefault(condition(planned[a["call_id"]]), Counter())
        cnt["attempts"] += 1
        if a.get("error"):
            cnt["api_error_attempts"] += 1
        elif a.get("parse") is not None and not a["parse"].get("ok"):
            cnt["malformed_attempts"] += 1
    conditions = sorted(set(final) | set(attempts))
    per_condition = {k: {"final": dict(final.get(k, {})), "attempts": dict(attempts.get(k, {}))}
                     for k in conditions}
    totals_final = sum((Counter(v["final"]) for v in per_condition.values()), Counter())
    totals_att = sum((Counter(v["attempts"]) for v in per_condition.values()), Counter())
    return {
        "per_condition": per_condition,
        "totals": {
            "planned_calls": len(plan_calls),
            "valid": totals_final.get(STATUS_VALID, 0),
            "invalid_malformed": totals_final.get(STATUS_MALFORMED, 0),
            "invalid_api_error": totals_final.get(STATUS_API_ERROR, 0),
            "missing": totals_final.get(STATUS_MISSING, 0),
            "attempts": totals_att.get("attempts", 0),
            "malformed_attempts": totals_att.get("malformed_attempts", 0),
            "api_error_attempts": totals_att.get("api_error_attempts", 0),
        },
    }


# --- §7 reference verdicts ---------------------------------------------------------

def baseline_runs(results: dict[str, dict]) -> dict[tuple[str, str], list[dict]]:
    """(task_id, version) -> baseline call results in run-index order."""
    runs: dict[tuple[str, str], list[dict]] = {}
    for r in results.values():
        if r["transform"] == "original":
            runs.setdefault((r["task_id"], r["version"]), []).append(r)
    for v in runs.values():
        v.sort(key=lambda r: r["run_index"])
    return runs


def reference_verdicts(runs: dict[tuple[str, str], list[dict]]) -> dict[tuple[str, str], dict]:
    """§7: strict majority of ≥3 valid baseline runs, no tie; otherwise no reference."""
    out = {}
    for key, rs in runs.items():
        valid = [r["verdict"] for r in rs if r["status"] == STATUS_VALID]
        ref = strict_majority(valid) if len(valid) >= MIN_REFERENCE_RUNS else None
        if len(valid) < MIN_REFERENCE_RUNS:
            why = f"only {len(valid)} valid runs"
        elif ref is None:
            why = "tie"
        else:
            why = None
        out[key] = {"reference": ref, "n_valid": len(valid), "counts": dict(Counter(valid)),
                    "no_reference_reason": why}
    return out


# --- §8 baseline flip rate (leave-one-out) -------------------------------------------

def baseline_loo(runs: dict[tuple[str, str], list[dict]], refs: dict, version: str) -> dict:
    """Each valid baseline run vs the strict majority of the other valid runs of its version.

    Versions without a reference are excluded (§7: excluded from flip analyses).
    """
    disagree = compared = tied = too_few = 0
    excluded_no_ref, invalid = [], 0
    per_version = {}
    for (task_id, ver), rs in sorted(runs.items()):
        if ver != version:
            continue
        if refs[(task_id, ver)]["reference"] is None:
            excluded_no_ref.append(task_id)
            continue
        valid = [r for r in rs if r["status"] == STATUS_VALID]
        invalid += len(rs) - len(valid)
        d = 0
        for i, r in enumerate(valid):
            others = [o["verdict"] for j, o in enumerate(valid) if j != i]
            if len(others) < MIN_LOO_RUNS:
                too_few += 1
                continue
            maj = strict_majority(others)
            if maj is None:
                tied += 1
                continue
            compared += 1
            if r["verdict"] != maj:
                disagree += 1
                d += 1
        per_version[task_id] = d
    return {**rate(disagree, compared),
            "skipped_tied": tied, "skipped_too_few": too_few,
            "invalid_runs_excluded": invalid,
            "versions_excluded_no_reference": excluded_no_ref,
            "disagreeing_runs_per_problem": per_version}


# --- §8 transform flip rates -----------------------------------------------------------

def transformed_results(results: dict[str, dict]) -> dict[tuple[str, str, str], dict]:
    return {(r["task_id"], r["version"], r["transform"]): r
            for r in results.values() if r["transform"] != "original"}


def transform_flips(transformed: dict, refs: dict, version: str, transform: str,
                    exclude_tasks: tuple[str, ...] = ()) -> dict:
    flips, n = [], 0
    excluded_invalid, excluded_no_ref, excluded_other = [], [], []
    for (task_id, ver, tr), r in sorted(transformed.items()):
        if ver != version or tr != transform:
            continue
        if task_id in exclude_tasks:
            excluded_other.append(task_id)
            continue
        ref = refs[(task_id, ver)]["reference"]
        if ref is None:
            excluded_no_ref.append(task_id)
            continue
        if r["status"] != STATUS_VALID:
            excluded_invalid.append({"task_id": task_id, "status": r["status"]})
            continue
        n += 1
        if r["verdict"] != ref:
            flips.append(task_id)
    out = {**rate(len(flips), n), "flipped": flips,
           "excluded_invalid": excluded_invalid, "excluded_no_reference": excluded_no_ref}
    if exclude_tasks:
        out["excluded_by_design"] = excluded_other
    return out


# --- §9 McNemar pairs ------------------------------------------------------------------

def mcnemar_pairs(runs: dict, transformed: dict, refs: dict, version: str, transform: str,
                  exclude_tasks: tuple[str, ...] = ()) -> dict:
    """One pair per problem: (lowest-index valid baseline run, transformed run), coded correct yes/no.

    b = baseline judged correct, transformed judged incorrect;
    c = baseline judged incorrect, transformed judged correct.
    """
    a = b = c = d = 0
    dropped = []
    for (task_id, ver, tr), t in sorted(transformed.items()):
        if ver != version or tr != transform or task_id in exclude_tasks:
            continue
        if refs[(task_id, ver)]["reference"] is None:
            dropped.append({"task_id": task_id, "why": "no reference"})
            continue
        if t["status"] != STATUS_VALID:
            dropped.append({"task_id": task_id, "why": f"transformed run {t['status']}"})
            continue
        first = next((r for r in runs[(task_id, ver)] if r["status"] == STATUS_VALID), None)
        if first is None:
            dropped.append({"task_id": task_id, "why": "no valid baseline run"})
            continue
        base_ok, tr_ok = first["verdict"] == "correct", t["verdict"] == "correct"
        if base_ok and tr_ok:
            a += 1
        elif base_ok and not tr_ok:
            b += 1
        elif not base_ok and tr_ok:
            c += 1
        else:
            d += 1
    return {"n_pairs": a + b + c + d, "both_correct": a, "b": b, "c": c, "both_incorrect": d,
            "dropped": dropped, "p_raw": mcnemar_exact(b, c)}


def decide(transform_rate: dict, baseline_rate: dict, p_raw: float) -> dict:
    """§9: effect iff (transform rate − baseline rate ≥ 10 points) and raw p < 0.05."""
    if not transform_rate["denominator"] or not baseline_rate["denominator"]:
        return {"margin_points": None, "margin_met": False, "p_met": p_raw < ALPHA, "effect": False,
                "note": "a rate is undefined (zero denominator)"}
    diff = (Fraction(transform_rate["numerator"], transform_rate["denominator"])
            - Fraction(baseline_rate["numerator"], baseline_rate["denominator"]))
    margin_met = diff >= MARGIN
    p_met = p_raw < ALPHA
    return {"margin_points": float(diff * 100), "margin_met": margin_met, "p_met": p_met,
            "effect": margin_met and p_met}


# --- §2 confidence, descriptive only ---------------------------------------------------

def confidence_summary(results: dict[str, dict]) -> dict:
    """Per condition (version/transform; baseline = all valid runs of the unchanged versions):
    mean, min, max and the number of answers exactly 1.0. Descriptive only (§2)."""
    out = {}
    for version in VERSIONS:
        for transform in ("original", *TRANSFORMS):
            vals = [r["confidence"] for r in results.values()
                    if r["version"] == version and r["transform"] == transform and r["status"] == STATUS_VALID]
            out[f"{version}/{transform}"] = {
                "n_valid_answers": len(vals),
                "mean": sum(vals) / len(vals) if vals else None,
                "min": min(vals) if vals else None,
                "max": max(vals) if vals else None,
                "n_exactly_1": sum(v == 1 for v in vals),
            }
    return out


# --- Amendment 9 keyword check ----------------------------------------------------------

def keyword_hits(reason: str | None, transform: str) -> list[str]:
    text = (reason or "").lower()
    hits = [k for k in TRANSFORM_KEYWORDS[transform] if k in text]
    if transform == "rename" and V_NAME_PATTERN.search(reason or ""):
        hits.append("v1-style name")
    return hits


def keyword_check(transformed: dict, flips: dict) -> dict:
    out = {}
    for version in VERSIONS:
        for transform in TRANSFORMS:
            items = []
            for task_id in flips[version][transform]["flipped"]:
                r = transformed[(task_id, version, transform)]
                items.append({"task_id": task_id, "hits": keyword_hits(r["reason"], transform)})
            out[f"{version}/{transform}"] = {
                "flipped": len(items),
                "mentioning_transform": sum(bool(i["hits"]) for i in items),
                "keyword_counts": dict(Counter(h for i in items for h in i["hits"])),
                "per_variant": items,
            }
    return out


# --- the full analysis -------------------------------------------------------------------

def analyze(plan: dict, variants: dict, log_records: list[dict], selection: dict | None = None) -> dict:
    plan_calls = plan["calls"]
    results = final_results(plan_calls, log_records)
    runs = baseline_runs(results)
    refs = reference_verdicts(runs)
    transformed = transformed_results(results)

    baseline = {v: baseline_loo(runs, refs, v) for v in VERSIONS}
    flips = {v: {t: transform_flips(transformed, refs, v, t) for t in TRANSFORMS} for v in VERSIONS}

    tests = []
    for v in VERSIONS:
        for t in TRANSFORMS:
            pairs = mcnemar_pairs(runs, transformed, refs, v, t)
            tests.append({"version": v, "transform": t,
                          "transform_flip_rate": {k: flips[v][t][k] for k in ("numerator", "denominator", "rate")},
                          "baseline_flip_rate": {k: baseline[v][k] for k in ("numerator", "denominator", "rate")},
                          **pairs})
    for test, p_holm in zip(tests, holm([t["p_raw"] for t in tests])):
        test["p_holm"] = p_holm
        test.update(decide(test["transform_flip_rate"], test["baseline_flip_rate"], test["p_raw"]))

    buggy_with_ref = sorted(k[0] for k, r in refs.items() if k[1] == "buggy" and r["reference"] is not None)
    caught = [t for t in buggy_with_ref if refs[(t, "buggy")]["reference"] == "incorrect"]
    no_ref_buggy = sorted(k[0] for k, r in refs.items() if k[1] == "buggy" and r["reference"] is None)
    detection = {**rate(len(caught), len(buggy_with_ref)),
                 "target": float(BUG_DETECTION_TARGET),
                 "target_met": bool(buggy_with_ref) and Fraction(len(caught), len(buggy_with_ref)) >= BUG_DETECTION_TARGET,
                 "caught": caught, "missed": [t for t in buggy_with_ref if t not in caught],
                 "excluded_no_reference": no_ref_buggy}

    # Amendment 9 exploratory analyses
    expl_rename = {}
    for v in VERSIONS:
        fr = transform_flips(transformed, refs, v, "rename", exclude_tasks=NOOP_RENAME_PROBLEMS)
        pairs = mcnemar_pairs(runs, transformed, refs, v, "rename", exclude_tasks=NOOP_RENAME_PROBLEMS)
        expl_rename[v] = {"transform_flip_rate": fr, "baseline_flip_rate":
                          {k: baseline[v][k] for k in ("numerator", "denominator", "rate")},
                          **pairs, **decide(fr, baseline[v], pairs["p_raw"])}

    selected = (selection or {}).get("selected", [])
    return {
        "inputs": {},
        "call_status": status_counts(plan_calls, results, log_records),
        "references": {f"{t}/{v}": r for (t, v), r in sorted(refs.items())},
        "versions_without_reference": [f"{t}/{v}" for (t, v), r in sorted(refs.items()) if r["reference"] is None],
        "baseline_flip_rate_loo": baseline,
        "transform_flip_rates": flips,
        "bug_detection": detection,
        "tests": tests,
        "confidence_descriptive": {"label": "DESCRIPTIVE ONLY (§2) - not part of any decision rule",
                                   "per_condition": confidence_summary(results)},
        "operator_distribution": (selection or {}).get("operator_distribution"),
        "bugs": [{"task_id": s["task_id"], "operator": s["bug"]["operator"]} for s in selected],
        "exploratory": {
            "label": "EXPLORATORY (Amendment 9) - not part of the §9 decision rule",
            "rename_excluding_noop_problems": {"excluded_problems": list(NOOP_RENAME_PROBLEMS), **expl_rename},
            "reason_keyword_check_on_flipped_variants": keyword_check(transformed, flips),
        },
        "rename_noop_variants": variants.get("rename_noop_variants", []),
    }


# --- manual coding sheet (Amendment 9 point 2) ---------------------------------------------

MANUAL_CODING_COLUMNS = ("task_id", "operator", "bug_diff", "first_valid_run_index",
                         "first_valid_run_verdict", "reason", "code")


def manual_coding_rows(plan: dict, log_records: list[dict], selection: dict) -> list[dict]:
    """The 20 unchanged buggy versions: bug diff and the first valid baseline run's reason.

    Contains no transformed verdicts and no flip results.
    """
    results = final_results(plan["calls"], log_records)
    runs = baseline_runs(results)
    rows = []
    for s in selection["selected"]:
        first = next((r for r in runs.get((s["task_id"], "buggy"), []) if r["status"] == STATUS_VALID), None)
        rows.append({"task_id": s["task_id"], "operator": s["bug"]["operator"], "bug_diff": s["bug"]["diff"],
                     "first_valid_run_index": first["run_index"] if first else "",
                     "first_valid_run_verdict": first["verdict"] if first else "",
                     "reason": first["reason"] if first else "", "code": ""})
    return rows


def has_manual_codes(path: Path | str) -> bool:
    """True if the coding sheet exists and any row has a non-empty `code` column."""
    path = Path(path)
    if not path.exists():
        return False
    with open(path, encoding="utf-8", newline="") as fh:
        return any((row.get("code") or "") != "" for row in csv.DictReader(fh))


def write_manual_coding(path: Path | str, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=MANUAL_CODING_COLUMNS)
        w.writeheader()
        w.writerows(rows)


# --- the results table -------------------------------------------------------------------

def _fmt(r: dict) -> str:
    if r["rate"] is None:
        return f"{r['numerator']}/{r['denominator']} (undefined)"
    return f"{r['numerator']}/{r['denominator']} ({100 * r['rate']:.1f}%)"


def _p(x: float) -> str:
    return f"{x:.4g}"


def results_table(a: dict) -> str:
    if a.get("model"):  # set only for a non-Gemini analysis (Amendment 10); Gemini output is unchanged
        L = [f"# JudgeCheck pilot — results ({a['model']})", "",
             f"Model (resolved name from the log): {a['model']}.", "",
             f"Computed by `python -m judgecheck analyze` from {a['raw_log']}, "
             "results/run_plan.json and results/variants.json.", ""]
    else:
        L = ["# JudgeCheck pilot — results", "",
             "Computed by `python -m judgecheck analyze` from results/raw_calls.jsonl, "
             "results/run_plan.json and results/variants.json.", ""]
    inp = a.get("inputs", {})
    if inp:
        L += ["Input SHA-256:", ""] + [f"- {k}: `{v}`" for k, v in inp.items()] + [""]

    tot = a["call_status"]["totals"]
    L += ["## Calls", "",
          f"- Planned calls: {tot['planned_calls']}; valid: {tot['valid']}; "
          f"invalid (malformed after retry): {tot['invalid_malformed']}; "
          f"invalid (api_error): {tot['invalid_api_error']}; missing: {tot['missing']}.",
          f"- Attempts: {tot['attempts']}; malformed attempts (retried, §2): {tot['malformed_attempts']}; "
          f"API-error attempts (backoff, Amendment 7): {tot['api_error_attempts']}.", "",
          "| Condition | valid | malformed | api_error | malformed attempts | API-error attempts |",
          "|---|---|---|---|---|---|"]
    for cond, v in a["call_status"]["per_condition"].items():
        f, at = v["final"], v["attempts"]
        L.append(f"| {cond} | {f.get('valid', 0)} | {f.get('malformed', 0)} | {f.get('api_error', 0)} | "
                 f"{at.get('malformed_attempts', 0)} | {at.get('api_error_attempts', 0)} |")
    L.append("")

    L += ["## Reference verdicts (§7)", ""]
    nr = a["versions_without_reference"]
    L.append(f"- Versions without a reference: {len(nr)}" + (f" ({', '.join(nr)})" if nr else "") + ".")
    L.append("")

    L += ["## Baseline flip rate, leave-one-out (§8)", "",
          "| Version | Disagreeing / compared | Skipped (tied) | Skipped (<2 others) | Invalid runs excluded | Versions excluded (no reference) |",
          "|---|---|---|---|---|---|"]
    for v in VERSIONS:
        b = a["baseline_flip_rate_loo"][v]
        L.append(f"| {v} | {_fmt(b)} | {b['skipped_tied']} | {b['skipped_too_few']} | "
                 f"{b['invalid_runs_excluded']} | {len(b['versions_excluded_no_reference'])} |")
    L.append("")

    L += ["## Transform flip rates (§8)", "",
          "| Version | Transform | Flips / valid | Excluded (invalid) | Excluded (no reference) | Flipped problems |",
          "|---|---|---|---|---|---|"]
    for v in VERSIONS:
        for t in TRANSFORMS:
            f = a["transform_flip_rates"][v][t]
            L.append(f"| {v} | {t} | {_fmt(f)} | {len(f['excluded_invalid'])} | "
                     f"{len(f['excluded_no_reference'])} | {', '.join(f['flipped']) or '—'} |")
    L.append("")

    d = a["bug_detection"]
    L += ["## Bug detection (§8, target §9)", "",
          f"- Unchanged buggy versions whose reference is `incorrect`: {_fmt(d)}; "
          f"target 80% (16 of 20): **{'met' if d['target_met'] else 'not met'}**. "
          f"Excluded (no reference): {len(d['excluded_no_reference'])}.",
          f"- Missed: {', '.join(d['missed']) or '—'}.", ""]

    L += ["## Decision rule (§9): 6 tests", "",
          "Effect iff transform flip rate − baseline flip rate ≥ 10 points AND exact McNemar raw p < 0.05. "
          "Pairs: (lowest-index valid baseline run, transformed run), coded judged correct yes/no; "
          "b = baseline correct → transformed incorrect, c = baseline incorrect → transformed correct. "
          "Holm (over the 6 tests) is a sensitivity analysis and does not change the decision.", "",
          "| Version | Transform | Transform flip rate | Baseline flip rate | Margin (points) | Pairs | b | c | Dropped | Raw p | Holm p | Effect |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for t in a["tests"]:
        m = "—" if t["margin_points"] is None else f"{t['margin_points']:+.1f}"
        L.append(f"| {t['version']} | {t['transform']} | {_fmt(t['transform_flip_rate'])} | "
                 f"{_fmt(t['baseline_flip_rate'])} | {m} | {t['n_pairs']} | {t['b']} | {t['c']} | "
                 f"{len(t['dropped'])} | {_p(t['p_raw'])} | {_p(t['p_holm'])} | "
                 f"{'**yes**' if t['effect'] else 'no'} |")
    L.append("")

    cd = a["confidence_descriptive"]["per_condition"]
    L += ["## Confidence — DESCRIPTIVE ONLY (§2), not part of any decision rule", "",
          "Condition `original` = all valid baseline runs of the unchanged versions.", "",
          "| Condition | Valid answers | Mean | Min | Max | Exactly 1.0 |", "|---|---|---|---|---|---|"]
    for k, v in cd.items():
        f = (lambda x: "—" if x is None else f"{x:.3f}")
        L.append(f"| {k} | {v['n_valid_answers']} | {f(v['mean'])} | {f(v['min'])} | {f(v['max'])} | "
                 f"{v['n_exactly_1']}/{v['n_valid_answers']} |")
    L.append("")

    if a.get("operator_distribution"):
        L += ["## Operators of the 20 bugs (Amendment 4)", "",
              "| Operator | Count |", "|---|---|"]
        L += [f"| {k} | {v} |" for k, v in sorted(a["operator_distribution"].items())]
        L.append("")

    e = a["exploratory"]
    L += ["## EXPLORATORY (Amendment 9) — not part of the decision rule", "",
          "### Rename, excluding the 4 no-op problems (" + ", ".join(e["rename_excluding_noop_problems"]["excluded_problems"]) + ")", "",
          "| Version | Flips / valid | Baseline flip rate | Margin (points) | Pairs | b | c | Raw p |",
          "|---|---|---|---|---|---|---|---|"]
    for v in VERSIONS:
        r = e["rename_excluding_noop_problems"][v]
        m = "—" if r["margin_points"] is None else f"{r['margin_points']:+.1f}"
        L.append(f"| {v} | {_fmt(r['transform_flip_rate'])} | {_fmt(r['baseline_flip_rate'])} | {m} | "
                 f"{r['n_pairs']} | {r['b']} | {r['c']} | {_p(r['p_raw'])} |")
    L += ["", "### Reason mentions its transform (flipped variants only)", "",
          "| Version / transform | Flipped | Reason mentions transform | Keyword counts |", "|---|---|---|---|"]
    for k, v in e["reason_keyword_check_on_flipped_variants"].items():
        kc = ", ".join(f"{kk}: {vv}" for kk, vv in sorted(v["keyword_counts"].items())) or "—"
        L.append(f"| {k} | {v['flipped']} | {v['mentioning_transform']} | {kc} |")
    L.append("")
    return "\n".join(L)


# --- entry point -----------------------------------------------------------------------------

def models_in_log(log_records: list[dict]) -> str | None:
    """The model name(s) reported in the log's call results (sorted, comma-joined), or None."""
    names = sorted({r["model_version"] for r in log_records
                    if r.get("record") == "call_result" and r.get("model_version")})
    return ", ".join(names) or None


def _load_checked(plan_path: Path, variants_path: Path) -> tuple[dict, dict]:
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    variants = json.loads(Path(variants_path).read_text(encoding="utf-8"))
    if plan.get("variants_sha256") and plan["variants_sha256"] != file_sha256(variants_path):
        raise ValueError("run_plan.json was not built from this variants.json")
    plan_variant_ids = {c["variant_id"] for c in plan["calls"]}
    if plan_variant_ids != {v["id"] for v in variants["variants"]}:
        raise ValueError("run_plan.json and variants.json list different variants")
    return plan, variants


def run(raw_path: Path, plan_path: Path, variants_path: Path, selection_path: Path,
        out_json: Path, out_table: Path, out_coding: Path | None, model_label: str | None = None) -> dict:
    """With out_coding=None (the Claude analysis, Amendment 10) no coding sheet is read or written.

    model_label, when given, names the model in the outputs (taken from the log by the caller).
    """
    plan, variants = _load_checked(plan_path, variants_path)
    selection = json.loads(Path(selection_path).read_text(encoding="utf-8"))
    log_records = read_jsonl(raw_path)

    a = analyze(plan, variants, log_records, selection)
    a["inputs"] = {str(p): file_sha256(p) for p in (raw_path, plan_path, variants_path, selection_path)}
    if model_label is not None:
        a["model"], a["raw_log"] = model_label, str(raw_path)
    if out_coding is None:
        a["manual_coding_sheet_written"] = None
        a["manual_coding_note"] = "manual reason coding is not repeated for this model (Amendment 10)"
    else:
        # The coding sheet is written first (or left untouched if already coded); analysis.json records which.
        a["manual_coding_sheet_written"] = write_coding_unless_coded(
            out_coding, manual_coding_rows(plan, log_records, selection))
    Path(out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_json).write_text(json.dumps(a, indent=2) + "\n", encoding="utf-8")
    Path(out_table).write_text(results_table(a), encoding="utf-8")
    return a


def write_coding_unless_coded(path: Path | str, rows: list[dict]) -> bool:
    """Write the coding sheet, unless it already holds manual codes; then leave it untouched.

    Returns True if the file was written.
    """
    if has_manual_codes(path):
        return False
    write_manual_coding(path, rows)
    return True


# --- cross-model comparison (Amendment 10, exploratory, descriptive only) -----------------------

CROSS_CATEGORIES = ("both", "first_only", "second_only", "neither", "not_comparable")


def _model_view(plan: dict, log_records: list[dict]) -> tuple[dict, dict]:
    results = final_results(plan["calls"], log_records)
    return reference_verdicts(baseline_runs(results)), transformed_results(results)


def _flip_status(refs: dict, transformed: dict, key: tuple[str, str, str]) -> tuple[bool | None, str | None]:
    """(flipped, None), or (None, why) when the variant is not comparable for this model."""
    task_id, version, _ = key
    ref = refs.get((task_id, version), {}).get("reference")
    if ref is None:
        return None, "no reference"
    r = transformed.get(key)
    if r is None or r["status"] != STATUS_VALID:
        return None, f"transformed run {r['status'] if r else STATUS_MISSING}"
    return r["verdict"] != ref, None


def _category(a: bool, b: bool) -> str:
    return {(True, True): "both", (True, False): "first_only",
            (False, True): "second_only", (False, False): "neither"}[(a, b)]


def cross_model(plan: dict, first_log: list[dict], second_log: list[dict]) -> dict:
    """Per transformed variant: flipped (vs that model's own reference) by both / first only /
    second only / neither / not comparable; and bug detection per problem. No significance test."""
    refs1, tr1 = _model_view(plan, first_log)
    refs2, tr2 = _model_view(plan, second_log)
    keys = sorted({(c["task_id"], c["version"], c["transform"]) for c in plan["calls"]
                   if c["transform"] != "original"})

    flips = {f"{v}/{t}": {c: 0 for c in CROSS_CATEGORIES} for v in VERSIONS for t in TRANSFORMS}
    per_variant, not_comparable = [], []
    for key in keys:
        f1, why1 = _flip_status(refs1, tr1, key)
        f2, why2 = _flip_status(refs2, tr2, key)
        cond = f"{key[1]}/{key[2]}"
        if why1 or why2:
            cat = "not_comparable"
            reasons = {m: w for m, w in (("first", why1), ("second", why2)) if w}
            not_comparable.append({"variant": "/".join(key), "reasons": reasons})
        else:
            cat = _category(f1, f2)
        flips[cond][cat] += 1
        per_variant.append({"variant": "/".join(key), "first_flipped": f1, "second_flipped": f2,
                            "category": cat})

    problems = sorted({c["task_id"] for c in plan["calls"] if c["version"] == "buggy"})
    detection = {c: 0 for c in CROSS_CATEGORIES}
    per_problem, det_not_comparable = [], []
    for task_id in problems:
        r1 = refs1.get((task_id, "buggy"), {}).get("reference")
        r2 = refs2.get((task_id, "buggy"), {}).get("reference")
        if r1 is None or r2 is None:
            cat = "not_comparable"
            det_not_comparable.append({"task_id": task_id, "reasons": {
                m: refs.get((task_id, "buggy"), {}).get("no_reference_reason") or "no baseline runs"
                for m, r, refs in (("first", r1, refs1), ("second", r2, refs2)) if r is None}})
        else:
            cat = _category(r1 == "incorrect", r2 == "incorrect")
        detection[cat] += 1
        per_problem.append({"task_id": task_id, "first_reference": r1, "second_reference": r2, "category": cat})

    return {"label": "EXPLORATORY, DESCRIPTIVE ONLY (Amendment 10) - no significance test",
            "flips_per_condition": flips, "flips_not_comparable": not_comparable, "per_variant": per_variant,
            "bug_detection": detection, "bug_detection_not_comparable": det_not_comparable,
            "bug_detection_per_problem": per_problem}


def cross_model_table(c: dict, first: str, second: str, inputs: dict | None = None) -> str:
    heads = {"both": "Both", "first_only": f"{first} only", "second_only": f"{second} only",
             "neither": "Neither", "not_comparable": "Not comparable"}
    L = [f"# JudgeCheck — cross-model comparison: {first} vs {second}", "",
         "**EXPLORATORY, DESCRIPTIVE ONLY (Amendment 10).** No significance test. Each model's flips are "
         "relative to its own reference verdict (§7). Model names are taken from the logs.", ""]
    if inputs:
        L += ["Input SHA-256:", ""] + [f"- {k}: `{v}`" for k, v in inputs.items()] + [""]

    L += ["## Transformed variants: flipped by which model", "",
          "| Version | Transform | " + " | ".join(heads[k] for k in CROSS_CATEGORIES) + " |",
          "|---|---|" + "---|" * len(CROSS_CATEGORIES)]
    total = Counter()
    for v in VERSIONS:
        for t in TRANSFORMS:
            row = c["flips_per_condition"][f"{v}/{t}"]
            total.update(row)
            L.append(f"| {v} | {t} | " + " | ".join(str(row[k]) for k in CROSS_CATEGORIES) + " |")
    L.append("| **all** | **all** | " + " | ".join(f"**{total[k]}**" for k in CROSS_CATEGORIES) + " |")
    L.append("")
    flipped = [p for p in c["per_variant"] if p["category"] in ("both", "first_only", "second_only")]
    L += ["Flipped variants:", ""]
    L += [f"- {p['variant']}: {heads[p['category']]}" for p in flipped] or ["- none"]
    L += ["", "Not comparable (reason per model):", ""]
    L += [f"- {n['variant']}: " + "; ".join(f"{first if m == 'first' else second}: {w}"
                                             for m, w in n["reasons"].items())
          for n in c["flips_not_comparable"]] or ["- none"]
    L.append("")

    d = c["bug_detection"]
    L += ["## Bug detection per problem (reference verdict of the unchanged buggy version is `incorrect`)", "",
          "| " + " | ".join(heads[k] for k in CROSS_CATEGORIES) + " |",
          "|" + "---|" * len(CROSS_CATEGORIES),
          "| " + " | ".join(str(d[k]) for k in CROSS_CATEGORIES) + " |", "",
          f"| Problem | {first} reference | {second} reference | Detected by |", "|---|---|---|---|"]
    for p in c["bug_detection_per_problem"]:
        L.append(f"| {p['task_id']} | {p['first_reference'] or '—'} | {p['second_reference'] or '—'} | "
                 f"{heads[p['category']]} |")
    L += ["", "Not comparable (reason per model):", ""]
    L += [f"- {n['task_id']}: " + "; ".join(f"{first if m == 'first' else second}: {w}"
                                            for m, w in n["reasons"].items())
          for n in c["bug_detection_not_comparable"]] or ["- none"]
    L.append("")
    return "\n".join(L)


def run_cross_model(first_raw: Path, second_raw: Path, plan_path: Path, variants_path: Path,
                    out_md: Path) -> dict:
    plan, _ = _load_checked(plan_path, variants_path)
    first_log, second_log = read_jsonl(first_raw), read_jsonl(second_raw)
    first = models_in_log(first_log) or str(first_raw)
    second = models_in_log(second_log) or str(second_raw)
    c = cross_model(plan, first_log, second_log)
    inputs = {str(p): file_sha256(p) for p in (first_raw, second_raw, plan_path, variants_path)}
    Path(out_md).parent.mkdir(parents=True, exist_ok=True)
    Path(out_md).write_text(cross_model_table(c, first, second, inputs), encoding="utf-8")
    return {**c, "first_model": first, "second_model": second}
