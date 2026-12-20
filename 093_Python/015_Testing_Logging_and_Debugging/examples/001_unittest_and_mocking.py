"""
Purpose:
    Demonstrate automated unit testing in Python using `unittest`, `subTest`,
    `unittest.mock.Mock`, and `unittest.mock.patch`, executed programmatically
    so this script serves as a standalone runnable example.

Concepts demonstrated:
    - Structuring test cases with `unittest.TestCase` and `setUp`
    - Table-driven parameterized checks with `self.subTest(...)`
    - Isolating external dependencies with `unittest.mock.Mock` and `patch`
    - Asserting raised exceptions (`assertRaises`) and call arguments (`assert_called_once_with`)
    - Running a test suite programmatically and verifying zero failures

How to run:
    Windows: cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py
    Linux/macOS: python3 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py
"""

from __future__ import annotations

import unittest
from dataclasses import dataclass
from typing import Protocol
from unittest.mock import Mock, patch


class PaymentGateway(Protocol):
    """External payment provider boundary injected into BillingService."""

    def charge(self, account_id: str, amount_cents: int) -> str:
        ...


@dataclass(frozen=True)
class Receipt:
    """Confirmed payment receipt returned by BillingService."""

    account_id: str
    amount_cents: int
    transaction_id: str


def calculate_discounted_price(price_cents: int, discount_percent: int) -> int:
    """Compute final integer price in cents after applying a valid percentage discount."""
    if price_cents < 0:
        raise ValueError("price_cents must be non-negative")
    if not (0 <= discount_percent <= 100):
        raise ValueError("discount_percent must be between 0 and 100")
    return price_cents - (price_cents * discount_percent) // 100


def fetch_exchange_rate(currency: str) -> float:
    """Simulated external network call that will be patched during tests."""
    raise RuntimeError(f"Live network call should be mocked in unit tests ({currency})")


class BillingService:
    """Service coordinating discount calculation and payment charging."""

    def __init__(self, gateway: PaymentGateway) -> None:
        self._gateway = gateway

    def checkout(self, account_id: str, price_cents: int, discount_percent: int = 0) -> Receipt:
        final_amount = calculate_discounted_price(price_cents, discount_percent)
        if final_amount == 0:
            return Receipt(account_id=account_id, amount_cents=0, transaction_id="FREE-000")
        tx_id = self._gateway.charge(account_id, final_amount)
        return Receipt(account_id=account_id, amount_cents=final_amount, transaction_id=tx_id)

    def convert_to_usd_cents(self, local_cents: int, currency: str) -> int:
        rate = fetch_exchange_rate(currency)
        return round(local_cents * rate)


class TestBillingService(unittest.TestCase):
    """Unit tests covering pure calculations, dependency mocks, and patching."""

    def setUp(self) -> None:
        self.mock_gateway = Mock()
        self.mock_gateway.charge.return_value = "TX-98765"
        self.service = BillingService(gateway=self.mock_gateway)

    def test_discount_table_with_subtest(self) -> None:
        cases = [
            (1000, 0, 1000),
            (1000, 10, 900),
            (2550, 20, 2040),
            (500, 100, 0),
        ]
        for price, discount, expected in cases:
            with self.subTest(price=price, discount=discount):
                self.assertEqual(calculate_discounted_price(price, discount), expected)

    def test_invalid_discount_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            calculate_discounted_price(1000, 120)
        with self.assertRaises(ValueError):
            calculate_discounted_price(-10, 5)

    def test_checkout_charges_gateway_and_returns_receipt(self) -> None:
        receipt = self.service.checkout("acct-42", price_cents=2000, discount_percent=25)
        self.assertEqual(receipt.amount_cents, 1500)
        self.assertEqual(receipt.transaction_id, "TX-98765")
        self.mock_gateway.charge.assert_called_once_with("acct-42", 1500)

    def test_free_checkout_skips_payment_gateway(self) -> None:
        receipt = self.service.checkout("acct-42", price_cents=1000, discount_percent=100)
        self.assertEqual(receipt.transaction_id, "FREE-000")
        self.mock_gateway.charge.assert_not_called()

    @patch(f"{__name__}.fetch_exchange_rate", return_value=1.10)
    def test_currency_conversion_with_patch(self, mock_rate: Mock) -> None:
        usd_cents = self.service.convert_to_usd_cents(1000, "EUR")
        self.assertEqual(usd_cents, 1100)
        mock_rate.assert_called_once_with("EUR")


def main() -> None:
    """Run the unittest suite programmatically and assert zero failures."""
    print("=== Running Self-Contained unittest Suite ===")
    program = unittest.main(module=__name__, argv=[__file__, "-v"], exit=False)
    result = program.result
    assert result.wasSuccessful(), "One or more unit tests failed!"
    print(f"\nVerified {result.testsRun} unit test methods with 0 failures and 0 errors.")


if __name__ == "__main__":
    main()
