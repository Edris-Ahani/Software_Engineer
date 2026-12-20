"""Implement an immutable Money value object using Python's Data Model.

Purpose:
    Show how special ("dunder") methods let custom domain objects integrate
    seamlessly with Python's built-in operators, sorting, sets, dicts, and
    string formatting.

Concepts demonstrated:
    - `__repr__` (unambiguous developer form) vs `__str__` (user-facing form)
    - Value equality (`__eq__`), hashing (`__hash__`), and returning `NotImplemented`
    - Total ordering via `@functools.total_ordering` + `__lt__`
    - Arithmetic operators `__add__`, `__mul__`, and reflected `__rmul__`

How to run:
    Windows: cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py
    Linux/macOS: python3 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py
"""

from __future__ import annotations

from decimal import Decimal
from functools import total_ordering


@total_ordering
class Money:
    """Immutable monetary value object with currency safety and operator support."""

    __slots__ = ("_amount", "_currency")

    def __init__(self, amount: Decimal | str | int, currency: str = "USD") -> None:
        normalized = Decimal(str(amount)).quantize(Decimal("0.01"))
        self._amount = normalized
        self._currency = currency.upper()

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def currency(self) -> str:
        return self._currency

    def __repr__(self) -> str:
        return f"Money({str(self._amount)!r}, {self._currency!r})"

    def __str__(self) -> str:
        return f"{self._currency} {self._amount:.2f}"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self._currency == other._currency and self._amount == other._amount

    def __hash__(self) -> int:
        return hash((self._currency, self._amount))

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        if self._currency != other._currency:
            raise ValueError(
                f"Cannot compare different currencies: {self._currency} vs {other._currency}"
            )
        return self._amount < other._amount

    def __add__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        if self._currency != other._currency:
            raise ValueError(
                f"Cannot add different currencies: {self._currency} and {other._currency}"
            )
        return Money(self._amount + other._amount, self._currency)

    def __mul__(self, factor: object) -> Money:
        if not isinstance(factor, (int, Decimal)):
            return NotImplemented
        return Money(self._amount * factor, self._currency)

    def __rmul__(self, factor: object) -> Money:
        return self.__mul__(factor)


def main() -> None:
    """Exercise Money dunder methods across operators, sorting, and hashing."""
    print("=== 1. __repr__ and __str__ ===")
    price = Money("19.99", "USD")
    tax = Money("1.60", "USD")
    print(f"repr(price) : {repr(price)}")
    print(f"str(price)  : {str(price)}")
    print()

    print("=== 2. Arithmetic Operators (__add__, __mul__, __rmul__) ===")
    subtotal = price + tax
    bulk_left = price * 3
    bulk_right = 3 * price
    print(f"price + tax : {subtotal}")
    print(f"price * 3   : {bulk_left}")
    print(f"3 * price   : {bulk_right}")
    print()

    print("=== 3. Equality, Hashing (Sets/Dicts), and Sorting ===")
    same_price = Money("19.99", "USD")
    unique_prices = {price, same_price, tax, subtotal}
    print(f"price == same_price   : {price == same_price}")
    print(f"Unique set count      : {len(unique_prices)}")
    print(f"Sorted USD amounts    : {[str(m) for m in sorted(unique_prices)]}")
    print()

    print("=== 4. Currency Safety Check ===")
    euros = Money("10.00", "EUR")
    try:
        _ = price + euros
    except ValueError as exc:
        print(f"Prevented cross-currency addition: {exc}")


if __name__ == "__main__":
    main()
