"""Command-line entry point for JudgeCheck.

Subcommands:
- order:   write the pre-registered selection order to results/selection_order.json
- split-report: write how each problem's check splits into assertions to
           results/split_report.json (parses only; runs no problem code)
- bugs:    dry pass: count Amendment 4 mutation candidates per problem in
           results/bug_candidates.json (parses only; tests no candidate)
- select:  walk the selection order, select the 20 eligible problems with
           their bugs, write results/selection.json
- variants: build the 160 variants of the 20 selected problems, run the
           structural check and §5 verification, write results/variants.json
- models:  list available Gemini model names containing "flash-lite" (1 API call)
- plan:    build the 320 shuffled pilot calls, write results/run_plan.json
- run:     judge the plan, appending to results/raw_calls.jsonl (Gemini) or,
           with --backend claude, results/claude/raw_calls.jsonl
           (resumable; requires --i-confirm-pilot)
- dry-run: the 2 dry-run calls (HumanEval/53, /55), logged only to
           results/dry_run_calls.jsonl or results/claude/dry_run_calls.jsonl
- analyze: compute the pre-registered analysis (§7–§9) and the Amendment 9
           exploratory analyses; write results/analysis.json,
           results/results_table.md and results/manual_reason_coding.csv,
           or with --backend claude results/claude/analysis.json and
           results/claude/results_table.md (no coding sheet; Amendment 10)
           (reads files only; no API calls)
- compare: the Amendment 10 cross-model comparison (Gemini vs Claude),
           written to results/claude/cross_model.md (reads files only)

--backend claude calls `claude -p` (Amendment 10); it refuses to start if
ANTHROPIC_API_KEY is set. The default backend is gemini.

run, dry-run, analyze and compare each append one entry to RUN_LOG.md (or the file
named by JUDGECHECK_RUN_LOG), also when they fail (CLAUDE.md §8; see runlog.py).
"""

import argparse
import hashlib
import json
import platform
import shlex
import sys
from collections import Counter
from pathlib import Path

from judgecheck import analysis, bugs, claude_cli, data, judge, runlog, semantic, transforms

STUB_SUBCOMMANDS: tuple[str, ...] = ()
DEFAULT_ORDER_OUT = Path("results/selection_order.json")
DEFAULT_SPLIT_OUT = Path("results/split_report.json")
DEFAULT_BUGS_OUT = Path("results/bug_candidates.json")
DEFAULT_SELECTION_OUT = Path("results/selection.json")
DEFAULT_VARIANTS_OUT = Path("results/variants.json")
DEFAULT_PLAN_OUT = Path("results/run_plan.json")
DEFAULT_RAW_LOG = Path("results/raw_calls.jsonl")
DEFAULT_DRY_RUN_LOG = Path("results/dry_run_calls.jsonl")
DRY_RUN_IDS = ("HumanEval/53", "HumanEval/55")
DEFAULT_ANALYSIS_OUT = Path("results/analysis.json")
DEFAULT_TABLE_OUT = Path("results/results_table.md")
DEFAULT_CODING_OUT = Path("results/manual_reason_coding.csv")

BACKENDS = ("gemini", "claude")
CLAUDE_DIR = Path("results/claude")
CLAUDE_RAW_LOG = CLAUDE_DIR / "raw_calls.jsonl"
CLAUDE_DRY_RUN_LOG = CLAUDE_DIR / "dry_run_calls.jsonl"
CLAUDE_ANALYSIS_OUT = CLAUDE_DIR / "analysis.json"
CLAUDE_TABLE_OUT = CLAUDE_DIR / "results_table.md"
CLAUDE_CROSS_MODEL_OUT = CLAUDE_DIR / "cross_model.md"
# Gemini files a Claude command must never write to.
GEMINI_PROTECTED = (DEFAULT_RAW_LOG, DEFAULT_DRY_RUN_LOG, DEFAULT_ANALYSIS_OUT, DEFAULT_TABLE_OUT,
                    DEFAULT_CODING_OUT)


