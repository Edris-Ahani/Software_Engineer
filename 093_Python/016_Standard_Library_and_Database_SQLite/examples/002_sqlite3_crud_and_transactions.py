"""
Purpose:
    Demonstrate relational database programming with Python's built-in
    `sqlite3` module: schema creation, parameterized CRUD queries, `sqlite3.Row`
    column access, SQL injection safety, and transactional rollback on errors.

Concepts demonstrated:
    - Opening an in-memory `:memory:` SQLite database (zero leftover files)
    - Accessing columns by name using `conn.row_factory = sqlite3.Row`
    - Using `?` and `:name` parameter placeholders to prevent SQL injection
    - Atomic multi-statement transactions via `with conn:` and automatic rollback
    - Enforcing foreign key constraints with `PRAGMA foreign_keys = ON`

How to run:
    Windows: cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py
    Linux/macOS: python3 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py
"""

from __future__ import annotations

import sqlite3
from typing import Any


def initialize_schema(conn: sqlite3.Connection) -> None:
    """Create the accounts table with strict balance constraint."""
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        CREATE TABLE accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner TEXT NOT NULL UNIQUE,
            balance_cents INTEGER NOT NULL CHECK (balance_cents >= 0)
        );
        """
    )


def create_account(conn: sqlite3.Connection, owner: str, balance_cents: int) -> int:
    """Insert a new account using a parameterized query and return its row ID."""
    with conn:
        cursor = conn.execute(
            "INSERT INTO accounts (owner, balance_cents) VALUES (?, ?)",
            (owner, balance_cents),
        )
    assert cursor.lastrowid is not None
    return int(cursor.lastrowid)


def get_account_by_owner(conn: sqlite3.Connection, owner: str) -> dict[str, Any] | None:
    """Query a single account safely using a named parameter."""
    row = conn.execute(
        "SELECT id, owner, balance_cents FROM accounts WHERE owner = :owner",
        {"owner": owner},
    ).fetchone()
    return dict(row) if row is not None else None


def transfer_funds(
    conn: sqlite3.Connection,
    from_owner: str,
    to_owner: str,
    amount_cents: int,
) -> None:
    """Atomically move funds between two accounts; rolls back automatically on failure."""
    if amount_cents <= 0:
        raise ValueError("Transfer amount must be positive")

    with conn:
        sender = conn.execute(
            "SELECT balance_cents FROM accounts WHERE owner = ?",
            (from_owner,),
        ).fetchone()
        if sender is None:
            raise LookupError(f"Unknown sender: {from_owner}")
        if sender["balance_cents"] < amount_cents:
            raise ValueError("Insufficient funds for transfer")

        conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents - ? WHERE owner = ?",
            (amount_cents, from_owner),
        )
        updated = conn.execute(
            "UPDATE accounts SET balance_cents = balance_cents + ? WHERE owner = ?",
            (amount_cents, to_owner),
        )
        if updated.rowcount != 1:
            # Raising inside `with conn:` rolls back the debit automatically!
            raise LookupError(f"Unknown recipient: {to_owner}")


def main() -> None:
    """Run CRUD, SQL-injection defense, and atomic rollback demonstrations."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        initialize_schema(conn)

        print("=== 1. Creating Accounts (Parameterized INSERT) ===")
        alice_id = create_account(conn, "alice", 10_000)
        bob_id = create_account(conn, "bob", 5_000)
        print(f"Created Alice (id={alice_id}) and Bob (id={bob_id})")

        print("\n=== 2. SQL Injection Attempt Neutralized by Parameters ===")
        malicious_input = "alice' OR '1'='1"
        injected_lookup = get_account_by_owner(conn, malicious_input)
        print(f"Lookup for {malicious_input!r} returned: {injected_lookup}")
        assert injected_lookup is None

        print("\n=== 3. Successful Atomic Transfer ===")
        transfer_funds(conn, "alice", "bob", 2_500)
        alice = get_account_by_owner(conn, "alice")
        bob = get_account_by_owner(conn, "bob")
        print(f"After transfer: Alice={alice}, Bob={bob}")
        assert alice is not None and alice["balance_cents"] == 7_500
        assert bob is not None and bob["balance_cents"] == 7_500

        print("\n=== 4. Failed Transfer Triggers Automatic Rollback ===")
        try:
            transfer_funds(conn, "alice", "nonexistent_user", 1_000)
        except LookupError as exc:
            print(f"Caught expected error: {exc}")

        alice_after_fail = get_account_by_owner(conn, "alice")
        print(f"Alice balance after rolled-back transfer: {alice_after_fail}")
        assert alice_after_fail is not None and alice_after_fail["balance_cents"] == 7_500

        print("\n=== 5. Updating and Deleting Rows ===")
        with conn:
            conn.execute("DELETE FROM accounts WHERE owner = ?", ("bob",))
        remaining = [dict(r) for r in conn.execute("SELECT id, owner, balance_cents FROM accounts")]
        print(f"Remaining rows: {remaining}")
        assert len(remaining) == 1
        print("\nAll SQLite CRUD and transaction assertions passed successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
