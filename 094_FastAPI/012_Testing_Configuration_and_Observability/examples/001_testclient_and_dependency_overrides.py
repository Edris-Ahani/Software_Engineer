"""Chapter 012 - Example 001: TestClient and Dependency Overrides.

Demonstrates how to test FastAPI endpoints deterministically using Starlette's
TestClient and `app.dependency_overrides` to replace an external payment gateway
dependency with a controllable in-memory fake.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


class PaymentGatewayError(RuntimeError):
    """Raised when an upstream payment processor rejects or fails a charge."""


class PaymentGateway(Protocol):
    """Contract for charging a customer through an external payment provider."""

    def charge(self, customer_id: str, amount_cents: int, currency: str) -> str:
        """Charge the customer and return a provider transaction ID."""


class ProductionPaymentGateway:
    """Placeholder for a real HTTP payment gateway client."""

    def charge(self, customer_id: str, amount_cents: int, currency: str) -> str:
        raise RuntimeError(
            "ProductionPaymentGateway must never be invoked during unit tests."
        )


@dataclass
class RecordedCharge:
    """Audit record captured by FakePaymentGateway."""

    transaction_id: str
    customer_id: str
    amount_cents: int
    currency: str


class FakePaymentGateway:
    """Deterministic in-memory fake used in automated tests."""

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.charges: list[RecordedCharge] = []

    def charge(self, customer_id: str, amount_cents: int, currency: str) -> str:
        if self.should_fail:
            raise PaymentGatewayError("Upstream gateway declined the card.")
        transaction_id = f"txn_{uuid4().hex[:10]}"
        self.charges.append(
            RecordedCharge(
                transaction_id=transaction_id,
                customer_id=customer_id,
                amount_cents=amount_cents,
                currency=currency,
            )
        )
        return transaction_id


class ChargeRequest(BaseModel):
    """Payload accepted by the checkout endpoint."""

    customer_id: str = Field(min_length=3, max_length=64)
    amount_cents: int = Field(gt=0, le=10_000_000)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class ChargeResponse(BaseModel):
    """Response returned after a successful charge."""

    transaction_id: str
    customer_id: str
    amount_cents: int
    currency: str
    status: str


def get_payment_gateway() -> PaymentGateway:
    """Default dependency providing the production gateway."""
    return ProductionPaymentGateway()


app = FastAPI(title="Checkout Service - Dependency Override Example", version="1.0.0")


@app.post(
    "/api/v1/charges",
    response_model=ChargeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_charge(
    payload: ChargeRequest,
    gateway: PaymentGateway = Depends(get_payment_gateway),
) -> ChargeResponse:
    """Charge a customer via the injected payment gateway."""
    try:
        transaction_id = gateway.charge(
            customer_id=payload.customer_id,
            amount_cents=payload.amount_cents,
            currency=payload.currency,
        )
    except PaymentGatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return ChargeResponse(
        transaction_id=transaction_id,
        customer_id=payload.customer_id,
        amount_cents=payload.amount_cents,
        currency=payload.currency,
        status="succeeded",
    )


def run_self_test() -> None:
    """Verify happy path, upstream error path, validation error, and override cleanup."""
    fake_success = FakePaymentGateway(should_fail=False)
    app.dependency_overrides[get_payment_gateway] = lambda: fake_success
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/charges",
                json={"customer_id": "cust_42", "amount_cents": 2500, "currency": "USD"},
            )
            assert response.status_code == 201, response.text
            body = response.json()
            assert body["status"] == "succeeded"
            assert body["transaction_id"].startswith("txn_")
            assert len(fake_success.charges) == 1
            assert fake_success.charges[0].amount_cents == 2500

            bad_payload = client.post(
                "/api/v1/charges",
                json={"customer_id": "cust_42", "amount_cents": -100, "currency": "usd"},
            )
            assert bad_payload.status_code == 422
    finally:
        app.dependency_overrides.clear()

    fake_failure = FakePaymentGateway(should_fail=True)
    app.dependency_overrides[get_payment_gateway] = lambda: fake_failure
    try:
        with TestClient(app) as client:
            failed = client.post(
                "/api/v1/charges",
                json={"customer_id": "cust_99", "amount_cents": 9900, "currency": "EUR"},
            )
            assert failed.status_code == 502, failed.text
            assert "declined" in failed.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()

    assert app.dependency_overrides == {}
    print("[PASS] 001_testclient_and_dependency_overrides verified all assertions.")


if __name__ == "__main__":
    run_self_test()
