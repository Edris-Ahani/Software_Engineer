"""Chapter 004 - Example 001: Lists, Tuples, Slicing, Sorting, and namedtuple.

Purpose:
    Demonstrate core sequence operations in Python: list mutation methods,
    slice notation (`start:stop:step`), Timsort via `sorted(..., key=...)`,
    extended starred tuple unpacking, immutable `collections.namedtuple`
    records, and key Big-O time-complexity trade-offs.

Concepts demonstrated:
    - List append/extend/insert/pop and why `pop(0)` is O(n) vs `pop()` O(1)
    - Positive/negative indexing, step slicing, and slice reversal (`[::-1]`)
    - Stable multi-key sorting with `sorted()` and `operator.attrgetter`
    - Starred unpacking (`first, *middle, last = ...`)
    - Lightweight immutable records with `collections.namedtuple`

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 004_Core_Data_Structures/examples/001_lists_tuples_and_slicing.py
    Linux / macOS (from 093_Python/):
        python3 004_Core_Data_Structures/examples/001_lists_tuples_and_slicing.py
"""

from __future__ import annotations

from collections import namedtuple


Task = namedtuple("Task", ["priority", "name", "owner"])


def demo_list_mutations_and_slicing() -> None:
    """Show common list operations and slice semantics."""
    print("=== 1. List Mutations & Slicing ===")
    numbers = [10, 20, 30, 40, 50]
    numbers.append(60)            # O(1) amortized
    numbers.extend([70, 80])      # O(k)
    popped = numbers.pop()        # O(1) from right end
    print(f"  After append/extend/pop({popped}): {numbers}")

    print(f"  First three [:3]   : {numbers[:3]}")
    print(f"  Last two [-2:]     : {numbers[-2:]}")
    print(f"  Every second [::2] : {numbers[::2]}")
    print(f"  Reversed [::-1]    : {numbers[::-1]}")

    # Slice assignment replaces a sub-range in place
    numbers[1:3] = [200, 250, 300]
    print(f"  After slice assign : {numbers}")


def demo_sorting_and_namedtuple() -> None:
    """Demonstrate stable Timsort with custom key functions on namedtuples."""
    print("\n=== 2. Sorting with `key` & `namedtuple` ===")
    tasks = [
        Task(priority=2, name="Write docs", owner="Sara"),
        Task(priority=1, name="Fix auth bug", owner="Ali"),
        Task(priority=1, name="Patch memory leak", owner="Reza"),
        Task(priority=3, name="Refactor CSS", owner="Sara"),
    ]

    # Sort by priority ascending, then alphabetically by task name
    ordered = sorted(tasks, key=lambda t: (t.priority, t.name))
    for task in ordered:
        print(f"  P{task.priority} | {task.name:<18s} | owner={task.owner}")

    # `namedtuple` supports `_replace()` to create an updated immutable copy
    reassigned = ordered[0]._replace(owner="Nadia")
    print(f"  Original[0]  : {ordered[0]}")
    print(f"  Reassigned   : {reassigned}")


def demo_tuple_unpacking() -> None:
    """Show extended iterable unpacking and single-element tuple syntax."""
    print("\n=== 3. Tuple Unpacking & Single-Element Tuples ===")
    single_tuple = (42,)
    not_a_tuple = (42)
    print(f"  type((42,))={type(single_tuple).__name__}, type((42))={type(not_a_tuple).__name__}")

    record = ("2026-12-20", "ERROR", "db", "timeout", "retry=3")
    timestamp, level, *details, final_note = record
    print(f"  timestamp={timestamp}, level={level}, details={details}, final_note={final_note}")


def main() -> None:
    """Run all list, tuple, and slicing demonstrations."""
    demo_list_mutations_and_slicing()
    demo_sorting_and_namedtuple()
    demo_tuple_unpacking()


if __name__ == "__main__":
    main()
