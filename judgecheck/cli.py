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
- run:     judge variants with Gemini, only when explicitly invoked (stub)
- analyze: compute flip rates, McNemar and Holm from raw results (stub)
"""

import argparse
import json
import platform
from collections import Counter
from pathlib import Path

from judgecheck import bugs, data, semantic, transforms

STUB_SUBCOMMANDS = ("run", "analyze")
DEFAULT_ORDER_OUT = Path("results/selection_order.json")
DEFAULT_SPLIT_OUT = Path("results/split_report.json")
DEFAULT_BUGS_OUT = Path("results/bug_candidates.json")
DEFAULT_SELECTION_OUT = Path("results/selection.json")
DEFAULT_VARIANTS_OUT = Path("results/variants.json")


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

    for name in STUB_SUBCOMMANDS:
        sub.add_parser(name)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "func"):
        return args.func(args)
    raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
