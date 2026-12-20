"""Example 002: Clean Architecture domain exceptions mapped via @app.exception_handler.

Demonstrates:
- Keeping business/service logic completely decoupled from FastAPI HTTPException.
- Raising pure domain exceptions (EntityNotFoundError, InsufficientBalanceError).
- Translating domain errors into consistent HTTP responses centrally via exception handlers.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class DomainError(Exception):
    """Base class for business rule violations."""


class EntityNotFoundError(DomainError):
    """Raised when a domain aggregate does not exist."""

    def __init__(self, entity: str, identifier: str) -> None:
        self.entity = entity
        self.identifier = identifier
        super().__init__(f"{entity} '{identifier}' was not found")


class InsufficientBalanceError(DomainError):
    """Raised when an account lacks funds for a requested debit."""

    def __init__(self, account_id: str, available: int, requested: int) -> None:
        self.account_id = account_id
        self.available = available
        self.requested = requested
        super().__init__(
            f"Account '{account_id}' has {available} cents, cannot debit {requested} cents"
        )


class WalletService:
    """Pure business-logic layer with zero FastAPI imports."""

    def __init__(self) -> None:
        self._balances: dict[str, int] = {"acc-100": 5000}

    def withdraw(self, account_id: str, amount_cents: int) -> int:
        """Debit an account or raise a domain-specific exception."""
        if account_id not in self._balances:
            raise EntityNotFoundError(entity="Account", identifier=account_id)
        available = self._balances[account_id]
        if amount_cents > available:
            raise InsufficientBalanceError(
                account_id=account_id,
                available=available,
                requested=amount_cents,
            )
        self._balances[account_id] = available - amount_cents
        return self._balances[account_id]


app = FastAPI(title="Domain Exception Handlers Demo")
wallet_service = WalletService()


@app.exception_handler(EntityNotFoundError)
async def handle_entity_not_found(
    request: Request, exc: EntityNotFoundError
) -> JSONResponse:
    """Translate EntityNotFoundError to HTTP 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "error": "ENTITY_NOT_FOUND",
            "entity": exc.entity,
            "identifier": exc.identifier,
            "path": request.url.path,
        },
    )


@app.exception_handler(InsufficientBalanceError)
async def handle_insufficient_balance(
    request: Request, exc: InsufficientBalanceError
) -> JSONResponse:
    """Translate InsufficientBalanceError to HTTP 409 Conflict."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "error": "INSUFFICIENT_BALANCE",
            "account_id": exc.account_id,
            "available_cents": exc.available,
            "requested_cents": exc.requested,
            "path": request.url.path,
        },
    )


class WithdrawRequest(BaseModel):
    """Request payload for account withdrawal."""

    amount_cents: int = Field(gt=0)


@app.post("/accounts/{account_id}/withdraw")
def withdraw_funds(account_id: str, payload: WithdrawRequest) -> dict[str, int | str]:
    """Thin HTTP adapter delegating all rules to WalletService."""
    new_balance = wallet_service.withdraw(account_id, payload.amount_cents)
    return {"account_id": account_id, "remaining_balance_cents": new_balance}


def run_self_tests() -> None:
    """Verify successful debit and centralized domain exception mapping."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    ok_resp = client.post("/accounts/acc-100/withdraw", json={"amount_cents": 1500})
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"account_id": "acc-100", "remaining_balance_cents": 3500}
    print("POST /accounts/acc-100/withdraw (1500) ->", ok_resp.status_code, ok_resp.json())

    overdraft_resp = client.post("/accounts/acc-100/withdraw", json={"amount_cents": 9000})
    assert overdraft_resp.status_code == 409
    assert overdraft_resp.json()["error"] == "INSUFFICIENT_BALANCE"
    assert overdraft_resp.json()["available_cents"] == 3500
    print(
        "POST /accounts/acc-100/withdraw (9000) ->",
        overdraft_resp.status_code,
        overdraft_resp.json(),
    )

    missing_resp = client.post("/accounts/acc-999/withdraw", json={"amount_cents": 100})
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"] == "ENTITY_NOT_FOUND"
    print(
        "POST /accounts/acc-999/withdraw (100) ->",
        missing_resp.status_code,
        missing_resp.json(),
    )

    print("All Chapter 005 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
