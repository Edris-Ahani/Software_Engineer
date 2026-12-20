"""
Purpose:
    Demonstrate building a clean, testable multi-subcommand CLI tool using
    Python's `argparse` module. Accepts an explicit `argv` parameter so it can
    be unit-tested cleanly and runs a built-in self-demo when invoked with no
    command-line arguments.

Concepts demonstrated:
    - Building subcommands (`stats`, `filter`) with `add_subparsers`
    - Positional arguments, optional flags, typed arguments, and choices
    - Separating CLI argument parsing (`build_parser`) from business logic
    - Passing explicit `argv: list[str] | None` to `main()` for testability

How to run:
    Windows: cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py
    Custom CLI call: cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py stats --numbers 10 20 30 --metric mean
    Linux/macOS: python3 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py
"""

from __future__ import annotations

import argparse
import statistics
import sys
from typing import Sequence


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the top-level CLI parser with subcommands."""
    parser = argparse.ArgumentParser(
        prog="numtool",
        description="Lightweight numeric statistics and filtering CLI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: stats
    stats_parser = subparsers.add_parser(
        "stats",
        help="Compute summary statistics over a list of numbers.",
    )
    stats_parser.add_argument(
        "--numbers",
        nargs="+",
        type=float,
        required=True,
        help="One or more numeric values.",
    )
    stats_parser.add_argument(
        "--metric",
        choices=("sum", "mean", "median", "all"),
        default="all",
        help="Statistic to display (default: all).",
    )

    # Subcommand: filter
    filter_parser = subparsers.add_parser(
        "filter",
        help="Filter numbers by minimum and optional maximum thresholds.",
    )
    filter_parser.add_argument(
        "--numbers",
        nargs="+",
        type=float,
        required=True,
        help="Numbers to filter.",
    )
    filter_parser.add_argument(
        "--min",
        dest="min_val",
        type=float,
        default=float("-inf"),
        help="Minimum inclusive threshold.",
    )
    filter_parser.add_argument(
        "--max",
        dest="max_val",
        type=float,
        default=float("inf"),
        help="Maximum inclusive threshold.",
    )

    return parser


def run_cli(argv: Sequence[str]) -> str:
    """Parse CLI arguments, execute the chosen subcommand, and return formatted output."""
    parser = build_parser()
    args = parser.parse_args(list(argv))

    if args.command == "stats":
        nums: list[float] = args.numbers
        results = {
            "sum": sum(nums),
            "mean": statistics.mean(nums),
            "median": statistics.median(nums),
        }
        if args.metric == "all":
            return (
                f"count={len(nums)} | sum={results['sum']:.2f} | "
                f"mean={results['mean']:.2f} | median={results['median']:.2f}"
            )
        return f"{args.metric}={results[args.metric]:.2f}"

    if args.command == "filter":
        matched = [n for n in args.numbers if args.min_val <= n <= args.max_val]
        return f"matched={matched} (count={len(matched)})"

    raise ValueError(f"Unsupported command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    """Execute CLI with provided args or run a built-in self-demo when args are empty."""
    effective_argv = list(sys.argv[1:] if argv is None else argv)

    if not effective_argv:
        print("=== No CLI arguments provided; running built-in self-demo ===")
        demo_invocations = [
            ["stats", "--numbers", "12", "18", "24", "30"],
            ["stats", "--numbers", "5", "15", "25", "--metric", "median"],
            ["filter", "--numbers", "3", "10", "17", "25", "40", "--min", "10", "--max", "25"],
        ]
        outputs: list[str] = []
        for invocation in demo_invocations:
            output = run_cli(invocation)
            outputs.append(output)
            print(f"  $ numtool {' '.join(invocation)}")
            print(f"    -> {output}")

        assert "mean=21.00" in outputs[0]
        assert outputs[1] == "median=15.00"
        assert "matched=[10.0, 17.0, 25.0]" in outputs[2]
        print("\nAll argparse CLI self-demo assertions passed successfully.")
        return 0

    print(run_cli(effective_argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