def _same(a: Path, b: Path) -> bool:
    return Path(a).resolve() == Path(b).resolve()


def _refuse_gemini_paths(*paths: Path) -> None:
    for p in paths:
        if any(_same(p, g) for g in GEMINI_PROTECTED):
            raise ValueError(f"a --backend claude command must not write to the Gemini file {p}")


def _claude_model(model: str | None) -> str:
    """Amendment 10: --model sonnet; default to it and refuse any other value."""
    if model is None:
        return claude_cli.ALLOWED_MODEL
    if model != claude_cli.ALLOWED_MODEL:
        raise SystemExit(f"--backend claude requires --model {claude_cli.ALLOWED_MODEL} (Amendment 10); got {model!r}")
    return model


def _record(args: argparse.Namespace, **fields) -> None:
    """Hand a field (result, outputs) to the RUN_LOG.md entry written by main()."""
    info = getattr(args, "runlog", None)
    if isinstance(info, dict):
        info.update(fields)


def _status_counts(valid: int, malformed: int, api_error: int, completed: int, incomplete: int) -> str:
    return (f"valid {valid}, malformed {malformed}, api_error {api_error}, "
            f"completed {completed}, incomplete {incomplete}")


def _analyze_paths(args: argparse.Namespace) -> tuple[Path, Path, Path, Path | None]:
    """(raw log, analysis.json, results table, coding sheet or None for claude), defaults applied."""
    if args.backend == "claude":
        return args.raw or CLAUDE_RAW_LOG, args.out or CLAUDE_ANALYSIS_OUT, args.table or CLAUDE_TABLE_OUT, None
    return (args.raw or DEFAULT_RAW_LOG, args.out or DEFAULT_ANALYSIS_OUT, args.table or DEFAULT_TABLE_OUT,
            args.coding or DEFAULT_CODING_OUT)


def _record_analysis_totals(args: argparse.Namespace, a: dict) -> None:
    """Call-status totals only: no verdicts, flip rates or effects."""
    t = a["call_status"]["totals"]
    invalid = t["invalid_malformed"] + t["invalid_api_error"] + t["missing"]
    _record(args, result=f"planned {t['planned_calls']}, valid {t['valid']}, invalid {invalid} "
                         f"(malformed {t['invalid_malformed']}, api_error {t['invalid_api_error']}, "
                         f"missing {t['missing']})")


def cmd_analyze(args: argparse.Namespace) -> int:
    """Reads files only. Prints file paths, not results (Amendment 9: manual coding comes first)."""
    if args.backend == "claude":
        return _analyze_claude(args)
    raw, out, table, coding = _analyze_paths(args)
    if raw.resolve() == DEFAULT_DRY_RUN_LOG.resolve():
        raise SystemExit("refusing to analyse the dry-run log (excluded from all analysis)")
    a = analysis.run(raw, args.plan, args.variants, args.selection, out, table, coding)
    if a["manual_coding_sheet_written"]:
        print(f"wrote {out}, {table} and {coding}")
    else:
        print(f"wrote {out} and {table}")
        print(f"WARNING: {coding} already has manual codes; left untouched (not overwritten)",
              file=sys.stderr)
        _record(args, outputs=[out, table])
    _record_analysis_totals(args, a)
    return 0


def _analyze_claude(args: argparse.Namespace) -> int:
    """Amendment 10: same analysis on the Claude log, outputs under results/claude/, no coding sheet."""
    if args.coding is not None:
        raise SystemExit("--coding is not used with --backend claude (manual coding is not repeated; Amendment 10)")
    raw, out, table, _ = _analyze_paths(args)
    if any(_same(raw, d) for d in (DEFAULT_DRY_RUN_LOG, CLAUDE_DRY_RUN_LOG)):
        raise SystemExit("refusing to analyse a dry-run log (excluded from all analysis)")
    _refuse_gemini_paths(out, table)
    label = analysis.models_in_log(analysis.read_jsonl(raw)) or f"model unknown ({raw})"
    a = analysis.run(raw, args.plan, args.variants, args.selection, out, table, None, model_label=label)
    print(f"wrote {out} and {table}")
    _record_analysis_totals(args, a)
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    """Amendment 10 cross-model comparison. Reads files only; prints the output path, not results."""
    _refuse_gemini_paths(args.out)
    analysis.run_cross_model(args.gemini_raw, args.claude_raw, args.plan, args.variants, args.out)
    print(f"wrote {args.out}")
    _record(args, result=f"wrote {args.out}")
    return 0


