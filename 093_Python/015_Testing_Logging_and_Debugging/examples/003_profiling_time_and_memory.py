"""
Purpose:
    Demonstrate deterministic timing, CPU profiling, and memory allocation
    tracking using Python's standard library (`time.perf_counter`, `cProfile`,
    `pstats`, and `tracemalloc`).

Concepts demonstrated:
    - High-resolution elapsed timing with `time.perf_counter`
    - Function-level CPU hotspot analysis using `cProfile.Profile` + `pstats.Stats`
    - Rendering profiling reports into an in-memory `io.StringIO` buffer
    - Measuring current and peak heap memory with `tracemalloc` to compare an
      eager list comprehension against a lazy generator expression

How to run:
    Windows: cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py
    Linux/macOS: python3 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py
"""

from __future__ import annotations

import cProfile
import io
import pstats
import time
import tracemalloc


def compute_slow_duplicates(values: list[int]) -> list[int]:
    """Deliberately quadratic O(n^2) duplicate detector for profiling demonstration."""
    duplicates: list[int] = []
    for idx, val in enumerate(values):
        if val in values[:idx] and val not in duplicates:
            duplicates.append(val)
    return duplicates


def compute_fast_duplicates(values: list[int]) -> list[int]:
    """Linear O(n) duplicate detector using sets."""
    seen: set[int] = set()
    added: set[int] = set()
    duplicates: list[int] = []
    for val in values:
        if val in seen and val not in added:
            duplicates.append(val)
            added.add(val)
        seen.add(val)
    return duplicates


def workload_for_cprofile(data: list[int]) -> tuple[int, int]:
    """Run both implementations so cProfile clearly reveals the hotspot."""
    slow = compute_slow_duplicates(data)
    fast = compute_fast_duplicates(data)
    return len(slow), len(fast)


def measure_peak_memory_bytes(mode: str, count: int) -> tuple[int, int]:
    """Return (sum_result, peak_bytes) for either eager list or lazy generator."""
    tracemalloc.start()
    try:
        if mode == "list":
            numbers = [n * n for n in range(count)]
            total = sum(numbers)
        elif mode == "generator":
            total = sum(n * n for n in range(count))
        else:
            raise ValueError(f"Unknown mode: {mode}")
        _, peak = tracemalloc.get_traced_memory()
        return total, peak
    finally:
        tracemalloc.stop()


def main() -> None:
    """Run perf_counter timing, cProfile hotspot analysis, and tracemalloc checks."""
    sample_data = [i % 400 for i in range(1200)]

    print("=== 1. Timing with time.perf_counter ===")
    t0 = time.perf_counter()
    slow_res = compute_slow_duplicates(sample_data)
    t_slow = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    fast_res = compute_fast_duplicates(sample_data)
    t_fast = (time.perf_counter() - t1) * 1000

    assert slow_res == fast_res
    print(f"Slow O(n^2): {t_slow:.2f} ms | Fast O(n): {t_fast:.2f} ms")

    print("\n=== 2. CPU Profiling with cProfile + pstats ===")
    profiler = cProfile.Profile()
    profiler.enable()
    counts = workload_for_cprofile(sample_data)
    profiler.disable()

    buffer = io.StringIO()
    stats = pstats.Stats(profiler, stream=buffer).sort_stats("cumulative")
    stats.print_stats(6)
    print(buffer.getvalue().strip())
    assert counts == (400, 400)

    print("\n=== 3. Peak Heap Memory with tracemalloc (List vs Generator) ===")
    item_count = 100_000
    list_sum, list_peak = measure_peak_memory_bytes("list", item_count)
    gen_sum, gen_peak = measure_peak_memory_bytes("generator", item_count)

    assert list_sum == gen_sum
    print(f"Eager list peak memory:      {list_peak / 1024:8.1f} KiB")
    print(f"Lazy generator peak memory:  {gen_peak / 1024:8.1f} KiB")
    assert gen_peak < list_peak
    print("\nAll profiling and memory assertions passed successfully.")


if __name__ == "__main__":
    main()
