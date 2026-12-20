# Chapter 016: Standard Library Essentials and Database Programming with SQLite

**Language:** English | [Persian](./016_Standard_Library_and_Database_SQLite_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 015 — Testing, Logging, and Debugging](../015_Testing_Logging_and_Debugging/015_Testing_Logging_and_Debugging_English.md) | [Next: Chapter 017 — Python Internals, Memory, and Performance →](../017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_English.md)

---

## 1. Python's "Batteries Included" Philosophy

A senior Python engineer knows when **not** to pull in a third-party dependency. Python's standard library solves a large share of everyday backend and automation problems with battle-tested, C-accelerated modules:

- **Time & Timezones:** `datetime`, `zoneinfo` (IANA timezones in Python 3.9+, paired with `tzdata` on Windows when needed).
- **Cryptography & Security:** `secrets` (CSPRNG tokens), `hashlib` (`sha256`, `scrypt`, `pbkdf2_hmac`), `hmac` (constant-time signature and hash comparison).
- **Relational Persistence:** `sqlite3` (embedded ACID SQL database requiring zero server setup).
- **Command-Line Interfaces:** `argparse` (subcommands, typed flags, auto-generated `--help`).
- **Systems & Text:** `pathlib`, `subprocess`, `shutil`, `tempfile`, `re`, `json`, `csv`, `urllib.request`.

---

## 2. Timezone-Aware `datetime` and Security (`secrets`, `hashlib`, `hmac`)

### The Golden Rule of `datetime`: Always Store and Compute in Aware UTC

A **naive** `datetime` has `tzinfo is None` and is ambiguous during Daylight Saving Time transitions and across distributed servers. Always construct **timezone-aware UTC** timestamps:

```python
from datetime import datetime, timedelta, timezone

now_utc = datetime.now(timezone.utc)  # Works on Python 3.10, 3.11, and 3.12+
expires_at = now_utc + timedelta(minutes=30)
```

> **Deprecation Warning:** `datetime.utcnow()` is deprecated in Python 3.12+ because it produces a **naive** datetime pretending to be UTC! Always use `datetime.now(timezone.utc)`. *(Python 3.11+ also offers `datetime.UTC` as a shortcut for `timezone.utc`, while `timezone.utc` remains universally compatible with 3.10+.)*

### Parsing ISO-8601 Timestamps Safely Across 3.10 & 3.12

In Python 3.11+, `datetime.fromisoformat("2026-05-15T14:30:00Z")` handles the trailing `"Z"` natively, whereas Python 3.10 raises `ValueError`. Normalizing a trailing `"Z"` to `"+00:00"` guarantees portability across both versions.

### Generating Tokens and Hashing Passwords Safely

1. **Never use `random` for tokens, API keys, or password reset links** — `random` uses a predictable Mersenne Twister PRNG. Always use **`secrets.token_urlsafe(32)`** or **`secrets.token_hex(16)`**.
2. **Never hash passwords with plain `hashlib.sha256()`** — SHA-256 is intentionally fast and vulnerable to GPU brute-forcing. Use a memory-hard KDF such as **`hashlib.scrypt`** (built into the standard library) with a unique per-user random salt (`secrets.token_bytes(16)`).
3. **Never compare secrets or password digests with `==`** — regular string/byte equality short-circuits on the first differing byte, leaking timing information. Always compare with **`hmac.compare_digest(a, b)`**.

---

## 3. Relational Persistence with `sqlite3`

Python bundles **SQLite**, the most widely deployed embedded ACID relational database in the world. It runs in-process, stores the entire database in a single portable file (or `:memory:` for fast unit tests), and supports transactions, constraints, indexes, CTEs, window functions, and JSON queries.

### Essential Best Practices

