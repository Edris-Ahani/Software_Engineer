"""
Purpose:
    Demonstrate modern Python type hints (Python 3.10+), including built-in
    generic collections, union syntax (`|`), Literal, Final, TypedDict,
    and NewType.

Concepts demonstrated:
    - Built-in generic collection annotations (`list[str]`, `dict[str, float]`)
    - PEP 604 union types (`int | None`) and optional defaults
    - `Literal` for restricted constant values
    - `Final` for constant bindings that should not be reassigned
    - `TypedDict` for structured dictionary schemas (required and optional keys)
    - `NewType` for nominal domain identifiers with zero runtime overhead

How to run:
    Windows: cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py
    Linux/macOS: python3 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py
"""

from __future__ import annotations

from typing import Final, Literal, NewType, TypedDict

# Nominal types prevent accidentally swapping IDs that share the same underlying type.
UserId = NewType("UserId", int)
OrderId = NewType("OrderId", int)

# Literal restricts a value to an exact finite set of allowed constants.
OrderStatus = Literal["pending", "paid", "shipped", "cancelled"]
CurrencyCode = Literal["USD", "EUR", "GBP"]

# Final signals to static type checkers that this constant must not be rebound.
MAX_LINE_ITEMS: Final[int] = 100
DEFAULT_CURRENCY: Final[CurrencyCode] = "USD"


class OrderBase(TypedDict):
    """Required keys for every order payload."""

    order_id: OrderId
    user_id: UserId
    status: OrderStatus
    items: list[str]
    total_amount: float


class OrderPayload(OrderBase, total=False):
    """Extends OrderBase with optional keys compatible with Python 3.10+."""

    coupon_code: str | None
    currency: CurrencyCode


def find_user_email(
    directory: dict[UserId, str],
    user_id: UserId,
) -> str | None:
    """Return the email address for a user or None if not found."""
    return directory.get(user_id)


def create_order(
    order_id: OrderId,
    user_id: UserId,
    items: list[str],
    unit_prices: dict[str, float],
    coupon_code: str | None = None,
    currency: CurrencyCode = DEFAULT_CURRENCY,
) -> OrderPayload:
    """Build a typed dictionary representing an e-commerce order."""
    if len(items) > MAX_LINE_ITEMS:
        raise ValueError(f"Order cannot exceed {MAX_LINE_ITEMS} items")

    total = round(sum(unit_prices[item] for item in items), 2)
    payload: OrderPayload = {
        "order_id": order_id,
        "user_id": user_id,
        "status": "pending",
        "items": list(items),
        "total_amount": total,
        "currency": currency,
    }
    if coupon_code is not None:
        payload["coupon_code"] = coupon_code
    return payload


def transition_status(
    order: OrderPayload,
    new_status: OrderStatus,
) -> OrderPayload:
    """Return an updated copy of the order with the requested status."""
    updated: OrderPayload = {**order, "status": new_status}
    return updated


def format_order_summary(order: OrderPayload, user_email: str | None) -> str:
    """Render a concise human-readable summary of an order."""
    recipient = user_email if user_email is not None else "<unknown-user>"
    currency = order.get("currency", DEFAULT_CURRENCY)
    coupon = order.get("coupon_code") or "NONE"
    return (
        f"Order #{order['order_id']} for {recipient} | "
        f"Status: {order['status']} | "
        f"Items: {len(order['items'])} | "
        f"Total: {order['total_amount']:.2f} {currency} | "
        f"Coupon: {coupon}"
    )


def main() -> None:
    """Run demonstrations for basic type annotations, TypedDict, and NewType."""
    users: dict[UserId, str] = {
        UserId(101): "alice@example.com",
        UserId(102): "bob@example.com",
    }
    catalog: dict[str, float] = {
        "mechanical-keyboard": 129.50,
        "usb-c-cable": 14.99,
        "ergonomic-mouse": 69.00,
    }

    alice_id = UserId(101)
    unknown_id = UserId(999)
    order_id = OrderId(5001)

    print("=== NewType Runtime Identity Check ===")
    print(f"UserId(101) == 101: {alice_id == 101}, runtime type: {type(alice_id).__name__}")

    print("\n=== Union Return (str | None) ===")
    alice_email = find_user_email(users, alice_id)
    missing_email = find_user_email(users, unknown_id)
    print(f"Found Alice: {alice_email}")
    print(f"Missing user: {missing_email}")

    print("\n=== TypedDict, Literal, and Final ===")
    order = create_order(
        order_id=order_id,
        user_id=alice_id,
        items=["mechanical-keyboard", "usb-c-cable"],
        unit_prices=catalog,
        coupon_code="SAVE10",
        currency="USD",
    )
    print(format_order_summary(order, alice_email))

    paid_order = transition_status(order, "paid")
    print(format_order_summary(paid_order, alice_email))

    assert paid_order["status"] == "paid"
    assert order["status"] == "pending"
    assert paid_order["total_amount"] == 144.49
    print("\nAll assertions passed successfully.")


if __name__ == "__main__":
    main()
