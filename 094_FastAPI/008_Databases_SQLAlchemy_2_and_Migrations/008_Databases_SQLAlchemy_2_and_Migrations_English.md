[Persian](./008_Databases_SQLAlchemy_2_and_Migrations_Persian.md) | [Topic Index](../README_English.md) | [Previous: Ch 007 - Async, Background Tasks, and Lifespan](../007_Async_Background_Tasks_and_Lifespan/007_Async_Background_Tasks_and_Lifespan_English.md) | [Next: Ch 009 - Authentication, Authorization, and Security](../009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_English.md)

# Chapter 008: Databases, SQLAlchemy 2.0, and Alembic Migrations

Most real-world FastAPI services persist state in a relational database such as PostgreSQL, MySQL, or SQLite. **SQLAlchemy 2.0** introduced a dramatically cleaner, type-safe API (`DeclarativeBase`, `Mapped[T]`, `mapped_column`, and unified `select()` queries) that pairs naturally with Pydantic v2 and Python type checkers (`mypy` / `pyright`). Combined with **Alembic** for versioned schema migrations, this stack gives you deterministic schema evolution, strong transactional integrity, and predictable query performance.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Define type-annotated SQLAlchemy 2.0 ORM models using `DeclarativeBase`, `Mapped`, and `mapped_column`, and serialize them cleanly with Pydantic v2 `ConfigDict(from_attributes=True)`.
2. Manage per-request database sessions safely via FastAPI `yield` dependencies—and understand both **synchronous** (`Session` + `def` endpoints) and **asynchronous** (`AsyncSession` + `asyncpg`/`aiosqlite` + `async def` endpoints) setups.
3. Separate data-access queries from business logic using the **Repository** and **Service** patterns while enforcing strict atomic transactions and rollback safety.
4. Detect and eliminate the **N+1 query problem** using `selectinload` / `joinedload` and SQLAlchemy engine event instrumentation.
5. Configure and operate **Alembic** schema migrations (`init`, `revision --autogenerate`, `upgrade head`, `downgrade`) for production deployments.

---

## 1. Modern SQLAlchemy 2.0 Models & Session Dependencies

### Typed ORM Models (`DeclarativeBase` + `Mapped`)

In SQLAlchemy 2.0, `Column(...)` is superseded by `Mapped[...]` and `mapped_column(...)`. Your IDE and static type checker automatically know whether a field is `int`, `str`, or `str | None`:

```python
from sqlalchemy import Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProductModel(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
```

### Synchronous vs. Asynchronous SQLAlchemy in FastAPI

Both architectures are valid in production—the critical rule is **never mix them incorrectly**:

| Mode | Driver Examples | FastAPI Route Type | When to Prefer |
| :--- | :--- | :--- | :--- |
| **Synchronous SQLAlchemy 2.0** | `sqlite3`, `psycopg` (sync), `psycopg2`, `pymysql` | Plain `def` endpoints (runs on AnyIO worker thread pool) | Simpler debugging, straightforward transactional code, most CRUD services with moderate concurrency. |
| **Asynchronous SQLAlchemy 2.0** | `asyncpg` (PostgreSQL), `aiosqlite` (SQLite), `aiomysql` | `async def` endpoints (runs on event loop) | High-concurrency I/O-bound microservices, WebSockets/SSE interacting with DB, unified async stack. |

#### Synchronous Session Dependency (Used in Runnable Examples)

