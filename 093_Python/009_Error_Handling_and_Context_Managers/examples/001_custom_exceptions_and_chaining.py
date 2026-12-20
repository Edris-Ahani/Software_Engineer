"""Demonstrate custom exception hierarchies, exception chaining, and EAFP vs LBYL.

Purpose:
    Illustrate clean error-handling architecture in Python: designing a domain
    exception hierarchy, distinguishing `try/except/else/finally`, chaining
    root causes with `raise ... from ...` vs suppressing noise with `from None`,
    and comparing EAFP and LBYL idioms.

Concepts demonstrated:
    - Custom domain exception hierarchy inheriting from `Exception`
    - Full `try / except / else / finally` control flow
    - Explicit exception chaining (`raise ... from exc`) and suppression (`from None`)
    - EAFP (Easier to Ask for Forgiveness than Permission) vs LBYL

How to run:
    Windows: cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py
    Linux/macOS: python3 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py
"""

from __future__ import annotations


class BillingError(Exception):
    """Base exception for all billing-domain errors."""


class InvalidAmountError(BillingError):
    """Raised when an amount cannot be parsed or is non-positive."""


class AccountNotFoundError(BillingError):
    """Raised when a requested account ID does not exist."""


class InsufficientFundsError(BillingError):
    """Raised when an account balance cannot cover a charge."""

    def __init__(self, account_id: str, balance: float, requested: float) -> None:
        self.account_id = account_id
        self.balance = balance
        self.requested = requested
        super().__init__(
            f"Account {account_id!r} has ${balance:.2f}, cannot charge ${requested:.2f}"
        )


def parse_charge_amount(raw_amount: str) -> float:
    """Parse a raw string into a positive charge amount, preserving root cause."""
    try:
        value = float(raw_amount)
    except ValueError as exc:
        raise InvalidAmountError(f"Could not parse amount {raw_amount!r}") from exc

    if value <= 0:
        raise InvalidAmountError(f"Charge amount must be positive, got {value}")
    return value


def lookup_balance_eafp(accounts: dict[str, float], account_id: str) -> float:
    """Retrieve balance using EAFP and hide low-level KeyError via `from None`."""
    try:
        return accounts[account_id]
    except KeyError:
        raise AccountNotFoundError(f"Unknown account: {account_id!r}") from None


def process_charge(accounts: dict[str, float], account_id: str, raw_amount: str) -> None:
    """Demonstrate full try / except / else / finally lifecycle."""
    print(f"Attempting charge: account={account_id!r}, raw_amount={raw_amount!r}")
    try:
        amount = parse_charge_amount(raw_amount)
        balance = lookup_balance_eafp(accounts, account_id)
        if amount > balance:
            raise InsufficientFundsError(account_id, balance, amount)
    except BillingError as exc:
        print(f"  [HANDLED {type(exc).__name__}] {exc}")
        print(
            f"    __cause__={exc.__cause__!r}, "
            f"__suppress_context__={exc.__suppress_context__}"
        )
    else:
        accounts[account_id] -= amount
        print(f"  [SUCCESS] Charged ${amount:.2f}; new balance=${accounts[account_id]:.2f}")
    finally:
        print("  [FINALLY] Audit log entry recorded.")
    print()


def compare_eafp_and_lbyl(config: dict[str, str]) -> None:
    """Contrast LBYL and EAFP when reading an optional integer configuration."""
    print("=== EAFP vs LBYL Comparison ===")
    # LBYL: Look Before You Leap (checks before converting)
    raw_lbyl = config.get("retries")
    if raw_lbyl is not None and raw_lbyl.isdigit():
        retries_lbyl = int(raw_lbyl)
    else:
        retries_lbyl = 3

    # EAFP: Easier to Ask for Forgiveness than Permission (handles negatives, spaces, etc.)
    try:
        retries_eafp = int(config["retries"])
    except (KeyError, ValueError):
        retries_eafp = 3

    print(f"Config input : {config}")
    print(f"LBYL result  : {retries_lbyl}")
    print(f"EAFP result  : {retries_eafp}")


def main() -> None:
    """Execute custom exception and chaining scenarios."""
    accounts = {"acct-1": 100.00}

    print("=== Domain Exception Hierarchy & Chaining ===")
    process_charge(accounts, "acct-1", "25.50")
    process_charge(accounts, "acct-1", "not-a-number")
    process_charge(accounts, "acct-999", "10.00")
    process_charge(accounts, "acct-1", "500.00")

    compare_eafp_and_lbyl({"retries": "5"})
    compare_eafp_and_lbyl({"retries": "-1"})


if __name__ == "__main__":
    main()
