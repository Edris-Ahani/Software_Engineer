"""Chapter 002 - Example 001: Numeric Types and Floating-Point Precision.

Purpose:
    Demonstrate Python's numeric tower and exact arithmetic alternatives:
    arbitrary-precision `int`, IEEE-754 binary64 `float` pitfalls (`0.1 + 0.2`),
    `math.isclose` tolerance checks, fixed-point financial math with `Decimal`,
    and exact rational arithmetic with `Fraction`.

Concepts demonstrated:
    - Arbitrary-precision integers (no 64-bit integer overflow in Python)
    - IEEE-754 floating-point binary representation error (`0.1 + 0.2 != 0.3`)
    - Safe floating-point comparisons using `math.isclose`
    - Exact base-10 decimal math with `decimal.Decimal` and rounding modes
    - Exact rational arithmetic with `fractions.Fraction`
    - `bool` as a subclass of `int` (`isinstance(True, int)` is `True`)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/001_numeric_types_and_precision.py
    Linux / macOS (from 093_Python/):
        python3 002_Variables_Data_Types_and_Operators/examples/001_numeric_types_and_precision.py
"""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction


def demo_arbitrary_precision_int() -> None:
    """Show that Python integers grow dynamically without overflow."""
    print("=== 1. Arbitrary-Precision int ===")
    huge_power = 2 ** 128
    factorial_30 = math.factorial(30)
    print(f"  2**128          = {huge_power}")
    print(f"  bit_length      = {huge_power.bit_length()} bits")
    print(f"  30!             = {factorial_30}")
    print(f"  bool is int?    = {isinstance(True, int)} (True + True = {True + True})")


def demo_float_precision_and_isclose() -> None:
    """Demonstrate IEEE-754 binary64 rounding artifacts and `math.isclose`."""
    print("\n=== 2. IEEE-754 float Precision ===")
    a = 0.1
    b = 0.2
    total = a + b
    print(f"  0.1 + 0.2             = {total!r}")
    print(f"  0.1 + 0.2 == 0.3      = {total == 0.3}")
    print(f"  0.1 exact in binary   = {a:.20f}")
    print(f"  math.isclose(total, 0.3) = {math.isclose(total, 0.3, rel_tol=1e-9)}")


def demo_decimal_for_money() -> None:
    """Use Decimal constructed from strings for exact financial calculations."""
    print("\n=== 3. Exact Financial Math with Decimal ===")
    unit_price = Decimal("19.99")
    quantity = Decimal("3")
    tax_rate = Decimal("0.0825")

    subtotal = unit_price * quantity
    tax = (subtotal * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    grand_total = subtotal + tax

    print(f"  Decimal('0.1') + Decimal('0.2') == Decimal('0.3'): "
          f"{Decimal('0.1') + Decimal('0.2') == Decimal('0.3')}")
    print(f"  Pitfall Decimal(0.1) from float: {Decimal(0.1)}")
    print(f"  Subtotal = ${subtotal}, Tax = ${tax}, Total = ${grand_total}")


def demo_fractions() -> None:
    """Perform exact rational arithmetic without decimal truncation."""
    print("\n=== 4. Exact Rational Arithmetic with Fraction ===")
    one_third = Fraction(1, 3)
    one_sixth = Fraction(1, 6)
    combined = one_third + one_sixth
    print(f"  1/3 + 1/6 = {combined} (numerator={combined.numerator}, denominator={combined.denominator})")
    print(f"  Fraction('0.1') + Fraction('0.2') == Fraction('0.3'): "
          f"{Fraction('0.1') + Fraction('0.2') == Fraction('0.3')}")
    print(f"  (1/3) * 3 == 1: {one_third * 3 == 1}")


def main() -> None:
    """Run all numeric precision demonstrations."""
    demo_arbitrary_precision_int()
    demo_float_precision_and_isclose()
    demo_decimal_for_money()
    demo_fractions()


if __name__ == "__main__":
    main()
