"""
Example 002: Repository Pattern, Service Layer, and Atomic Transactions with Rollback.

Demonstrates:
1. Separating SQL queries (AccountRepository) from business rules (TransferService)
   and HTTP routing (FastAPI endpoints).
2. Controlling transaction boundaries explicitly with `session.begin()` / rollback
   so money transfers are strictly atomic.
3. Proving via TestClient that an error mid-transfer rolls back the debit so
   total ledger balance never drifts.
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import CheckConstraint, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base for banking ledger models."""


class AccountModel(Base):
    """Bank account with a non-negative balance constraint."""

    __tablename__ = "accounts"
    __table_args__ = (CheckConstraint("balance_cents >= 0", name="ck_non_negative_balance"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    balance_cents: Mapped[int] = mapped_column(Integer, nullable=False)


class LedgerEntryModel(Base):
    """Immutable audit record of each completed transfer."""

    __tablename__ = "ledger_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    from_account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    to_account_id: Mapped[int] = mapped_column(Integer, nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)


engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base.metadata.create_all(bind=engine)


class DomainError(Exception):
    """Base domain exception translated into HTTP errors at the API boundary."""


class InsufficientFundsError(DomainError):
    """Raised when the source account lacks balance for the transfer."""


class AccountNotFoundError(DomainError):
    """Raised when either transfer account does not exist."""


class AccountRepository:
    """Data-access layer encapsulating all SQLAlchemy queries for accounts."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, account_id: int) -> AccountModel | None:
        return self._session.get(AccountModel, account_id)

    def list_all(self) -> list[AccountModel]:
        return list(self._session.scalars(select(AccountModel).order_by(AccountModel.id)).all())

    def create(self, owner: str, balance_cents: int) -> AccountModel:
        account = AccountModel(owner=owner, balance_cents=balance_cents)
        self._session.add(account)
        self._session.flush()
        return account

    def record_ledger(self, from_id: int, to_id: int, amount_cents: int) -> LedgerEntryModel:
        entry = LedgerEntryModel(
            from_account_id=from_id,
            to_account_id=to_id,
            amount_cents=amount_cents,
        )
        self._session.add(entry)
        self._session.flush()
        return entry


class TransferService:
    """Business logic coordinating atomic transfers across two accounts."""

    def __init__(self, session: Session, repo: AccountRepository) -> None:
        self._session = session
        self._repo = repo

    def transfer(
        self,
        from_account_id: int,
        to_account_id: int,
        amount_cents: int,
        simulate_mid_tx_failure: bool = False,
    ) -> dict[str, int]:
        """Execute debit, credit, and ledger write inside a single atomic transaction."""
        if from_account_id == to_account_id:
            raise DomainError("Source and destination accounts must differ")

        try:
            source = self._repo.get_by_id(from_account_id)
            target = self._repo.get_by_id(to_account_id)
            if source is None or target is None:
                raise AccountNotFoundError("One or both accounts do not exist")
            if source.balance_cents < amount_cents:
                raise InsufficientFundsError("Insufficient funds for transfer")

            # Step 1: Debit source
            source.balance_cents -= amount_cents
            self._session.flush()

            # Optional fault injection to demonstrate rollback atomicity
            if simulate_mid_tx_failure:
                raise RuntimeError("Simulated crash after debit and before credit")

            # Step 2: Credit destination and log ledger entry
            target.balance_cents += amount_cents
            entry = self._repo.record_ledger(from_account_id, to_account_id, amount_cents)

            self._session.commit()
            return {
                "ledger_entry_id": entry.id,
                "from_balance_cents": source.balance_cents,
                "to_balance_cents": target.balance_cents,
            }
        except Exception:
            self._session.rollback()
            raise


class AccountCreate(BaseModel):
    owner: str = Field(min_length=2, max_length=80)
    balance_cents: int = Field(ge=0)


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str
    balance_cents: int


class TransferRequest(BaseModel):
    from_account_id: int
    to_account_id: int
    amount_cents: int = Field(gt=0)
    simulate_mid_tx_failure: bool = False


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_transfer_service(db: Session = Depends(get_db)) -> TransferService:
    return TransferService(session=db, repo=AccountRepository(db))


app = FastAPI(title="Repository Pattern and Atomic Transactions Demo")


@app.post("/accounts", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)) -> AccountModel:
    repo = AccountRepository(db)
    account = repo.create(owner=payload.owner, balance_cents=payload.balance_cents)
    db.commit()
    return account


@app.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: Session = Depends(get_db)) -> list[AccountModel]:
    return AccountRepository(db).list_all()


@app.post("/transfers")
def execute_transfer(
    payload: TransferRequest,
    service: TransferService = Depends(get_transfer_service),
) -> dict[str, int]:
    try:
        return service.transfer(
            from_account_id=payload.from_account_id,
            to_account_id=payload.to_account_id,
            amount_cents=payload.amount_cents,
            simulate_mid_tx_failure=payload.simulate_mid_tx_failure,
        )
    except AccountNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InsufficientFundsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except DomainError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transfer aborted and rolled back: {exc}",
        ) from exc


if __name__ == "__main__":
    with TestClient(app) as client:
        alice = client.post("/accounts", json={"owner": "Alice", "balance_cents": 10000}).json()
        bob = client.post("/accounts", json={"owner": "Bob", "balance_cents": 5000}).json()
        print("Seeded accounts ->", alice, bob)

        # 1. Successful atomic transfer: Alice sends 2500 cents to Bob
        ok = client.post(
            "/transfers",
            json={"from_account_id": alice["id"], "to_account_id": bob["id"], "amount_cents": 2500},
        )
        assert ok.status_code == 200
        print("Successful transfer ->", ok.json())
        assert ok.json()["from_balance_cents"] == 7500
        assert ok.json()["to_balance_cents"] == 7500

        # 2. Mid-transaction crash must roll back the debit completely!
        failed = client.post(
            "/transfers",
            json={
                "from_account_id": alice["id"],
                "to_account_id": bob["id"],
                "amount_cents": 4000,
                "simulate_mid_tx_failure": True,
            },
        )
        assert failed.status_code == 500
        print("Simulated failure response ->", failed.json())

        # Verify balances remained untouched (7500 and 7500)
        accounts_after = client.get("/accounts").json()
        print("Accounts after rollback ->", accounts_after)
        assert accounts_after[0]["balance_cents"] == 7500
        assert accounts_after[1]["balance_cents"] == 7500

        # 3. Overdraft attempt rejected with 409 Conflict
        overdraft = client.post(
            "/transfers",
            json={"from_account_id": alice["id"], "to_account_id": bob["id"], "amount_cents": 99999},
        )
        assert overdraft.status_code == 409

    print("All repository and atomic rollback assertions passed.")
