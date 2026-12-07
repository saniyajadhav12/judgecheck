"""Command-line entry point for JudgeCheck.

Planned subcommands (all stubs for now):
- select:  load HumanEval, select the 20 problems, report skips
- verify:  build variants and run semantic verification
- run:     judge variants with Gemini (only when explicitly invoked)
- analyze: compute flip rates, McNemar and Holm from raw results
"""

import argparse

SUBCOMMANDS = ("select", "verify", "run", "analyze")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="judgecheck", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in SUBCOMMANDS:
        sub.add_parser(name)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError(f"subcommand '{args.command}' is not implemented yet")
