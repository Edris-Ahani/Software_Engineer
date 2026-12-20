"""
Purpose:
    Demonstrate memory optimization with `__slots__` and real algorithmic
    complexity differences (`list` vs `set` membership, `list.pop(0)` vs
    `collections.deque.popleft()`).

Concepts demonstrated:
    - Why normal Python instances carry a per-instance `__dict__` overhead
    - Reducing per-instance memory with `__slots__` (measured with `sys.getsizeof`)
    - Benchmarking O(n) linear search (`list`) vs O(1) hash lookup (`set`)
    - Benchmarking O(n) front-removal (`list.pop(0)`) vs O(1) (`deque.popleft()`)

How to run:
    Windows: cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/002_slots_memory_and_complexity.py
    Linux/macOS: python3 017_Python_Internals_Memory_and_Performance/examples/002_slots_memory_and_complexity.py
"""

from __future__ import annotations

import sys
import time
from collections import deque


class RegularPoint:
    """Standard Python class allocating a per-instance __dict__."""

    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z


class SlottedPoint:
    """Memory-compact class storing attributes in fixed C-level descriptor slots."""

    __slots__ = ("x", "y", "z")

    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z


def demo_slots_memory() -> None:
    """Compare shallow + __dict__ memory footprint of RegularPoint vs SlottedPoint."""
    print("=== 1. Memory Footprint: Regular Class vs __slots__ ===")
    reg = RegularPoint(1.0, 2.0, 3.0)
    slotted = SlottedPoint(1.0, 2.0, 3.0)

    reg_total = sys.getsizeof(reg) + sys.getsizeof(reg.__dict__)
    slotted_total = sys.getsizeof(slotted)

    print(
        f"RegularPoint: object={sys.getsizeof(reg)} B + __dict__={sys.getsizeof(reg.__dict__)} B "
        f"= {reg_total} B"
    )
    print(f"SlottedPoint: object={slotted_total} B (no __dict__)")
    print(f"Estimated savings per instance: {reg_total - slotted_total} B")

    assert not hasattr(slotted, "__dict__")
    assert slotted_total < reg_total


def demo_lookup_complexity() -> None:
    """Benchmark O(n) list membership against O(1) set membership."""
    print("\n=== 2. Membership Lookup: list O(n) vs set O(1) ===")
    size = 30_000
    data_list = list(range(size))
    data_set = set(data_list)
    targets = [size - 1, size + 50, size // 2] * 400

    t0 = time.perf_counter()
    list_hits = sum(1 for t in targets if t in data_list)
    list_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    set_hits = sum(1 for t in targets if t in data_set)
    set_ms = (time.perf_counter() - t1) * 1000

    assert list_hits == set_hits
    print(f"list lookups ({len(targets)} queries on {size:,} items): {list_ms:.2f} ms")
    print(f"set lookups  ({len(targets)} queries on {size:,} items): {set_ms:.4f} ms")
    assert set_ms < list_ms


def demo_queue_pop_complexity() -> None:
    """Benchmark O(n) list.pop(0) against O(1) deque.popleft()."""
    print("\n=== 3. FIFO Queue Removal: list.pop(0) O(n) vs deque.popleft() O(1) ===")
    n_items = 20_000

    fifo_list = list(range(n_items))
    t0 = time.perf_counter()
    while fifo_list:
        fifo_list.pop(0)
    list_pop_ms = (time.perf_counter() - t0) * 1000

    fifo_deque = deque(range(n_items))
    t1 = time.perf_counter()
    while fifo_deque:
        fifo_deque.popleft()
    deque_pop_ms = (time.perf_counter() - t1) * 1000

    print(f"list.pop(0) x {n_items:,}:      {list_pop_ms:.2f} ms")
    print(f"deque.popleft() x {n_items:,}:  {deque_pop_ms:.2f} ms")
    assert deque_pop_ms < list_pop_ms


def main() -> None:
    """Run __slots__ and algorithmic complexity benchmarks."""
    demo_slots_memory()
    demo_lookup_complexity()
    demo_queue_pop_complexity()
    print("\nAll memory and complexity assertions passed successfully.")


if __name__ == "__main__":
    main()