```python
from collections.abc import Iterator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

engine = create_engine("sqlite:///./app.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

#### Asynchronous Session Setup (`asyncpg` / `aiosqlite`)

> **Environment Note:** In this workspace `aiosqlite` and `asyncpg` are optional external drivers not pre-installed in the default offline environment (`pip install sqlalchemy[asyncio] aiosqlite asyncpg`). The pattern below shows exact production async usage:

```python
from collections.abc import AsyncIterator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# PostgreSQL production URL: "postgresql+asyncpg://user:pass@localhost:5432/mydb"
# Local SQLite async URL:    "sqlite+aiosqlite:///./app.db"
async_engine = create_async_engine(
    "postgresql+asyncpg://user:pass@localhost:5432/mydb",
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_async_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session
```

> **Why `expire_on_commit=False` matters:** By default, SQLAlchemy expires all ORM attributes after `commit()`. In async mode, accessing an expired attribute triggers an implicit lazy I/O load—which immediately raises `MissingGreenlet`! Setting `expire_on_commit=False` (and explicitly refreshing when needed) avoids this entire class of bugs.

---

## 2. Repository Pattern, Service Layer, and Atomic Transactions

Embedding raw SQLAlchemy queries and `db.commit()` directly inside FastAPI routes tightly couples HTTP transport concerns to persistence details and makes multi-step operations fragile.

A clean separation uses three cooperating layers:

```text
FastAPI Endpoint (HTTP layer: validation, status codes, error translation)
       │
       ▼
Service Layer (Business rules + Transaction boundary: commit / rollback)
       │
       ▼
Repository Layer (Encapsulated SQLAlchemy queries: add / flush / select)
```

### Golden Rule of Transaction Boundaries

- **Repositories call `session.flush()`—NOT `session.commit()`.** Calling `flush()` sends SQL to the database inside the active transaction so auto-generated primary keys (`id`) and constraint violations appear immediately without committing prematurely.
- **Services (or a Unit of Work) own `session.commit()` and `session.rollback()`.** If Step 1 (debit Account A) succeeds and Step 2 (credit Account B) fails, rolling back guarantees that **neither** change is persisted.

---

## 3. Relationships & Solving the N+1 Query Problem

Suppose you fetch `5` authors and serialize each author's `books` list into JSON. With SQLAlchemy's default `lazy="select"` strategy:

1. Query 1: `SELECT * FROM authors` (returns 5 rows)
2. Query 2: `SELECT * FROM books WHERE author_id = 1`
3. Query 3: `SELECT * FROM books WHERE author_id = 2`
4. ...
5. Query 6: `SELECT * FROM books WHERE author_id = 5`

For 500 authors, that single HTTP request executes **501 database round-trips**! Worse, in `AsyncSession`, implicit lazy loading fails outright with `MissingGreenlet`.

### Eager Loading Strategies in SQLAlchemy 2.0

| Option | SQL Generated | Best Used For |
| :--- | :--- | :--- |
| `selectinload(Author.books)` | 2 queries: `SELECT authors ...` followed by `SELECT books WHERE author_id IN (...)` | **One-to-Many / Many-to-Many collections** (avoids Cartesian row multiplication). |
| `joinedload(Book.author)` | 1 query using `LEFT OUTER JOIN` | **Many-to-One / One-to-One** parent lookups (note: call `.unique()` on results if joining collections). |
| `raiseload("*")` | Raises `InvalidRequestError` if any unrequested relationship is accessed | Catching accidental N+1 bugs during development and automated tests! |

```python
from sqlalchemy import select
from sqlalchemy.orm import selectinload

stmt = (
    select(AuthorModel)
    .options(selectinload(AuthorModel.books))
    .order_by(AuthorModel.id)
)
authors = list(db.scalars(stmt).all())
```

---

## 4. Schema Migrations with Alembic

Never rely on `Base.metadata.create_all(bind=engine)` in production: `create_all()` **cannot** alter existing tables, add columns, create indexes on existing tables, or safely roll back schema changes.

**Alembic** (already installed in this environment: `alembic 1.15.2`) is the official migration tool maintained by the SQLAlchemy team.

### Typical Alembic Workflow

1. **Initialize Alembic once in your project root:**
   ```powershell
   cmd /c py -3.12 -m alembic init migrations
   ```
   *(For async engines, use `alembic init -t async migrations`.)*

2. **Point `migrations/env.py` to your declarative `Base.metadata` and database URL:**
   ```python
   # Inside migrations/env.py
   from app.db.base import Base
   from app.models import product, account  # Ensure all models are imported!

   target_metadata = Base.metadata
   ```

3. **Auto-generate a migration whenever you edit an ORM model:**
   ```powershell
   cmd /c py -3.12 -m alembic revision --autogenerate -m "add_products_table"
   ```
   Always **review the generated Python file** in `migrations/versions/`—autogenerate detects new/removed tables and columns well, but you must verify renames, data backfills, and complex constraints manually.

4. **Apply migrations upward or revert downward:**
   ```powershell
   cmd /c py -3.12 -m alembic upgrade head
   cmd /c py -3.12 -m alembic downgrade -1
   cmd /c py -3.12 -m alembic current
   cmd /c py -3.12 -m alembic history --verbose
   ```

> **Production Tip:** Run `alembic upgrade head` as a dedicated deployment step (e.g., Kubernetes init container / CI release job), **never** inside FastAPI's `lifespan` startup across multiple concurrent Uvicorn workers, which causes migration lock races.

---

## 5. Runnable Examples

All examples use synchronous SQLAlchemy 2.0 on in-memory SQLite (`sqlite:///:memory:` with `StaticPool`) so they execute instantly offline with zero external database setup.

| # | File | What It Demonstrates | Run Command (Windows) |
| :--- | :--- | :--- | :--- |
| 001 | [`001_sqlalchemy2_models_and_crud_api.py`](./examples/001_sqlalchemy2_models_and_crud_api.py) | Typed SQLAlchemy 2.0 `DeclarativeBase` / `Mapped` model, `yield` `get_db()` dependency, full CRUD endpoints (`POST`, `GET`, `PATCH`, `DELETE`), unique SKU conflict handling. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/001_sqlalchemy2_models_and_crud_api.py` |
| 002 | [`002_repository_pattern_and_transactions.py`](./examples/002_repository_pattern_and_transactions.py) | `AccountRepository` + `TransferService` with explicit atomic commit/rollback; injects a mid-transaction crash and proves balances remain untouched. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/002_repository_pattern_and_transactions.py` |
| 003 | [`003_relationships_and_n_plus_1_prevention.py`](./examples/003_relationships_and_n_plus_1_prevention.py) | `Author -> Book` one-to-many relationship with a `before_cursor_execute` SQL counter proving lazy loading executes `6` queries (N+1) vs. `2` queries with `selectinload`. | `cmd /c py -3.12 094_FastAPI/008_Databases_SQLAlchemy_2_and_Migrations/examples/003_relationships_and_n_plus_1_prevention.py` |

### Expected Output & Limitations

- **Expected Output:** Each script runs full HTTP tests through `TestClient`, prints created entities / rollback balances / SQL query counts (`lazy=6` vs `eager=2`), and exits with code `0`.
- **Limitations:** SQLite does not support row-level `SELECT ... FOR UPDATE` pessimistic locking the way PostgreSQL does. In high-concurrency PostgreSQL ledgers (Example 002), add `.with_for_update()` ordered by `AccountModel.id` to prevent lost updates and deadlocks.

---

## 6. Common Mistakes & Pitfalls

1. **Using `async def` routes with synchronous SQLAlchemy `Session`:** Blocks the event loop on every database query! Match sync SQLAlchemy with `def` routes, or switch to `AsyncSession` + `asyncpg`/`aiosqlite` for `async def` routes.
2. **Committing inside Repository methods:** Breaks atomicity when a service invokes two repositories in one business operation. Use `flush()` in repositories and `commit()`/`rollback()` at the service boundary.
3. **Forgetting `StaticPool` with `sqlite:///:memory:`:** Without `StaticPool`, every new connection opens a separate empty in-memory database, leading to confusing `no such table` errors across threads.
4. **Ignoring N+1 queries during development:** Small seed datasets hide N+1 latency until production hits thousands of rows. Instrument SQL counts in tests or default to `lazy="raise"` on ORM relationships.
5. **Forgetting to import models in `alembic/env.py`:** Causes `alembic revision --autogenerate` to produce empty migrations because `Base.metadata` never registered those tables.
6. **Storing money as `float`:** Binary floating-point rounding corrupts financial totals (`0.1 + 0.2 != 0.3`). Always store monetary values as integer minor units (`price_cents: int`) or `NUMERIC` / `Decimal`.

---

## 7. Practice Exercises

1. **Optimistic Concurrency Control:** Add a `version: Mapped[int]` column to `ProductModel` in `001_sqlalchemy2_models_and_crud_api.py` and reject `PATCH` updates with HTTP `409 Conflict` if the client sends a stale version number.
2. **Deadlock-Safe Transfer Ordering:** Enhance `TransferService.transfer` in `002_repository_pattern_and_transactions.py` to fetch the two accounts in ascending `id` order (`min(from_id, to_id)` then `max(from_id, to_id)`) and add a `/ledger` endpoint returning all committed `LedgerEntryModel` rows, verifying that rolled-back transfers leave zero ledger entries.
3. **Enforce Zero Lazy Loads with `raiseload`:** Add a third endpoint `/authors/strict` to `003_relationships_and_n_plus_1_prevention.py` using `.options(raiseload("*"))` without `selectinload`, and verify that accessing `author.books` raises an error—then fix it by combining `selectinload(AuthorModel.books)` with `raiseload("*")`.

---

## References

- [SQLAlchemy 2.0 Unified Tutorial](https://docs.sqlalchemy.org/en/20/tutorial/)
- [SQLAlchemy 2.0 AsyncIO Documentation](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [SQLAlchemy Relationship Loading Techniques](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html)
- [Alembic Official Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
