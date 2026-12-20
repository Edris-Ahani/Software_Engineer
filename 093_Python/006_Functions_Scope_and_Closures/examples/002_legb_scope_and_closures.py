"""Chapter 006 - Example 002: LEGB Scope Resolution, `nonlocal`, and Closures.

Purpose:
    Demonstrate Python's LEGB (Local -> Enclosing -> Global -> Built-in)
    variable lookup order, stateful closures using `nonlocal` (building a
    clean quota/rate tracker without a class), inspecting `__closure__`, and
    solving the classic late-binding closure pitfall in loops.

Concepts demonstrated:
    - LEGB lexical scope resolution
    - Capturing enclosing state with `nonlocal` inside nested functions
    - Inspecting closure cell contents via `fn.__closure__`
    - Late-binding closure bug inside loops (`[lambda: i for i in range(4)]`)
    - Fixing late binding via default argument capture or `functools.partial`

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/002_legb_scope_and_closures.py
    Linux / macOS (from 093_Python/):
        python3 006_Functions_Scope_and_Closures/examples/002_legb_scope_and_closures.py
"""

from __future__ import annotations

from typing import Callable


SCOPE_LABEL = "GLOBAL_VALUE"


def demo_legb_resolution() -> None:
    """Trace Local, Enclosing, Global, and Built-in scope lookups."""
    print("=== 1. LEGB Scope Resolution ===")
    enclosing_label = "ENCLOSING_VALUE"

    def inner() -> None:
        local_label = "LOCAL_VALUE"
        # `len` comes from the Built-in scope
        print(f"  L (Local)     : {local_label}")
        print(f"  E (Enclosing) : {enclosing_label}")
        print(f"  G (Global)    : {SCOPE_LABEL}")
        print(f"  B (Built-in)  : len('LEGB') = {len('LEGB')}")

    inner()


def make_rate_tracker(limit: int) -> Callable[[str], tuple[bool, int]]:
    """Create a stateful request quota tracker closure using `nonlocal`."""
    remaining = limit

    def allow_request(endpoint: str) -> tuple[bool, int]:
        nonlocal remaining
        if remaining <= 0:
            return False, 0
        remaining -= 1
        return True, remaining

    return allow_request


def demo_nonlocal_closure() -> None:
    """Use two independent closures to prove each holds private cell state."""
    print("\n=== 2. Stateful Closure with `nonlocal` ===")
    tracker_a = make_rate_tracker(limit=3)
    tracker_b = make_rate_tracker(limit=2)

    for step in range(1, 5):
        allowed, left = tracker_a("/v1/search")
        print(f"  tracker_a call #{step}: allowed={str(allowed):5s}, remaining={left}")

    allowed_b, left_b = tracker_b("/v1/login")
    print(f"  tracker_b call #1: allowed={str(allowed_b):5s}, remaining={left_b} (independent state)")

    if tracker_b.__closure__ is not None:
        cell_values = [cell.cell_contents for cell in tracker_b.__closure__]
        print(f"  tracker_b.__closure__ cell values: {cell_values}")


def demo_late_binding_pitfall() -> None:
    """Show the classic loop closure late-binding bug and its clean fix."""
    print("\n=== 3. Late-Binding Closure Pitfall in Loops ===")
    # BUG: All lambdas capture the SAME variable `factor`, which ends at 3!
    buggy_multipliers = [lambda x: x * factor for factor in range(4)]
    buggy_outputs = [fn(10) for fn in buggy_multipliers]
    print(f"  Buggy late-bound outputs  (x=10, factors 0..3): {buggy_outputs}")

    # FIX: Bind `factor` eagerly at lambda creation time via a default parameter
    fixed_multipliers = [lambda x, factor=factor: x * factor for factor in range(4)]
    fixed_outputs = [fn(10) for fn in fixed_multipliers]
    print(f"  Fixed early-bound outputs (x=10, factors 0..3): {fixed_outputs}")


def main() -> None:
    """Run all scope and closure demonstrations."""
    demo_legb_resolution()
    demo_nonlocal_closure()
    demo_late_binding_pitfall()


if __name__ == "__main__":
    main()
