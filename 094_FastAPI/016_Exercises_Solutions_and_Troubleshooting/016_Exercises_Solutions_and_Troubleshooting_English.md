# Chapter 016: Exercises, Model Solutions, and Troubleshooting Reference

[Persian](./016_Exercises_Solutions_and_Troubleshooting_Persian.md) | [Course Home](../README_English.md) | [Previous: Ch 015 - Capstone Project: Task Management API](../015_Capstone_Project_Task_Management_API/015_Capstone_Project_Task_Management_API_English.md)

---

## Overview

This final chapter consolidates the entire FastAPI course through:

1. **12 Progressive Exercises** spanning Beginner (1–4), Intermediate (5–8), and Senior/Production (9–12) engineering scenarios.
2. **Complete Model Solutions** for every single exercise, following Clean Architecture, Pydantic v2, and SQLAlchemy 2.0 best practices.
3. **A Runnable Verification App** (`examples/001_exercise_solutions_api.py`) implementing the core production patterns end-to-end.
4. **A Comprehensive FastAPI Troubleshooting Matrix** diagnosing the 15 most common errors developers encounter in development and production.

---

## Part 1: 12 Progressive Exercises

### Tier 1 — Beginner (Foundations, Validation & Dependency Injection)

1. **Typed Query Filtering & Path Constraints:** Create `GET /api/v1/products/{sku}` and `GET /api/v1/products` accepting validated `sku` (`^[A-Z]{3}-\d{4}$`), `min_price`, `max_price`, and `category`. Reject `min_price > max_price` with `422`.
2. **Pydantic v2 Cross-Field Validation:** Design a `BookingRequest` schema with `check_in: date`, `check_out: date`, and `guests: int` enforcing `check_out > check_in`, stay duration <= 30 days, and `1 <= guests <= 10`.
3. **Reusable Pagination Dependency:** Write a `PaginationParams` dependency class (`limit`, `offset`) injected via `Depends()` across multiple list routes so validation logic is never duplicated.
4. **Separate Create/Update/Response Schemas (Preventing Mass Assignment):** Define `UserCreate`, `UserUpdate`, and `UserPublic` schemas so clients cannot inject `is_admin=True` during registration and `password_hash` is never leaked in responses.

### Tier 2 — Intermediate (Errors, Persistence, Auth & Async)

5. **RFC 7807 Custom Problem Details Handler:** Implement a `ProblemError` exception and custom FastAPI exception handlers returning `application/problem+json` for both domain errors and `RequestValidationError`.
6. **Preventing SQLAlchemy N+1 Queries:** Given `Project` (one) -> `Task` (many), write a SQLAlchemy 2.0 query loading all projects and their tasks in exactly 2 queries (not `N + 1`).
7. **Constant-Time API Key Dependency:** Build a `verify_api_key` dependency checking `X-API-Key` using `hmac.compare_digest` (preventing timing side-channel attacks) and returning `401 Unauthorized` on failure.
8. **Async Fan-Out with Concurrency Limit:** Write an `async def` endpoint that fetches data from 5 upstream services concurrently using `asyncio.gather` while bounding concurrency via `asyncio.Semaphore(3)` and applying a per-call timeout.

### Tier 3 — Senior / Production Architecture

9. **Keyset (Cursor) Paginated Notes API:** Implement `POST /api/v1/notes` and `GET /api/v1/notes?limit=&cursor=` using opaque URL-safe base64 cursors and the `limit + 1` lookahead trick (no `COUNT(*)`).
10. **Idempotency-Key Payment Endpoint:** Protect `POST /api/v1/payments` with a required `Idempotency-Key` header:
    - First call executes and caches the response (`X-Idempotent-Replay: false`).
    - Repeat call with the same key and identical payload replays the original receipt (`X-Idempotent-Replay: true`).
    - Repeat call with the same key and a *different* payload fails with `409 Conflict`.
11. **Rate-Limited Webhook Receiver:** Combine constant-time secret verification (`X-Webhook-Secret`) with a sliding-window rate limiter returning `202 Accepted` normally and `429 Too Many Requests` + `Retry-After` when throttled.
12. **Deterministic `TestClient` Suite with `dependency_overrides`:** Write a clean `pytest` test verifying both success and upstream failure paths by overriding a service dependency and guaranteeing cleanup.

---

## Part 2: Complete Model Solutions

### Solution 1 — Typed Query Filtering & Path Constraints

```python
from decimal import Decimal
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query

app = FastAPI()


@app.get("/api/v1/products/{sku}")
def get_product(
    sku: Annotated[str, Path(pattern=r"^[A-Z]{3}-\d{4}$")],
) -> dict[str, str]:
    return {"sku": sku}


@app.get("/api/v1/products")
def search_products(
    min_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    max_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    category: Annotated[str | None, Query(min_length=2, max_length=40)] = None,
) -> dict[str, str | None]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=422,
            detail="min_price cannot be greater than max_price.",
        )
    return {
        "min_price": str(min_price) if min_price is not None else None,
        "max_price": str(max_price) if max_price is not None else None,
        "category": category,
    }
```

