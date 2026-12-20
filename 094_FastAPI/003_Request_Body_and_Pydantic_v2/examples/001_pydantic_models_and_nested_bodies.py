"""Example 001: Pydantic v2 request bodies, ConfigDict, and nested models.

Demonstrates:
- Defining strict request schemas with ConfigDict(extra="forbid", str_strip_whitespace=True).
- Validating nested BaseModel objects and lists of nested models.
- Enforcing email format via regex pattern without requiring external email-validator.
- Returning normalized, validated order payloads with automatic OpenAPI schemas.
"""

from decimal import Decimal

from fastapi import FastAPI, status
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Pydantic v2 Nested Models Demo")

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ShippingAddress(BaseModel):
    """Nested address model with automatic whitespace trimming."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    street: str = Field(min_length=3, max_length=120)
    city: str = Field(min_length=2, max_length=60)
    country_code: str = Field(pattern=r"^[A-Z]{2}$", examples=["DE", "US"])
    postal_code: str = Field(min_length=3, max_length=16)


class OrderLineItem(BaseModel):
    """Single item inside a customer order."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sku: str = Field(pattern=r"^[A-Z]{3}-\d{4}$")
    quantity: int = Field(ge=1, le=99)
    unit_price: Decimal = Field(gt=Decimal("0"), max_digits=10, decimal_places=2)


class CreateOrderRequest(BaseModel):
    """Composite request body combining scalars, nested object, and item list."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    customer_email: str = Field(pattern=EMAIL_PATTERN)
    address: ShippingAddress
    items: list[OrderLineItem] = Field(min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=250)


@app.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(payload: CreateOrderRequest) -> dict[str, object]:
    """Accept a deeply nested order body and compute its subtotal."""
    subtotal = sum(item.unit_price * item.quantity for item in payload.items)
    return {
        "customer_email": payload.customer_email,
        "ship_to_city": payload.address.city,
        "item_count": len(payload.items),
        "subtotal": str(subtotal),
    }


def run_self_tests() -> None:
    """Verify valid nested payload, whitespace stripping, and extra-field rejection."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    valid_payload = {
        "customer_email": "  ada@example.com  ",
        "address": {
            "street": "  42 Innovation Way ",
            "city": " Berlin ",
            "country_code": "DE",
            "postal_code": "10115",
        },
        "items": [
            {"sku": "LAP-1001", "quantity": 2, "unit_price": "1250.50"},
            {"sku": "MOU-0042", "quantity": 1, "unit_price": "49.00"},
        ],
    }

    ok_resp = client.post("/orders", json=valid_payload)
    assert ok_resp.status_code == 201
    assert ok_resp.json() == {
        "customer_email": "ada@example.com",
        "ship_to_city": "Berlin",
        "item_count": 2,
        "subtotal": "2550.00",
    }
    print("POST /orders (valid) ->", ok_resp.status_code, ok_resp.json())

    extra_field_payload = {**valid_payload, "unexpected_flag": True}
    extra_resp = client.post("/orders", json=extra_field_payload)
    assert extra_resp.status_code == 422
    assert extra_resp.json()["detail"][0]["type"] == "extra_forbidden"
    print("POST /orders (extra field) ->", extra_resp.status_code, "extra_forbidden")

    empty_items_payload = {**valid_payload, "items": []}
    empty_resp = client.post("/orders", json=empty_items_payload)
    assert empty_resp.status_code == 422
    assert empty_resp.json()["detail"][0]["type"] == "too_short"
    print("POST /orders (empty items) ->", empty_resp.status_code, "too_short")

    print("All Chapter 003 Example 001 checks passed.")


if __name__ == "__main__":
    run_self_tests()
