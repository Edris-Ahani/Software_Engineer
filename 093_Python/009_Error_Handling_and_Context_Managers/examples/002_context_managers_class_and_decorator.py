"""Demonstrate class-based and generator-based context managers.

Purpose:
    Compare implementing the context manager protocol manually via
    `__enter__`/`__exit__` against using `@contextlib.contextmanager` for
    timing blocks and atomic in-memory transaction rollbacks.

Concepts demonstrated:
    - Class-based context manager inspecting `(exc_type, exc_val, exc_tb)`
    - Choosing whether `__exit__` suppresses or propagates exceptions
    - `@contextlib.contextmanager` with `try/except/finally` around `yield`
    - Rollback semantics when a transactional block raises an error

How to run:
    Windows: cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py
    Linux/macOS: python3 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from types import TracebackType
from typing import Iterator


class ExecutionTimer:
    """Class-based context manager measuring elapsed wall time via perf_counter."""

    def __init__(self, label: str) -> None:
        self.label = label
        self.start_time: float = 0.0
        self.elapsed_ms: float = 0.0

    def __enter__(self) -> ExecutionTimer:
        self.start_time = time.perf_counter()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        self.elapsed_ms = (time.perf_counter() - self.start_time) * 1000.0
        status = "FAILED" if exc_type is not None else "OK"
        print(f"[Timer:{self.label}] status={status} elapsed={self.elapsed_ms:.3f} ms")
        # Return False so exceptions propagate normally.
        return False


@contextmanager
def dict_transaction(store: dict[str, int]) -> Iterator[dict[str, int]]:
    """Provide commit/rollback semantics around mutations to a dictionary."""
    snapshot = store.copy()
    try:
        yield store
    except Exception as exc:
        store.clear()
        store.update(snapshot)
        print(f"[Transaction] Rolled back due to {type(exc).__name__}: {exc}")
        raise
    else:
        print("[Transaction] Committed cleanly.")


def main() -> None:
    """Run class-based timer and decorator-based transaction examples."""
    print("=== 1. Class-Based Context Manager (ExecutionTimer) ===")
    with ExecutionTimer("sum-of-squares") as timer:
        total = sum(n * n for n in range(20_000))
    print(f"Computed total={total}, recorded elapsed={timer.elapsed_ms:.3f} ms")
    print()

    print("=== 2. Decorator-Based Transaction Manager (Commit Path) ===")
    inventory = {"apples": 10, "oranges": 5}
    with dict_transaction(inventory) as tx:
        tx["apples"] -= 3
        tx["bananas"] = 12
    print(f"Inventory after commit: {inventory}")
    print()

    print("=== 3. Decorator-Based Transaction Manager (Rollback Path) ===")
    try:
        with ExecutionTimer("failed-tx"):
            with dict_transaction(inventory) as tx:
                tx["oranges"] -= 2
                raise ValueError("Simulated downstream payment failure")
    except ValueError:
        print("Caller caught propagated ValueError as expected.")
    print(f"Inventory after rollback: {inventory}")


if __name__ == "__main__":
    main()
