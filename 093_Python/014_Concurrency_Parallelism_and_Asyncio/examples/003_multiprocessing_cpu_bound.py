"""
Purpose:
    Demonstrate true CPU-bound parallelism across multiple cores using
    `concurrent.futures.ProcessPoolExecutor` to bypass CPython's GIL.

Concepts demonstrated:
    - Why CPU-bound workloads require multiple processes rather than threads
    - Partitioning a numerical workload into independent chunks
    - Comparing sequential execution against `ProcessPoolExecutor`
    - Why `if __name__ == "__main__":` is mandatory on Windows (`spawn` start method)
      and why worker functions must be top-level picklable symbols

How to run:
    Windows: cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/003_multiprocessing_cpu_bound.py
    Linux/macOS: python3 014_Concurrency_Parallelism_and_Asyncio/examples/003_multiprocessing_cpu_bound.py
"""

from __future__ import annotations

import math
import os
import time
from concurrent.futures import ProcessPoolExecutor


def is_prime(number: int) -> bool:
    """Return True if `number` is prime using trial division up to sqrt(n)."""
    if number < 2:
        return False
    if number == 2:
        return True
    if number % 2 == 0:
        return False
    limit = math.isqrt(number)
    for divisor in range(3, limit + 1, 2):
        if number % divisor == 0:
            return False
    return True


def count_primes_in_range(bounds: tuple[int, int]) -> int:
    """Top-level picklable worker that counts primes in [start, end)."""
    start, end = bounds
    return sum(1 for value in range(start, end) if is_prime(value))


def build_ranges(upper_bound: int, chunks: int) -> list[tuple[int, int]]:
    """Split [2, upper_bound) into `chunks` roughly equal intervals."""
    step = max(1, (upper_bound - 2) // chunks)
    ranges: list[tuple[int, int]] = []
    current = 2
    while current < upper_bound:
        next_end = min(upper_bound, current + step)
        ranges.append((current, next_end))
        current = next_end
    return ranges


def main() -> None:
    """Compare sequential vs multi-process prime counting."""
    upper_bound = 180_000
    cpu_count = os.cpu_count() or 2
    worker_count = min(4, cpu_count)
    ranges = build_ranges(upper_bound, chunks=worker_count * 2)

    print(f"=== CPU-Bound Prime Counting up to {upper_bound:,} ===")
    print(f"Detected logical CPUs: {cpu_count} | Using workers: {worker_count}")

    seq_start = time.perf_counter()
    seq_total = sum(count_primes_in_range(r) for r in ranges)
    seq_elapsed = time.perf_counter() - seq_start

    par_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=worker_count) as executor:
        par_total = sum(executor.map(count_primes_in_range, ranges))
    par_elapsed = time.perf_counter() - par_start

    print(f"Sequential count: {seq_total:,} primes in {seq_elapsed:.3f}s")
    print(f"Parallel count:   {par_total:,} primes in {par_elapsed:.3f}s")
    print(
        "Note: On small workloads, Windows process spawn overhead can reduce speedup; "
        "parallelism shines when each chunk performs substantial CPU work."
    )

    assert seq_total == par_total
    assert seq_total == 16_342
    print("\nAll multiprocessing assertions passed successfully.")


if __name__ == "__main__":
    main()
