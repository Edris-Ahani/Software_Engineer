"""Chapter 003 - Example 001: Conditionals, Truthiness, and Guard Clauses.

Purpose:
    Demonstrate clean conditional control flow in Python: `if`/`elif`/`else`,
    built-in truthy/falsy semantics, custom truthiness via `__bool__` and
    `__len__`, conditional (ternary) expressions, and flattening nested logic
    with guard clauses (early returns).

Concepts demonstrated:
    - Built-in falsy values (`None`, `False`, `0`, `0.0`, `""`, `[]`, `{}`, `set()`)
    - Custom class truthiness via `__bool__`
    - Conditional (ternary) expression `a if condition else b`
    - Guard clauses to eliminate deep indentation ("arrow anti-pattern")

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 003_Control_Flow_and_Loops/examples/001_conditionals_and_truthiness.py
    Linux / macOS (from 093_Python/):
        python3 003_Control_Flow_and_Loops/examples/001_conditionals_and_truthiness.py
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JobQueue:
    """Simple queue container demonstrating custom `__bool__` truthiness."""

    name: str
    pending_jobs: tuple[str, ...]

    def __bool__(self) -> bool:
        """A JobQueue is truthy only when it has pending jobs."""
        return len(self.pending_jobs) > 0


def classify_http_status(status_code: int) -> str:
    """Classify an HTTP status code using chained comparisons and elif."""
    if 100 <= status_code < 200:
        return "Informational"
    elif 200 <= status_code < 300:
        return "Success"
    elif 300 <= status_code < 400:
        return "Redirection"
    elif 400 <= status_code < 500:
        return "Client Error"
    elif 500 <= status_code < 600:
        return "Server Error"
    else:
        return "Unknown Status"


def process_payment(
    user_active: bool,
    amount_cents: int,
    balance_cents: int,
) -> tuple[bool, str]:
    """Validate and process a payment using flat guard clauses (early returns)."""
    if not user_active:
        return False, "Rejected: account is inactive."
    if amount_cents <= 0:
        return False, "Rejected: amount must be strictly positive."
    if amount_cents > balance_cents:
        return False, "Rejected: insufficient balance."

    remaining = balance_cents - amount_cents
    return True, f"Approved: charged {amount_cents} cents (remaining={remaining})."


def demo_truthiness() -> None:
    """Inspect built-in and custom object truthiness."""
    print("=== 1. Built-In & Custom Truthiness ===")
    samples: list[object] = [
        None,
        False,
        0,
        0.0,
        "",
        [],
        {},
        set(),
        "0",        # Non-empty string is TRUTHY!
        [False],    # Non-empty list is TRUTHY!
        JobQueue("emails", ()),
        JobQueue("invoices", ("inv-101",)),
    ]
    for item in samples:
        verdict = "TRUTHY" if item else "FALSY"
        print(f"  {repr(item):42s} -> {verdict}")


def demo_conditionals_and_guards() -> None:
    """Show elif chains, ternary expressions, and guard clauses."""
    print("\n=== 2. HTTP Classification & Ternary Expression ===")
    for code in (200, 301, 404, 503, 999):
        category = classify_http_status(code)
        severity = "OK" if 200 <= code < 400 else "ALERT"
        print(f"  HTTP {code} -> {category:<15s} [severity={severity}]")

    print("\n=== 3. Guard Clauses (Early Returns) ===")
    test_cases = [
        (False, 500, 1000),
        (True, 0, 1000),
        (True, 1500, 1000),
        (True, 750, 1000),
    ]
    for active, amount, balance in test_cases:
        ok, message = process_payment(active, amount, balance)
        print(f"  active={str(active):5s}, amount={amount:4d}, balance={balance:4d} -> ({ok}) {message}")


def main() -> None:
    """Execute conditional and truthiness demonstrations."""
    demo_truthiness()
    demo_conditionals_and_guards()


if __name__ == "__main__":
    main()