1. **Always use Parameterized Queries (`?` or `:name`)**:
   ```python
   # SAFE: SQLite binds the string as data, never executable SQL
   row = conn.execute("SELECT * FROM accounts WHERE owner = ?", (user_input,)).fetchone()

   # DANGEROUS: NEVER build SQL with f-strings or + concatenation!
   # conn.execute(f"SELECT * FROM accounts WHERE owner = '{user_input}'")
   ```
2. **Enable Named Column Access (`sqlite3.Row`)**: Setting `conn.row_factory = sqlite3.Row` lets you read `row["balance_cents"]` instead of brittle positional indexing `row[2]`.
3. **Use `with conn:` for Atomic Transactions**: Exiting a `with conn:` block normally executes `COMMIT`; raising any exception inside the block automatically executes `ROLLBACK`, keeping multi-step updates (like bank transfers) completely atomic. *(Note: `with conn:` commits/rolls back transactions, it does NOT close the connection — always close `conn.close()` in a `finally` block or via `contextlib.closing(conn)`.)*
4. **Enable Foreign Keys Explicitly**: SQLite keeps foreign-key enforcement off by default for backwards compatibility; run `conn.execute("PRAGMA foreign_keys = ON;")` on every new connection.
5. **Enable WAL Mode for File-Backed Concurrent Reads**: For multi-reader web/CLI apps using a disk SQLite file, run `PRAGMA journal_mode = WAL;` to allow readers and a writer to coexist cleanly.

---

## 4. Building Maintainable CLIs with `argparse`

`argparse` lets you create professional, self-documenting CLI tools with subcommands (`git commit`, `docker run`), automatic type conversion, choice validation, and `-h/--help` generation.

### Architecture Pattern for Testable CLIs

Never read `sys.argv` deep inside your business logic. Instead:
1. Build the parser in a pure `build_parser() -> argparse.ArgumentParser` function.
2. Accept `argv: Sequence[str] | None = None` in `main(argv)` and pass it to `parser.parse_args(argv)`.
3. Return an integer exit code (`0` for success, non-zero for failure) and invoke `raise SystemExit(main())` under `if __name__ == "__main__":`.

This pattern makes every CLI subcommand trivially unit-testable without spawning subprocesses.

---

## 5. Other High-Value Standard Library Modules at a Glance

- **`subprocess.run([...], check=True, capture_output=True, text=True)`**: Always pass arguments as a `list[str]` (avoid `shell=True` with untrusted input to prevent shell injection).
- **`tempfile.TemporaryDirectory()`**: Automatically creates and removes temporary folders even if an exception occurs.
- **`re.compile(...)`**: Pre-compile regular expressions used inside loops; prefer raw strings `r"\d{4}-\d{2}-\d{2}"`.
- **`decimal.Decimal`**: Always use `Decimal` or integer cents (never binary `float`) for financial calculations.

---

## 6. Runnable Examples

All examples use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_datetime_timezones_and_secrets.py](./examples/001_datetime_timezones_and_secrets.py)
- **Purpose:** Demonstrates timezone-aware UTC creation, `timedelta` arithmetic, fixed-offset conversion, 3.10/3.12-safe ISO-8601 parsing, `secrets.token_urlsafe`, and salted password hashing/verification using `hashlib.scrypt` and `hmac.compare_digest`.
- **Run (Windows):** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py`
- **Run (Linux/macOS):** `python3 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py`
- **Input:** Built-in ISO timestamp and sample password.
- **Expected Output Summary:** Prints UTC timestamp, +30-minute expiry, UTC+03:30 converted view, parsed ISO timestamp, URL-safe/hex tokens, and `True`/`False` password verification results.
- **Limitations:** Uses a fixed offset (`timezone(timedelta(...))`) rather than `zoneinfo.ZoneInfo("Asia/Tehran")` so it runs reliably on Windows machines without the optional `tzdata` package installed.

### Example 002: [002_sqlite3_crud_and_transactions.py](./examples/002_sqlite3_crud_and_transactions.py)
- **Purpose:** Demonstrates in-memory SQLite schema creation, parameterized CRUD operations, `sqlite3.Row`, neutralization of an SQL injection payload (`alice' OR '1'='1`), atomic fund transfers, and automatic rollback when the recipient does not exist.
- **Run (Windows):** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py`
- **Run (Linux/macOS):** `python3 016_Standard_Library_and_Database_SQLite/examples/002_sqlite3_crud_and_transactions.py`
- **Input:** In-memory SQLite `:memory:` database (leaves zero files on disk).
- **Expected Output Summary:** Confirms SQL injection returns `None`, successful transfer moves 2,500 cents atomically (`alice=7500`, `bob=7500`), failed transfer rolls back cleanly so Alice retains `7500`, and deletion leaves 1 row.
- **Limitations:** `:memory:` databases disappear when the connection closes; pass a `Path` for persistent storage.

