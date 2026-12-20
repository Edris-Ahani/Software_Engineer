"""Demonstrate O(1)-memory generator pipelines and essential itertools utilities.

Purpose:
    Show how to chain lazy generator stages to process large data streams
    without building intermediate lists in memory, alongside high-leverage
    combinators from the `itertools` module.

Concepts demonstrated:
    - Multi-stage lazy generator pipeline (parse -> filter -> transform)
    - `itertools.islice`, `chain`, `groupby`, `accumulate`, `product`, `compress`
    - Why `groupby` requires pre-sorted input by the grouping key

How to run:
    Windows: cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py
    Linux/macOS: python3 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py
"""

from __future__ import annotations

import itertools
from typing import Iterable, Iterator


def raw_log_stream(total: int) -> Iterator[str]:
    """Lazily synthesize log lines without storing them all in memory."""
    services = ("auth", "billing", "search")
    statuses = (200, 200, 500, 200, 503)
    for idx in range(total):
        service = services[idx % len(services)]
        status = statuses[idx % len(statuses)]
        latency_ms = 20 + (idx * 7) % 150
        yield f"{service},{status},{latency_ms}"


def parse_records(lines: Iterable[str]) -> Iterator[tuple[str, int, int]]:
    """Parse CSV-like log strings into typed tuples lazily."""
    for line in lines:
        service, status_str, latency_str = line.split(",")
        yield service, int(status_str), int(latency_str)


def filter_server_errors(
    records: Iterable[tuple[str, int, int]]
) -> Iterator[tuple[str, int, int]]:
    """Yield only HTTP 5xx records."""
    for record in records:
        if record[1] >= 500:
            yield record


def demonstrate_streaming_pipeline() -> None:
    """Process 100,000 synthetic rows lazily and take only the first 5 matches."""
    print("=== 1. O(1)-Memory Streaming Generator Pipeline ===")
    stream = raw_log_stream(100_000)
    parsed = parse_records(stream)
    errors = filter_server_errors(parsed)

    first_five_errors = list(itertools.islice(errors, 5))
    print("First 5 server errors (out of 100,000 synthetic lines):")
    for service, status, latency in first_five_errors:
        print(f"  service={service:<7} status={status} latency={latency}ms")
    print()


def demonstrate_itertools_combinators() -> None:
    """Showcase chain, groupby, accumulate, product, and compress."""
    print("=== 2. itertools Combinators ===")

    # chain: iterate seamlessly across multiple iterables without copying
    combined = list(itertools.chain(["a", "b"], ["c"], ["d", "e"]))
    print(f"chain      : {combined}")

    # accumulate: running prefix sums
    running_totals = list(itertools.accumulate([10, 25, 15, 50]))
    print(f"accumulate : {running_totals}")

    # compress: filter items using a parallel boolean mask
    features = ["search", "dark_mode", "beta_ai", "export"]
    flags = [True, True, False, True]
    enabled = list(itertools.compress(features, flags))
    print(f"compress   : {enabled}")

    # product: Cartesian product (replaces nested loops)
    grid = list(itertools.product(["dev", "prod"], ["us", "eu"]))
    print(f"product    : {grid}")

    # groupby: group consecutive items (MUST sort by key first!)
    events = [
        ("billing", 500),
        ("auth", 503),
        ("billing", 502),
        ("auth", 500),
    ]
    sorted_events = sorted(events, key=lambda item: item[0])
    grouped = {
        key: [status for _, status in group]
        for key, group in itertools.groupby(sorted_events, key=lambda item: item[0])
    }
    print(f"groupby    : {grouped}")


def main() -> None:
    """Run generator pipeline and itertools demonstrations."""
    demonstrate_streaming_pipeline()
    demonstrate_itertools_combinators()


if __name__ == "__main__":
    main()