### Solution 2 — Pydantic v2 Cross-Field Validation

```python
from datetime import date
from pydantic import BaseModel, Field, model_validator


class BookingRequest(BaseModel):
    check_in: date
    check_out: date
    guests: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def validate_date_range(self) -> "BookingRequest":
        nights = (self.check_out - self.check_in).days
        if nights <= 0:
            raise ValueError("check_out must be strictly after check_in.")
        if nights > 30:
            raise ValueError("Bookings cannot exceed 30 nights.")
        return self
```

### Solution 3 — Reusable Pagination Dependency

```python
from typing import Annotated
from fastapi import Depends, FastAPI, Query

app = FastAPI()


class PaginationParams:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


@app.get("/api/v1/items")
def list_items(page: Annotated[PaginationParams, Depends()]) -> dict[str, int]:
    return {"limit": page.limit, "offset": page.offset}
```

### Solution 4 — Separate Create / Update / Public Schemas

```python
from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(pattern=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=72)


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=100)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
```

> Using `extra="forbid"` rejects unexpected privileged fields like `"is_admin": true` immediately with `422`.

### Solution 5 — RFC 7807 Problem Details Handler

Implemented and verified in [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py):

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ProblemError(Exception):
    def __init__(self, status_code: int, title: str, detail: str, error_type: str) -> None:
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type


def register_problem_handler(app: FastAPI) -> None:
    @app.exception_handler(ProblemError)
    async def handle_problem(request: Request, exc: ProblemError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            media_type="application/problem+json",
            content={
                "type": exc.error_type,
                "title": exc.title,
                "status": exc.status_code,
                "detail": exc.detail,
                "instance": str(request.url.path),
            },
        )
```

### Solution 6 — Eliminating SQLAlchemy 2.0 N+1 Queries

```python
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload


def list_projects_with_tasks(db: Session, owner_id: int) -> list:
    stmt = (
        select(Project)
        .where(Project.owner_id == owner_id)
        .options(selectinload(Project.tasks))
        .order_by(Project.id.asc())
    )
    return list(db.scalars(stmt).all())
```

> `selectinload(Project.tasks)` emits 1 query for projects + 1 `WHERE project_id IN (...)` query for all tasks—regardless of whether the user has 5 or 500 projects.

### Solution 7 — Constant-Time API Key Dependency

```python
import hmac
from fastapi import Header, HTTPException, status

EXPECTED_API_KEY = "sk_live_replace_with_env_secret"


def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if x_api_key is None or not hmac.compare_digest(x_api_key, EXPECTED_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )
    return x_api_key
```

### Solution 8 — Bounded Async Fan-Out with Timeouts

```python
import asyncio
from typing import Any


