"""Example 003: Dependencies with yield (resource cleanup) and dependency_overrides.

Demonstrates:
- Managing transactional resources via a generator dependency using try / yield / except / finally.
- Automatic commit on success, automatic rollback on error, and guaranteed close() cleanup.
- Swapping production dependencies cleanly in tests with app.dependency_overrides.
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status

app = FastAPI(title="Yield Lifecycle & Dependency Overrides Demo")

LIFECYCLE_EVENTS: list[str] = []


class FakeTransactionSession:
    """Simulated database/unit-of-work session tracking lifecycle events."""

    def __init__(self, label: str) -> None:
        self.label = label
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def execute(self, statement: str) -> str:
        LIFECYCLE_EVENTS.append(f"{self.label}:execute:{statement}")
        return f"executed:{statement}"

    def commit(self) -> None:
        self.committed = True
        LIFECYCLE_EVENTS.append(f"{self.label}:commit")

    def rollback(self) -> None:
        self.rolled_back = True
        LIFECYCLE_EVENTS.append(f"{self.label}:rollback")

    def close(self) -> None:
        self.closed = True
        LIFECYCLE_EVENTS.append(f"{self.label}:close")


def get_db_session() -> Iterator[FakeTransactionSession]:
    """Yield a transactional session and guarantee commit/rollback + close cleanup."""
    session = FakeTransactionSession(label="prod_db")
    LIFECYCLE_EVENTS.append("prod_db:open")
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


SessionDep = Annotated[FakeTransactionSession, Depends(get_db_session)]


@app.post("/transfers")
def create_transfer(
    amount: int,
    session: SessionDep,
) -> dict[str, object]:
    """Perform a transfer; negative amounts trigger rollback inside yield cleanup."""
    if amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transfer amount must be positive",
        )
    result = session.execute(f"TRANSFER {amount}")
    return {"db": session.label, "result": result}


def run_self_tests() -> None:
    """Verify commit on success, rollback on error, and app.dependency_overrides."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    # 1. Success path -> open -> execute -> commit -> close
    LIFECYCLE_EVENTS.clear()
    ok_resp = client.post("/transfers?amount=500")
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"db": "prod_db", "result": "executed:TRANSFER 500"}
    assert LIFECYCLE_EVENTS == [
        "prod_db:open",
        "prod_db:execute:TRANSFER 500",
        "prod_db:commit",
        "prod_db:close",
    ]
    print("Success lifecycle ->", LIFECYCLE_EVENTS)

    # 2. Failure path -> open -> rollback -> close
    LIFECYCLE_EVENTS.clear()
    fail_resp = client.post("/transfers?amount=-10")
    assert fail_resp.status_code == 400
    assert LIFECYCLE_EVENTS == [
        "prod_db:open",
        "prod_db:rollback",
        "prod_db:close",
    ]
    print("Failure lifecycle ->", LIFECYCLE_EVENTS)

    # 3. Swap production DB dependency with an isolated test double via dependency_overrides
    def override_get_db_session() -> Iterator[FakeTransactionSession]:
        test_session = FakeTransactionSession(label="in_memory_test_db")
        LIFECYCLE_EVENTS.append("in_memory_test_db:open")
        try:
            yield test_session
            test_session.commit()
        finally:
            test_session.close()

    LIFECYCLE_EVENTS.clear()
    app.dependency_overrides[get_db_session] = override_get_db_session
    try:
        override_resp = client.post("/transfers?amount=250")
        assert override_resp.status_code == 200
        assert override_resp.json() == {
            "db": "in_memory_test_db",
            "result": "executed:TRANSFER 250",
        }
        assert LIFECYCLE_EVENTS == [
            "in_memory_test_db:open",
            "in_memory_test_db:execute:TRANSFER 250",
            "in_memory_test_db:commit",
            "in_memory_test_db:close",
        ]
        print("Override lifecycle ->", LIFECYCLE_EVENTS)
    finally:
        # Always clear overrides so subsequent tests never see stale test doubles
        app.dependency_overrides.clear()

    print("All Chapter 006 Example 003 checks passed.")


if __name__ == "__main__":
    run_self_tests()
