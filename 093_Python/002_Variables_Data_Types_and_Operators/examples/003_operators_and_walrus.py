"""Chapter 002 - Example 003: Operators, Bitwise Flags, and the Walrus Operator.

Purpose:
    Demonstrate Python's arithmetic semantics (especially floor division and
    modulo with negative operands), bitwise permission masks, short-circuit
    boolean evaluation, chained comparisons, and assignment expressions (`:=`).

Concepts demonstrated:
    - True division `/` vs. floor division `//` and modulo `%` on negative numbers
    - Bitwise flags (`|`, `&`, `^`, `~`, `<<`, `>>`) for compact permissions
    - Short-circuit evaluation of `and` / `or` returning actual operand values
    - Chained comparisons (`0 <= score <= 100`)
    - Walrus operator (`:=`, PEP 572) avoiding duplicate computation

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/003_operators_and_walrus.py
    Linux / macOS (from 093_Python/):
        python3 002_Variables_Data_Types_and_Operators/examples/003_operators_and_walrus.py
"""

from __future__ import annotations

READ = 1 << 0     # 0b001 = 1
WRITE = 1 << 1    # 0b010 = 2
EXECUTE = 1 << 2  # 0b100 = 4


def demo_division_and_modulo() -> None:
    """Highlight floor-toward-negative-infinity semantics for `//` and `%`."""
    print("=== 1. Division & Modulo with Positive and Negative Numbers ===")
    pairs = [(7, 3), (-7, 3), (7, -3), (-7, -3)]
    for dividend, divisor in pairs:
        true_div = dividend / divisor
        floor_div = dividend // divisor
        remainder = dividend % divisor
        invariant_ok = (floor_div * divisor + remainder) == dividend
        print(
            f"  {dividend:2d} / {divisor:2d} = {true_div:7.3f} | "
            f"{dividend:2d} // {divisor:2d} = {floor_div:2d} | "
            f"{dividend:2d} % {divisor:2d} = {remainder:2d} | "
            f"invariant_ok={invariant_ok}"
        )


def demo_bitwise_permissions() -> None:
    """Model POSIX-like permission flags using bitwise operators."""
    print("\n=== 2. Bitwise Permission Flags ===")
    user_perms = READ | WRITE
    print(f"  Initial perms (READ|WRITE): {user_perms:03b} ({user_perms})")
    print(f"  Has WRITE?   {bool(user_perms & WRITE)}")
    print(f"  Has EXECUTE? {bool(user_perms & EXECUTE)}")

    # Toggle EXECUTE on, then revoke WRITE using bitmask clear (& ~)
    user_perms ^= EXECUTE
    user_perms &= ~WRITE
    print(f"  After toggle EXECUTE & clear WRITE: {user_perms:03b} ({user_perms})")
    print(f"  Has READ={bool(user_perms & READ)}, WRITE={bool(user_perms & WRITE)}, "
          f"EXECUTE={bool(user_perms & EXECUTE)}")


def demo_short_circuit_and_chaining() -> None:
    """Show short-circuit evaluation order and chained comparison syntax."""
    print("\n=== 3. Short-Circuit Boolean Logic & Chained Comparisons ===")
    calls: list[str] = []

    def probe(name: str, value: bool) -> bool:
        calls.append(name)
        return value

    # `and` stops at the first falsy value; `probe('B', True)` is never called
    result_and = probe("A", False) and probe("B", True)
    print(f"  probe('A', False) and probe('B', True) -> {result_and}, evaluated={calls}")

    # `or` returns the actual truthy operand, not necessarily a `bool`
    configured_host = ""
    effective_host = configured_host or "localhost"
    print(f"  Fallback with `or`: {effective_host!r}")

    # Chained comparisons evaluate middle expression only once
    score = 87
    in_bounds = 0 <= score <= 100
    print(f"  0 <= {score} <= 100 -> {in_bounds}")


def demo_walrus_operator() -> None:
    """Use assignment expressions (`:=`) to compute and filter in one pass."""
    print("\n=== 4. Walrus Operator (`:=`) ===")
    raw_lines = ["  alpha=10  ", "", "   ", "  beta=25", "gamma=40  "]
    cleaned_non_empty = [
        stripped
        for line in raw_lines
        if (stripped := line.strip())
    ]
    print(f"  Non-empty stripped lines: {cleaned_non_empty}")

    measurements = [12, 18, 25, 31, 9]
    if (count := len(measurements)) > 0 and (avg := sum(measurements) / count) >= 15.0:
        print(f"  Processed {count} measurements with mean={avg:.2f} (>= 15.0 threshold)")


def main() -> None:
    """Execute all operator demonstrations."""
    demo_division_and_modulo()
    demo_bitwise_permissions()
    demo_short_circuit_and_chaining()
    demo_walrus_operator()


if __name__ == "__main__":
    main()