async def fetch_with_guard(
    sem: asyncio.Semaphore,
    service_name: str,
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    async with sem:
        try:
            async with asyncio.timeout(timeout_seconds):
                await asyncio.sleep(0.05)  # Replace with httpx.AsyncClient call
                return {"service": service_name, "ok": True}
        except TimeoutError:
            return {"service": service_name, "ok": False, "error": "timeout"}


async def aggregate_services(services: list[str]) -> list[dict[str, Any]]:
    sem = asyncio.Semaphore(3)
    return await asyncio.gather(*(fetch_with_guard(sem, name) for name in services))
```

### Solutions 9, 10, and 11 — Notes Cursor Pagination, Idempotency-Key Payments & Rate-Limited Webhooks

All three senior solutions are fully implemented and verified with automated assertions in [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py):

- **Solution 9 (Notes Cursor API):** Encodes `{"last_id": N}` with `base64.urlsafe_b64encode`, slices `limit + 1` rows to compute `has_more`, and raises RFC 7807 `400` on malformed cursors.
- **Solution 10 (Idempotency-Key):** Hashes the canonical JSON payload (`sha256`), caches `(fingerprint, response_dict)` per `Idempotency-Key`, replays exact receipts with `X-Idempotent-Replay: true`, and rejects payload mismatches with RFC 7807 `409 Conflict`. (In multi-worker production systems, store idempotency records in PostgreSQL with a `UNIQUE(idempotency_key)` constraint or Redis with `SET NX` + lock state.)
- **Solution 11 (Webhook Receiver):** Verifies `X-Webhook-Secret` via `hmac.compare_digest` and applies a `SlidingWindowLimiter` returning `202 Accepted` or `429 Too Many Requests` + `Retry-After`.

### Solution 12 — Deterministic `TestClient` Suite with `dependency_overrides`

```python
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def isolated_client():
    fake_service = FakeExternalService()
    app.dependency_overrides[get_external_service] = lambda: fake_service
    try:
        with TestClient(app) as client:
            yield client, fake_service
    finally:
        app.dependency_overrides.clear()
```

---

## Part 3: Runnable Reference Solutions Verification

Run the consolidated solutions API from the repository root (`c:\Users\Edris\MyProjects\Software_Engineer`):

- **File:** [`examples/001_exercise_solutions_api.py`](./examples/001_exercise_solutions_api.py)
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\016_Exercises_Solutions_and_Troubleshooting\examples\001_exercise_solutions_api.py
  ```
- **Expected Output:**
  ```text
  [PASS] 001_exercise_solutions_api verified notes cursor, idempotency, webhooks, and RFC 7807.
  ```
- **Limitations:** Uses in-memory dictionaries/lists for notes, idempotency keys, and rate-limit windows so the script runs with zero external services. Replace with PostgreSQL/Redis in clustered production deployments.

---

## Part 4: Comprehensive FastAPI Troubleshooting Matrix

| # | Symptom / Error | Root Cause | Verified Fix |
| :--- | :--- | :--- | :--- |
| 1 | `422 Unprocessable Entity` on valid-looking JSON | Field type mismatch, missing required header/query, or `extra="forbid"` rejecting an extra key | Inspect the `loc` and `type` fields in the `422` response body; verify client sends `Content-Type: application/json` |
| 2 | `fastapi.exceptions.ResponseValidationError` (`500`) | Returned dict/ORM model does not match `response_model` or `ConfigDict(from_attributes=True)` is missing | Add `model_config = ConfigDict(from_attributes=True)` on Pydantic v2 output schemas and ensure all required fields exist |
| 3 | `RuntimeError: Form data requires "python-multipart" to be installed` | Endpoint uses `Form(...)`, `File(...)`, `UploadFile`, or `OAuth2PasswordRequestForm` without `python-multipart` | Install `python-multipart` (`pip install python-multipart`) or use JSON / raw `request.stream()` |
| 4 | `AttributeError: 'State' object has no attribute '...'` in tests | `TestClient(app)` was instantiated without a `with` block, skipping `lifespan` startup | Use `with TestClient(app) as client:` (or enter `async with lifespan(app):` for `httpx.ASGITransport`) |
| 5 | Tests pass individually but fail when run together | `app.dependency_overrides` or shared DB state leaked between tests | Clear `app.dependency_overrides.clear()` in `finally` and use `create_app(database_url=...)` with `tmp_path` |
| 6 | API stalls / timeouts under moderate concurrency | Blocking sync call (`requests.get`, `time.sleep`, sync DB) executed inside `async def` route | Switch to async I/O (`httpx.AsyncClient`) or change `async def` to `def` so FastAPI offloads to the threadpool |
| 7 | `sqlalchemy.exc.ProgrammingError` / `sqlite3.ProgrammingError: SQLite objects created in a thread...` | SQLite connection shared across AnyIO worker threads | Pass `connect_args={"check_same_thread": False}` (and `poolclass=StaticPool` for `:memory:` DBs) |
| 8 | `sqlalchemy.orm.exc.DetachedInstanceError` | Accessing lazy-loaded ORM relationships after `Session` closed (e.g., in `BackgroundTasks` or after serialization) | Eager-load via `selectinload()`, set `expire_on_commit=False`, and pass plain IDs (not ORM objects) to `BackgroundTasks` |
| 9 | `sqlalchemy.exc.MissingGreenlet` | Triggering lazy attribute load on an async SQLAlchemy ORM model | Always eager-load relationships with `selectinload()` / `joinedload()` inside async queries |
| 10 | Browser reports CORS error even though `CORSMiddleware` is added | `allow_credentials=True` combined with `allow_origins=["*"]` (forbidden by browsers), or unhandled `500` bypassed middleware | Explicitly list allowed origins (`["https://app.example.com"]`) and register `CORSMiddleware` as the outermost middleware |
| 11 | `401 Unauthorized` on valid JWT after moving to production | Different workers generated random `JWT_SECRET_KEY` values at startup, or clock skew / wrong `algorithms=[...]` | Inject one shared secret via env var across all workers and always pass `algorithms=["HS256"]` explicitly |
| 12 | `307 Temporary Redirect` drops `Authorization` header | Request sent to `/api/v1/projects/` when route is `/api/v1/projects` (trailing slash mismatch) | Keep route paths consistent (no trailing slash on collection prefixes) and call exact canonical URLs |
| 13 | SSE / streaming response hangs until completion behind Nginx | Nginx proxy buffering holds small chunks until its 4–8 KB buffer fills | Set `proxy_buffering off;` in Nginx and send `X-Accel-Buffering: no` header from FastAPI |
| 14 | `404` matches wrong route (`/users/me` hits `/users/{user_id}` -> `422`) | Dynamic path route was registered *before* the static route | Always declare static paths (`/users/me`) *before* parameterized paths (`/users/{user_id}`) |
| 15 | Rate limiter sees every user as `127.0.0.1` in production | Uvicorn missing `--proxy-headers` or Nginx not forwarding `X-Forwarded-For` | Enable `--proxy-headers --forwarded-allow-ips="<proxy-cidr>"` on Uvicorn and configure `X-Forwarded-For` in Nginx |

---

[Back to Course Home](../README_English.md)
