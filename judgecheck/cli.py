"""Command-line entry point for JudgeCheck.

Subcommands:
- order:   write the pre-registered selection order to results/selection_order.json
- split-report: write how each problem's check splits into assertions to
           results/split_report.json (parses only; runs no problem code)
- bugs:    dry pass: count Amendment 4 mutation candidates per problem in
           results/bug_candidates.json (parses only; tests no candidate)
- select:  walk the selection order, select the 20 eligible problems with
           their bugs, write results/selection.json
- verify:  build variants and run semantic verification (stub)
- run:     judge variants with Gemini, only when explicitly invoked (stub)
- analyze: compute flip rates, McNemar and Holm from raw results (stub)
"""

import argparse
import json
import platform
from collections import Counter
from pathlib import Path

from judgecheck import bugs, data, semantic

STUB_SUBCOMMANDS = ("verify", "run", "analyze")
DEFAULT_ORDER_OUT = Path("results/selection_order.json")
DEFAULT_SPLIT_OUT = Path("results/split_report.json")
DEFAULT_BUGS_OUT = Path("results/bug_candidates.json")
DEFAULT_SELECTION_OUT = Path("results/selection.json")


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

    for name in STUB_SUBCOMMANDS:
        sub.add_parser(name)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "func"):
        return args.func(args)
    raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
