"""Command-line entry point for JudgeCheck.

Subcommands:
- order:   write the pre-registered selection order to results/selection_order.json
- select:  load HumanEval, select the 20 problems, report skips (stub)
- verify:  build variants and run semantic verification (stub)
- run:     judge variants with Gemini, only when explicitly invoked (stub)
- analyze: compute flip rates, McNemar and Holm from raw results (stub)
"""

import argparse
import json
import platform
from pathlib import Path

from judgecheck import data

STUB_SUBCOMMANDS = ("select", "verify", "run", "analyze")
DEFAULT_ORDER_OUT = Path("results/selection_order.json")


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="judgecheck", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_order = sub.add_parser("order", help="write the pre-registered selection order")
    p_order.add_argument("--data", type=Path, default=data.DEFAULT_DATA_PATH)
    p_order.add_argument("--out", type=Path, default=DEFAULT_ORDER_OUT)
    p_order.set_defaults(func=cmd_order)

    for name in STUB_SUBCOMMANDS:
        sub.add_parser(name)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(args, "func"):
        return args.func(args)
    raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
