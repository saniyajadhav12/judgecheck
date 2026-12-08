"""Command-line entry point for JudgeCheck.

Subcommands:
- order:   write the pre-registered selection order to results/selection_order.json
- split-report: write how each problem's check splits into assertions to
           results/split_report.json (parses only; runs no problem code)
- select: load HumanEval, select the 20 problems, report skips (stub)
- verify:  build variants and run semantic verification (stub)
- run:     judge variants with Gemini, only when explicitly invoked (stub)
- analyze: compute flip rates, McNemar and Holm from raw results (stub)
"""

import argparse
import json
import platform
from pathlib import Path

from judgecheck import data, semantic

STUB_SUBCOMMANDS = ("select", "verify", "run", "analyze")
DEFAULT_ORDER_OUT = Path("results/selection_order.json")
DEFAULT_SPLIT_OUT = Path("results/split_report.json")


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

    for name in STUB_SUBCOMMANDS:
        sub.add_parser(name)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "func"):
        return args.func(args)
    raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
