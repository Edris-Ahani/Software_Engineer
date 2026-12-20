"""
Purpose:
    Demonstrate standard-library algorithmic accelerators: binary search with
    `bisect`, priority queues and top-K selection with `heapq`, and memoization
    speedups using `functools.lru_cache`.

Concepts demonstrated:
    - O(log n) sorted range classification using `bisect.bisect_right`
    - O(log n) priority queue scheduling with `heapq.heappush` / `heappop`
    - O(n log k) top-K extraction with `heapq.nlargest` without full sorting
    - Eliminating exponential redundant recursion using `functools.lru_cache`
      and inspecting hit/miss statistics via `cache_info()`

How to run:
    Windows: cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/003_bisect_heapq_and_caching.py
    Linux/macOS: python3 017_Python_Internals_Memory_and_Performance/examples/003_bisect_heapq_and_caching.py
"""

from __future__ import annotations

import bisect
import functools
import heapq
import time


def grade_from_score(score: int) -> str:
    """Map a numeric score (0-100) to a letter grade in O(log k) using bisect."""
    breakpoints = [60, 70, 80, 90]
    grades = ["F", "D", "C", "B", "A"]
    index = bisect.bisect_right(breakpoints, score)
    return grades[index]


def demo_bisect() -> None:
    """Demonstrate sorted insertion and threshold lookup with bisect."""
    print("=== 1. Binary Search with bisect ===")
    scores = [55, 60, 74, 89, 90, 98]
    mapped = {s: grade_from_score(s) for s in scores}
    print("Score -> Grade:", mapped)
    assert mapped == {55: "F", 60: "D", 74: "C", 89: "B", 90: "A", 98: "A"}

    sorted_timestamps = [100, 200, 300, 500]
    bisect.insort(sorted_timestamps, 400)
    print("After bisect.insort(400):", sorted_timestamps)
    assert sorted_timestamps == [100, 200, 300, 400, 500]


def demo_heapq() -> None:
    """Demonstrate min-heap task scheduling and top-K extraction."""
    print("\n=== 2. Priority Queue & Top-K with heapq ===")
    # Lower numeric priority runs first; sequence counter breaks ties deterministically.
    task_heap: list[tuple[int, int, str]] = []
    tasks = [
        (3, 1, "send-weekly-digest"),
        (1, 2, "restore-db-replica"),
        (2, 3, "process-invoice"),
        (1, 4, "page-oncall-engineer"),
    ]
    for item in tasks:
        heapq.heappush(task_heap, item)

    execution_order: list[str] = []
    while task_heap:
        priority, _, task_name = heapq.heappop(task_heap)
        execution_order.append(f"P{priority}:{task_name}")
    print("Execution order:", execution_order)
    assert execution_order[0] == "P1:restore-db-replica"
    assert execution_order[1] == "P1:page-oncall-engineer"

    latencies_ms = [12, 45, 8, 310, 19, 87, 420, 5, 195, 64]
    top_3 = heapq.nlargest(3, latencies_ms)
    print("Top 3 slowest latencies (ms):", top_3)
    assert top_3 == [420, 310, 195]


def fib_naive(n: int) -> int:
    """Exponential O(2^n) recursive Fibonacci for comparison."""
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)


@functools.lru_cache(maxsize=None)
def fib_cached(n: int) -> int:
    """Linear O(n) memoized Fibonacci using functools.lru_cache."""
    if n < 2:
        return n
    return fib_cached(n - 1) + fib_cached(n - 2)


def demo_lru_cache() -> None:
    """Compare uncached exponential recursion against lru_cache memoization."""
    print("\n=== 3. Memoization Speedup with functools.lru_cache ===")
    fib_cached.cache_clear()
    n = 30

    t0 = time.perf_counter()
    naive_result = fib_naive(n)
    naive_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    cached_result = fib_cached(n)
    cached_ms = (time.perf_counter() - t1) * 1000

    assert naive_result == cached_result == 832_040
    print(f"fib({n}) = {cached_result:,}")
    print(f"Naive recursive: {naive_ms:.2f} ms")
    print(f"lru_cache:       {cached_ms:.4f} ms | stats={fib_cached.cache_info()}")
    assert cached_ms < naive_ms


def main() -> None:
    """Run bisect, heapq, and lru_cache demonstrations."""
    demo_bisect()
    demo_heapq()
    demo_lru_cache()
    print("\nAll algorithmic accelerator assertions passed successfully.")


if __name__ == "__main__":
    main()