### Example 003: [003_argparse_cli_tool.py](./examples/003_argparse_cli_tool.py)
- **Purpose:** Implements a testable multi-subcommand CLI (`stats` and `filter`) accepting an explicit `argv` parameter; runs a built-in self-demo automatically when invoked with no arguments.
- **Run Self-Demo (Windows):** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py`
- **Run Custom Command (Windows):** `cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py stats --numbers 10 20 30 --metric mean`
- **Run (Linux/macOS):** `python3 016_Standard_Library_and_Database_SQLite/examples/003_argparse_cli_tool.py`
- **Input:** Either no arguments (runs 3 verified demo commands) or standard CLI flags.
- **Expected Output Summary:** Prints formatted statistics (`count=4 | sum=84.00 | mean=21.00 | median=21.00`), median output (`median=15.00`), filtered range results (`matched=[10.0, 17.0, 25.0]`), and confirms all assertions passed.
- **Limitations:** Invalid CLI arguments trigger `argparse`'s default `SystemExit(2)` with usage help printed to `stderr`.

---

## 7. Common Mistakes & Pitfalls

1. **Using `datetime.utcnow()` or mixing naive and aware datetimes**: Raises `TypeError: can't subtract offset-naive and offset-aware datetimes`. Always use `datetime.now(timezone.utc)`.
2. **String-interpolating user input into SQL**: Even `LIKE f"%{query}%"` opens SQL injection vulnerabilities! Pass `("%" + query + "%",)` as a query parameter instead.
3. **Forgetting the trailing comma in single-parameter SQLite tuples**: `conn.execute("... WHERE id = ?", (user_id))` fails because `(user_id)` is not a tuple — write `(user_id,)`!
4. **Thinking `with sqlite3.connect(...) as conn:` closes the connection**: It only commits/rolls back the transaction. You must still call `conn.close()`!
5. **Using `random` instead of `secrets` for security tokens**: `random` outputs can be predicted after observing past values.
6. **Passing `shell=True` to `subprocess.run()` with unsanitized strings**: Enables arbitrary command injection.

---

## 8. Mini Practice Exercises

1. **SQLite Foreign Keys & Joins:** Create an in-memory SQLite schema with two tables (`users` and `tasks` referencing `users(id)` via `FOREIGN KEY ... ON DELETE CASCADE`). Enable `PRAGMA foreign_keys = ON;`, verify that inserting a task for a nonexistent `user_id` raises `sqlite3.IntegrityError`, and confirm deleting a user cascades to their tasks.
2. **Signed Webhook Verification:** Using `hmac.new(secret_bytes, payload_bytes, hashlib.sha256).hexdigest()` and `hmac.compare_digest`, write `sign_payload(...)` and `verify_signature(...)` functions and test valid, tampered, and wrong-secret payloads.
3. **Add a `top` Subcommand to `argparse`:** Extend Example 003 with a third subcommand `top --numbers ... --k 2` that returns the `k` largest values (reusing `heapq.nlargest`) and validate that `k >= 1`.