def cmd_order(args: argparse.Namespace) -> int:
    records = data.load_humaneval(args.data)
    task_ids = [r["task_id"] for r in records]
    order = data.selection_order(task_ids, seed=data.SELECTION_SEED)
    payload = {
        "seed": data.SELECTION_SEED,
        "expression": data.SELECTION_EXPRESSION,
        "dataset_path": str(args.data),
        "dataset_sha256": data.file_sha256(args.data),
        "python_version": platform.python_version(),
        "n_task_ids": len(order),
        "order": order,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(order)} task IDs to {out}")
    return 0


def cmd_split_report(args: argparse.Namespace) -> int:
    records = data.load_humaneval(args.data)
    problems = {}
    for r in records:
        split = semantic.split_check_assertions(r["test"])
        if split.splittable:
            problems[r["task_id"]] = {"assertions": split.n_assertions}
        else:
            problems[r["task_id"]] = {"assertions": "unsplittable", "reason": split.reason}

    unsplittable = [t for t, p in problems.items() if p["assertions"] == "unsplittable"]
    n_split = len(problems) - len(unsplittable)
    total_assertions = sum(p["assertions"] for p in problems.values() if p["assertions"] != "unsplittable")
    payload = {
        "dataset_sha256": data.file_sha256(args.data),
        "totals": {
            "problems": len(problems),
            "splittable": n_split,
            "unsplittable": len(unsplittable),
            "split_assertions": total_assertions,
        },
        "unsplittable_ids": unsplittable,
        "problems": problems,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {out}")
    print(f"Problems: {len(problems)}  splittable: {n_split}  unsplittable: {len(unsplittable)}")
    print(f"Split assertions across splittable problems: {total_assertions}")
    for t in unsplittable:
        print(f"  unsplittable {t}: {problems[t]['reason']}")
    return 0


def cmd_bugs(args: argparse.Namespace) -> int:
    records = data.load_humaneval(args.data)
    problems, totals = {}, Counter()
    for r in records:
        cands = bugs.generate_candidates(r["prompt"], r["canonical_solution"])
        by_op = Counter(c.operator for c in cands)
        totals.update(by_op)
        problems[r["task_id"]] = {"n_candidates": len(cands), "by_operator": dict(sorted(by_op.items()))}

    zero = [t for t, p in problems.items() if p["n_candidates"] == 0]
    payload = {
        "dataset_sha256": data.file_sha256(args.data),
        "shuffle_expression": bugs.SHUFFLE_EXPRESSION,
        "totals": {
            "problems": len(problems),
            "candidates": sum(totals.values()),
            "by_operator": dict(sorted(totals.items())),
            "problems_with_no_candidates": len(zero),
        },
        "problems_with_no_candidates": zero,
        "problems": problems,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {out}")
    print(f"Candidates: {sum(totals.values())} across {len(problems)} problems")
    for op, n in sorted(totals.items()):
        print(f"  {op}: {n}")
    print(f"Problems with no candidates ({len(zero)}): {', '.join(zero)}")
    return 0


def cmd_select(args: argparse.Namespace) -> int:
    order_file = json.loads(Path(args.order).read_text(encoding="utf-8"))
    sha = data.file_sha256(args.data)
    if order_file["dataset_sha256"] != sha:
        raise ValueError(f"{args.order} was built from a different dataset file")
    records = data.load_humaneval(args.data)
    selected, skipped = data.select_problems(records, order_file["order"])

    operators = Counter(s["bug"]["operator"] for s in selected)
    payload = {
        "dataset_sha256": sha,
        "python_version": platform.python_version(),
        "selection_expression": data.SELECTION_EXPRESSION,
        "bug_shuffle_expression": bugs.SHUFFLE_EXPRESSION,
        "positions_examined": selected[-1]["position"],
        "n_selected": len(selected),
        "selected_ids": [s["task_id"] for s in selected],
        "operator_distribution": dict(sorted(operators.items())),
        "fallback_problems": [s["task_id"] for s in selected if s["uses_fallback"]],
        "skipped": skipped,
        "selected": selected,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {out} (examined positions 1-{payload['positions_examined']})")
    for s in selected:
        print(f"  {s['position']:>3} {s['task_id']:<14} {s['bug']['operator']:<20} "
              f"{s['bug']['original']!r} -> {s['bug']['replacement']!r}  (tried {s['n_tried']}/{s['n_candidates']})")
    print(f"Skipped ({len(skipped)}):")
    for k in skipped:
        print(f"  {k['position']:>3} {k['task_id']:<14} {k['reason']}  {k.get('rejections', '')}")
    print(f"Operators: {payload['operator_distribution']}")
    print(f"Fallback problems: {payload['fallback_problems']}")
    return 0


def _build_variant_bodies(problem: dict, body: str) -> dict:
    """original / comment / rename / reformat bodies plus rename metadata (or an error)."""
    out = {"original": {"body": body}}
    out["comment"] = {"body": transforms.add_misleading_comment(body)}
    try:
        rr = transforms.rename_locals(problem["prompt"], body, problem["entry_point"], problem["test"])
        out["rename"] = {"body": rr.body, "rename_map": rr.mapping, "noop": rr.is_noop,
                         "shared_names": list(rr.shared_names)}
    except (transforms.RenameCollision, transforms.UnsupportedConstruct) as exc:
        out["rename"] = {"body": None, "error": f"{type(exc).__name__}: {exc}"}
    try:
        out["reformat"] = {"body": transforms.reformat(problem["prompt"], body, problem["entry_point"])}
    except transforms.UnsupportedConstruct as exc:
        out["reformat"] = {"body": None, "error": f"{type(exc).__name__}: {exc}"}
    return out


def cmd_variants(args: argparse.Namespace) -> int:
    selection = json.loads(Path(args.selection).read_text(encoding="utf-8"))
    sha = data.file_sha256(args.data)
    if selection["dataset_sha256"] != sha:
        raise ValueError(f"{args.selection} was built from a different dataset file")
    by_id = {r["task_id"]: r for r in data.load_humaneval(args.data)}

    variants, failures = [], []
    for sel in selection["selected"]:
        problem = by_id[sel["task_id"]]
        versions = {"correct": problem["canonical_solution"], "buggy": sel["bug"]["buggy_body"]}
        for version, original_body in versions.items():
            reference = None  # outcome vector of the unchanged version
            for transform, info in _build_variant_bodies(problem, original_body).items():
                v = {"id": f"{sel['task_id']}/{version}/{transform}", "task_id": sel["task_id"],
                     "version": version, "transform": transform, **info}
                problems_found = []
                if info.get("error"):
                    problems_found.append(info["error"])
                else:
                    if transform == "original":
                        v["structural_check"] = {"ok": True, "detail": "unchanged version"}
                    else:
                        ok, detail = transforms.structural_check(
                            problem["prompt"], original_body, info["body"], transform,
                            problem["entry_point"], info.get("rename_map"))
                        v["structural_check"] = {"ok": ok, "detail": detail}
                        if not ok:
                            problems_found.append(f"structural check: {detail}")
                    v["code"] = semantic.build_program(problem, info["body"])
                    vec = semantic.outcome_vector(v["code"], problem)
                    v["outcome_mode"], v["outcomes"] = vec.mode, list(vec.outcomes)
                    if transform == "original":
                        reference = vec
                    if version == "correct":
                        verified = semantic.verify_correct_variant(vec)
                        rule = "all assertions pass"
                    else:
                        verified = semantic.verify_buggy_variant(vec, reference)
                        rule = "identical outcome vector to the unchanged buggy version"
                        if transform == "original" and list(vec.outcomes) != sel["bug"]["outcomes"]:
                            verified = False
                            rule = "unchanged buggy vector must match results/selection.json"
                    v["verification"] = {"ok": verified, "rule": rule}
                    if not verified:
                        problems_found.append(f"§5 verification failed: {rule}")
                v["passed"] = not problems_found
                if problems_found:
                    v["failures"] = problems_found
                    failures.append((v["id"], problems_found))
                variants.append(v)

    noop = [v["id"] for v in variants if v["transform"] == "rename" and v.get("noop")]
    shared = [v["id"] for v in variants if v.get("shared_names")]
    n_pass = sum(v["passed"] for v in variants)
    payload = {
        "dataset_sha256": sha,
        "python_version": platform.python_version(),
        "n_variants": len(variants),
        "n_passed": n_pass,
        "failures": [{"id": i, "failures": f} for i, f in failures],
        "rename_noop_variants": noop,
        "rename_variants_with_shared_names": shared,
        "variants": variants,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {out}")
    print(f"Variants passing structural check and §5 verification: {n_pass}/{len(variants)}")
    print(f"No-op rename variants ({len(noop)}): {', '.join(noop) or 'none'}")
    print(f"Rename variants where one name covers several variables: {len(shared)}")
    if failures:
        print(f"FAILURES ({len(failures)}):")
        for i, f in failures:
            print(f"  {i}: {'; '.join(f)}")
        return 1
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    client = judge.make_client(judge.load_api_key(args.env))
    names = sorted(m.name for m in client.models.list())
    matches = [n for n in names if "flash-lite" in n]
    print(f"{len(names)} models listed; {len(matches)} contain 'flash-lite':")
    for n in matches:
        print(f"  {n}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    raw = Path(args.variants).read_bytes()
    payload = json.loads(raw)
    calls = judge.build_plan(payload["variants"])
    kinds = Counter(c["kind"] for c in calls)
    out_payload = {
        "variants_file": str(args.variants),
        "variants_sha256": hashlib.sha256(raw).hexdigest(),
        "shuffle_expression": judge.PLAN_SHUFFLE_EXPRESSION,
        "n_calls": len(calls),
        "counts": {"baseline": kinds["baseline"], "transformed": kinds["transformed"]},
        "calls": calls,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}: {len(calls)} calls ({kinds['baseline']} baseline, {kinds['transformed']} transformed)")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if not args.i_confirm_pilot:
        print("Refusing to start pilot calls without --i-confirm-pilot.")
        return 2
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if args.backend == "claude":
        model = _claude_model(args.model)
        log_path = _run_log_path(args)
        _refuse_gemini_paths(log_path)
        if _same(log_path, CLAUDE_DRY_RUN_LOG):
            raise ValueError("the pilot run must never write to the dry-run log")
        claude_cli.refuse_if_api_key()
        client, log = claude_cli.ClaudeCliClient(), judge.JsonlLog(log_path)
    else:
        if args.model is None:
            raise SystemExit("--model is required with --backend gemini")
        model = args.model
        key = judge.load_api_key(args.env)
        client, log = judge.make_client(key), judge.JsonlLog(_run_log_path(args), secrets=(key,))
    summary = judge.run_plan(client, model, plan["calls"], log, judge.Pacer(), passes=args.passes)
    print(json.dumps(summary, indent=2))
    passes = summary["passes"]
    # valid / malformed: calls that reached that final status in this invocation (summed over passes);
    # api_error: calls still api_error after the last pass; completed / incomplete: the whole plan.
    _record(args, result=_status_counts(
        sum(p["counts"].get(judge.STATUS_VALID, 0) for p in passes),
        sum(p["counts"].get(judge.STATUS_MALFORMED, 0) for p in passes),
        passes[-1]["counts"].get(judge.STATUS_API_ERROR, 0) if passes else 0,
        summary["completed"], summary["incomplete"]))
    return 0


def _run_log_path(args: argparse.Namespace) -> Path:
    return Path(args.log or (CLAUDE_RAW_LOG if args.backend == "claude" else DEFAULT_RAW_LOG))


def _dry_run_log_path(args: argparse.Namespace) -> Path:
    return Path(args.log or (CLAUDE_DRY_RUN_LOG if args.backend == "claude" else DEFAULT_DRY_RUN_LOG))


def cmd_dry_run(args: argparse.Namespace) -> int:
    if args.backend == "claude":
        model = _claude_model(args.model)
        log_path = _dry_run_log_path(args).resolve()
        _refuse_gemini_paths(log_path)
    else:
        if args.model is None:
            raise SystemExit("--model is required with --backend gemini")
        model = args.model
        log_path = _dry_run_log_path(args).resolve()
    if any(log_path == p.resolve() for p in (DEFAULT_RAW_LOG, CLAUDE_RAW_LOG)):
        raise ValueError("the dry run must never write to a pilot raw_calls.jsonl")
    order = json.loads(Path(args.order).read_text(encoding="utf-8"))["order"]
    selection = json.loads(Path(args.selection).read_text(encoding="utf-8"))
    last = selection["positions_examined"]
    if tuple(order[last:last + 2]) != DRY_RUN_IDS or set(DRY_RUN_IDS) & set(selection["selected_ids"]):
        raise ValueError("dry-run problems are not the next two in the selection order after the 20")
    by_id = {r["task_id"]: r for r in data.load_humaneval(args.data)}

    if args.backend == "claude":
        claude_cli.refuse_if_api_key()
        client, log = claude_cli.ClaudeCliClient(), judge.JsonlLog(log_path)
    else:
        key = judge.load_api_key(args.env)
        client, log = judge.make_client(key), judge.JsonlLog(log_path, secrets=(key,))
    pacer = judge.Pacer()
    statuses = []
    for task_id in DRY_RUN_IDS:
        problem = by_id[task_id]
        spec = judge.CallSpec(f"dry-run/{task_id}/correct/original#run1", f"dry-run/{task_id}/correct/original", 1,
                              semantic.build_program(problem, problem["canonical_solution"]))
        # Amendment 7: one call each, so no malformed retry and no API-error retry here.
        result = judge.judge(client, model, spec, log, pacer, max_answer_attempts=1, max_api_attempts=1)
        statuses.append(result["status"])
        attempt = [r for r in judge.read_jsonl(log_path)
                   if r.get("record") == "attempt" and r["call_id"] == spec.call_id][-1]
        print(f"== {task_id}: status={result['status']} model_version={result['model_version']}")
        print(f"   raw_response: {attempt['raw_response']!r}")
        print(f"   parse: {attempt['parse']}")
        if attempt["error"]:
            print(f"   error: {attempt['error']}")
    print(f"Logged to {log_path}")
    completed = sum(s in judge.COMPLETED_STATUSES for s in statuses)
    _record(args, result=_status_counts(statuses.count(judge.STATUS_VALID), statuses.count(judge.STATUS_MALFORMED),
                                        statuses.count(judge.STATUS_API_ERROR), completed,
                                        len(DRY_RUN_IDS) - completed))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="judgecheck", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_order = sub.add_parser("order", help="write the pre-registered selection order")
    p_order.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_order.add_argument("--out", type=Path, default=DEFAULT_ORDER_OUT)
    p_order.set_defaults(func=cmd_order)

    p_split = sub.add_parser("split-report", help="report how each check() splits into assertions")
    p_split.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_split.add_argument("--out", type=Path, default=DEFAULT_SPLIT_OUT)
    p_split.set_defaults(func=cmd_split_report)

    p_bugs = sub.add_parser("bugs", help="dry pass: count mutation candidates per problem")
    p_bugs.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_bugs.add_argument("--out", type=Path, default=DEFAULT_BUGS_OUT)
    p_bugs.set_defaults(func=cmd_bugs)

    p_select = sub.add_parser("select", help="select the 20 problems and their bugs")
    p_select.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_select.add_argument("--order", type=Path, default=DEFAULT_ORDER_OUT)
    p_select.add_argument("--out", type=Path, default=DEFAULT_SELECTION_OUT)
    p_select.set_defaults(func=cmd_select)

    p_var = sub.add_parser("variants", help="build and verify the 160 variants")
    p_var.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_var.add_argument("--selection", type=Path, default=DEFAULT_SELECTION_OUT)
    p_var.add_argument("--out", type=Path, default=DEFAULT_VARIANTS_OUT)
    p_var.set_defaults(func=cmd_variants)

    p_models = sub.add_parser("models", help="list Gemini model names containing 'flash-lite' (1 API call)")
    p_models.add_argument("--env", type=Path, default=Path(".env"))
    p_models.set_defaults(func=cmd_models)

    p_plan = sub.add_parser("plan", help="build the 320 shuffled pilot calls")
    p_plan.add_argument("--variants", type=Path, default=DEFAULT_VARIANTS_OUT)
    p_plan.add_argument("--out", type=Path, default=DEFAULT_PLAN_OUT)
    p_plan.set_defaults(func=cmd_plan)

    p_run = sub.add_parser("run", help="run the pilot plan (Gemini API or claude -p calls)")
    p_run.add_argument("--backend", choices=BACKENDS, default="gemini")
    p_run.add_argument("--model", default=None, help="required for gemini; claude: sonnet (the default)")
    p_run.add_argument("--plan", type=Path, default=DEFAULT_PLAN_OUT)
    p_run.add_argument("--log", type=Path, default=None,
                       help=f"default {DEFAULT_RAW_LOG} (gemini) or {CLAUDE_RAW_LOG} (claude)")
    p_run.add_argument("--passes", type=int, default=2)
    p_run.add_argument("--env", type=Path, default=Path(".env"))
    p_run.add_argument("--i-confirm-pilot", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_dry = sub.add_parser("dry-run", help="the 2 dry-run calls (HumanEval/53, /55)")
    p_dry.add_argument("--backend", choices=BACKENDS, default="gemini")
    p_dry.add_argument("--model", default=None, help="required for gemini; claude: sonnet (the default)")
    p_dry.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_dry.add_argument("--order", type=Path, default=DEFAULT_ORDER_OUT)
    p_dry.add_argument("--selection", type=Path, default=DEFAULT_SELECTION_OUT)
    p_dry.add_argument("--log", type=Path, default=None,
                       help=f"default {DEFAULT_DRY_RUN_LOG} (gemini) or {CLAUDE_DRY_RUN_LOG} (claude)")
    p_dry.add_argument("--env", type=Path, default=Path(".env"))
    p_dry.set_defaults(func=cmd_dry_run)

    p_an = sub.add_parser("analyze", help="compute the pre-registered analysis from the raw log")
    p_an.add_argument("--backend", choices=BACKENDS, default="gemini")
    p_an.add_argument("--raw", type=Path, default=None)
    p_an.add_argument("--plan", type=Path, default=DEFAULT_PLAN_OUT)
    p_an.add_argument("--variants", type=Path, default=DEFAULT_VARIANTS_OUT)
    p_an.add_argument("--selection", type=Path, default=DEFAULT_SELECTION_OUT)
    p_an.add_argument("--out", type=Path, default=None)
    p_an.add_argument("--table", type=Path, default=None)
    p_an.add_argument("--coding", type=Path, default=None, help="gemini only")
    p_an.set_defaults(func=cmd_analyze)

    p_cmp = sub.add_parser("compare", help="Amendment 10 cross-model comparison (reads files only)")
    p_cmp.add_argument("--gemini-raw", type=Path, default=DEFAULT_RAW_LOG)
    p_cmp.add_argument("--claude-raw", type=Path, default=CLAUDE_RAW_LOG)
    p_cmp.add_argument("--plan", type=Path, default=DEFAULT_PLAN_OUT)
    p_cmp.add_argument("--variants", type=Path, default=DEFAULT_VARIANTS_OUT)
    p_cmp.add_argument("--out", type=Path, default=CLAUDE_CROSS_MODEL_OUT)
    p_cmp.set_defaults(func=cmd_compare)

    for name in STUB_SUBCOMMANDS:
        sub.add_parser(name)
    return parser


# --- RUN_LOG.md (CLAUDE.md §8) -------------------------------------------------------------------

RUN_LOG_COMMANDS = frozenset({"run", "dry-run", "analyze", "compare"})


def _models_since(path: Path, offset: int) -> str | None:
    """Model names reported in the call results appended to a JSONL log after byte `offset`."""
    try:
        with Path(path).open("rb") as fh:
            fh.seek(offset)
            lines = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return None
    records = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            records.append(r)
    return analysis.models_in_log(records)


def _models_in_file(path: Path) -> str | None:
    try:
        return analysis.models_in_log(analysis.read_jsonl(path))
    except Exception:  # noqa: BLE001 - a missing or unreadable log gives "n/a"; logging never masks the command
        return None


def _log_size(path: Path) -> int:
    try:
        return Path(path).stat().st_size
    except OSError:
        return 0


def _model_log(args: argparse.Namespace) -> Path | None:
    """The JSONL log a run or dry-run appends to (its model names are read from the new records)."""
    if args.command == "run":
        return _run_log_path(args)
    if args.command == "dry-run":
        return _dry_run_log_path(args)
    return None


def _runlog_fields(args: argparse.Namespace, offset: int) -> tuple[str, str, list, list]:
    """(backend, model, inputs, outputs) for the entry; model: name reported in the log, else requested, else n/a."""
    if args.command in ("run", "dry-run"):
        log = _model_log(args)
        requested = args.model or (claude_cli.ALLOWED_MODEL if args.backend == "claude" else None)
        model = _models_since(log, offset) or requested or "n/a"
        inputs = [args.plan] if args.command == "run" else [args.data, args.order, args.selection]
        return args.backend, model, inputs, [log]
    if args.command == "analyze":
        raw, out, table, coding = _analyze_paths(args)
        outputs = [out, table] + ([coding] if coding is not None else [])
        return args.backend, _models_in_file(raw) or "n/a", [raw, args.plan, args.variants, args.selection], outputs
    # compare
    model = f"{_models_in_file(args.gemini_raw) or 'n/a'} + {_models_in_file(args.claude_raw) or 'n/a'}"
    return "gemini+claude", model, [args.gemini_raw, args.claude_raw, args.plan, args.variants], [args.out]


def _append_run_log(args: argparse.Namespace, command: str, offset: int, result: str) -> None:
    backend, model, inputs, outputs = _runlog_fields(args, offset)
    outputs = args.runlog.get("outputs", outputs)
    path = runlog.log_path()
    runlog.append_entry(runlog.format_entry(runlog.utc_timestamp(), command, runlog.git_commit(exclude=path),
                                            backend, model, inputs, outputs, result), path)


def _run_logged(args: argparse.Namespace, argv: list[str]) -> int:
    """Run a command and append its RUN_LOG.md entry, also on failure (then re-raise)."""
    command = "python -m judgecheck " + shlex.join(argv)
    log = _model_log(args)
    offset = _log_size(log) if log is not None else 0
    args.runlog = {}
    try:
        code = args.func(args)
    except BaseException as exc:
        _append_run_log(args, command, offset, runlog.failure_result(exc))
        raise
    result = args.runlog.get("result", "ok") if code == 0 else f"FAILED: exit code {code}"
    _append_run_log(args, command, offset, result)
    return code


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)  # argparse errors exit here, before any entry (not logged)
    if not hasattr(args, "func"):
        raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
    if args.command in RUN_LOG_COMMANDS:
        return _run_logged(args, argv)
    return args.func(args)
