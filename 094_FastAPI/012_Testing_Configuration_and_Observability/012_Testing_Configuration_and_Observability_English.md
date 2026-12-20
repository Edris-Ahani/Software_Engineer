# Chapter 012: Testing, Configuration, and Observability

[Persian](./012_Testing_Configuration_and_Observability_Persian.md) | [Course Home](../README_English.md) | [Previous: Ch 011 - WebSockets, SSE & Streaming](../011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_English.md) | [Next: Ch 013 - Files, Uploads, Forms & Templates](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_English.md)

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Write fast, isolated, and deterministic automated tests for FastAPI applications using Starlette's `TestClient` and `pytest`.
2. Replace external services, databases, and authentication providers safely using `app.dependency_overrides` without leaking state between tests.
3. Test `async def` routes, lifespan hooks, and concurrent request flows using `httpx.AsyncClient` with `httpx.ASGITransport`.
4. Design 12-Factor, type-safe application configuration loaded from environment variables (both with pure `pydantic.BaseModel` and `pydantic-settings`).
5. Implement Kubernetes-compatible liveness and readiness probes, structured JSON logging, and low-cardinality Prometheus metrics (`/metrics`).

---

## 1. The Testing Strategy for FastAPI Services

FastAPI applications benefit dramatically from a layered testing strategy because business logic, validation schemas, and dependency wiring are cleanly separated:

| Layer | Tools | Speed | What It Verifies |
| :--- | :--- | :--- | :--- |
| **Unit tests** | `pytest`, pure Python | Milliseconds | Domain rules, Pydantic validators, password hashing, token parsing, pure helpers |
| **API / Integration tests (In-Process ASGI)** | `TestClient` or `httpx.AsyncClient` + `ASGITransport` | Fast (no TCP sockets) | Routing, status codes, dependency injection, serialization, DB queries, auth headers |
| **End-to-End (E2E) tests** | Real Uvicorn process + real DB/broker | Slower | Network boundaries, reverse proxies, CORS, TLS, container startup |

### 1.1 `TestClient` and Lifespan Execution

`fastapi.testclient.TestClient` wraps `httpx.Client` and executes your ASGI app **in-process**—no port binding, no background Uvicorn process, and no network flakiness.

> **Critical Detail:** Always instantiate `TestClient` as a context manager (`with TestClient(app) as client:`) whenever your app defines a `lifespan` handler. Calling `client = TestClient(app)` without `with` skips startup and shutdown events!

```python
from fastapi.testclient import TestClient


def test_health_check(app) -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"
```

### 1.2 Replacing Dependencies with `app.dependency_overrides`

Never call live payment gateways, email APIs, or production databases in automated tests. Because FastAPI resolves every `Depends(provider)` through a central dictionary (`app.dependency_overrides`), you can swap any dependency for a deterministic fake or test database session:

```python
app.dependency_overrides[get_payment_gateway] = lambda: FakePaymentGateway()
try:
    with TestClient(app) as client:
        response = client.post("/api/v1/charges", json=...)
        assert response.status_code == 201
finally:
    app.dependency_overrides.clear()
```

#### Why `try / finally` (or a `pytest` `yield` Fixture) Is Mandatory

`app.dependency_overrides` is a **global mutable dictionary on the `FastAPI` instance**. If one test overrides `get_current_user` or `get_db` and raises an assertion error before clearing the dictionary, every subsequent test inherits that stale override and produces false positives or cryptic failures.

In `pytest`, wrap overrides inside a `yield` fixture:

```python
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    fake_gateway = FakePaymentGateway()
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
```

Better yet, combine `dependency_overrides` with the **Application Factory Pattern** (`def create_app(settings=...) -> FastAPI`), which creates a fresh `FastAPI` instance per test module or function—completely eliminating cross-test state pollution.

### 1.3 Testing Async Endpoints with `httpx.AsyncClient` and `ASGITransport`

`TestClient` runs an internal AnyIO portal on a worker thread. While convenient for synchronous test suites, true asynchronous tests—especially those testing `asyncio.Lock`, concurrent requests (`asyncio.gather`), async database pools, or streaming responses—should use `httpx.AsyncClient` paired with `httpx.ASGITransport`:

```python
import asyncio
import httpx


async def verify_concurrent_requests(app) -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        results = await asyncio.gather(
            client.post("/api/v1/jobs", json={"name": "job-a"}),
            client.post("/api/v1/jobs", json={"name": "job-b"}),
        )
        assert all(r.status_code == 201 for r in results)
```

> **Important Note on `ASGITransport` and Lifespan:** Unlike `TestClient`, `httpx.ASGITransport(app=app)` does **not** automatically trigger FastAPI's `lifespan` startup/shutdown events. Either enter your `async with lifespan(app):` context manually (as shown in Example 002) or use a helper library such as `asgi-lifespan` (`LifespanManager`) in `pytest` with `pytest-anyio` / `pytest-asyncio`.

---

## 2. 12-Factor Configuration Management

The Twelve-Factor App methodology states: **store configuration in the environment**, never hardcoded inside source code or committed to Git.

### 2.1 Typed Configuration with `pydantic.BaseModel` vs. `pydantic-settings`

In production projects with full dependencies installed, the standard library companion is `pydantic-settings`:

```python
# Requires: pip install pydantic-settings
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "inventory-api"
    environment: str = Field(default="development", pattern=r"^(development|staging|production)$")
    database_url: str
    jwt_secret_key: str = Field(min_length=32)


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

When minimizing external dependencies—or in environments where `pydantic-settings` is not installed—you achieve the exact same **fail-fast startup validation** using pure `pydantic.BaseModel` + `os.environ` (and optionally `python-dotenv`'s `load_dotenv()`):

```python
import os
from typing import Mapping
from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    app_name: str = Field(default="inventory-api", min_length=1)
    environment: str = Field(default="development", pattern=r"^(development|staging|production)$")
    max_page_size: int = Field(default=100, ge=1, le=1000)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppSettings":
        source = os.environ if env is None else env
        return cls(
            app_name=source.get("APP_NAME", "inventory-api"),
            environment=source.get("APP_ENV", "development"),
            max_page_size=int(source.get("APP_MAX_PAGE_SIZE", "100")),
        )
```

### 2.2 Configuration Best Practices

1. **Fail fast at startup:** Validate every required variable before accepting the first request. Discovering a missing `DATABASE_URL` three hours after deployment is an operational outage.
2. **Never commit `.env` files with real secrets:** Commit `.env.example` containing placeholder values and add `.env` to `.gitignore`.
3. **Inject settings via `Depends(get_settings)` or `create_app(settings)`:** Avoid reading `os.environ[...]` directly inside route handlers so tests can override configuration cleanly.
4. **Never log secrets:** Mask tokens, passwords, and database credentials before emitting logs or returning diagnostic payloads.

---

## 3. Production Observability: Probes, Structured Logs, and Metrics

Observability answers three operational questions when something goes wrong in production:

1. **Is the service alive and able to serve traffic?** -> **Health Probes**
2. **How fast and how reliably is it behaving right now?** -> **Metrics**
3. **What exact sequence of events happened for one failing request?** -> **Structured Logs & Traces**

### 3.1 Liveness vs. Readiness Probes

Orchestrators like Kubernetes, ECS, and Nomad query two distinct health endpoints:

| Probe | Typical Path | Purpose | Should It Query the Database? | Failure Consequence |
| :--- | :--- | :--- | :--- | :--- |
| **Liveness** | `/health/live` | Confirms the Python process and event loop are not deadlocked | **No!** (Otherwise a temporary DB blip restarts all pods in a thundering herd) | Container is killed and restarted |
| **Readiness** | `/health/ready` | Confirms the instance can actually serve requests right now | **Yes** (fast lightweight check with short timeout, e.g., `SELECT 1`) | Instance is removed from the load balancer until healthy (`503 Service Unavailable`) |

### 3.2 Structured JSON Access Logging

Human-readable text logs (`GET /items/42 200 14ms`) are brittle to parse in log aggregators (ELK, Datadog, Grafana Loki, CloudWatch). Emit **one JSON object per line** containing consistent fields:

- `timestamp` (UTC ISO-8601)
- `level` (`INFO`, `WARNING`, `ERROR`)
- `service` and `environment`
- `request_id` (correlation ID propagated across services)
- `method`, `path` (route template), `status_code`, `duration_ms`

### 3.3 Prometheus Metrics and the High-Cardinality Trap

Prometheus scrapes `/metrics` in plain text exposition format (`text/plain; version=0.0.4`). Track the **RED** golden signals for every HTTP service:

- **Rate:** `http_requests_total{method, path, status}`
- **Errors:** Derived from `status=~"5.."` / total requests
- **Duration:** `http_request_duration_seconds_bucket` / `_sum` / `_count`

> **Critical Production Trap — High-Cardinality Labels:**
> Never put `request.url.path` directly into a Prometheus label! If your API has `/api/v1/items/1`, `/api/v1/items/2`, ..., `/api/v1/items/9000000`, Prometheus creates millions of time series and exhausts memory.
> Instead, extract the matched FastAPI route template from `request.scope.get("route")`:
>
> ```python
> route = request.scope.get("route")
> route_path = getattr(route, "path", request.url.path)  # "/api/v1/items/{item_id}"
> ```

For full production setups, use `prometheus-client` or `prometheus-fastapi-instrumentator` for histograms and multiprocess mode, and pair it with **OpenTelemetry** (`opentelemetry-instrumentation-fastapi`) for distributed tracing across microservices.

---

## 4. Runnable Examples

All examples in this chapter are self-contained and run directly with Python 3.12 from the repository root (`c:\Users\Edris\MyProjects\Software_Engineer`).

### Example 001: `TestClient` and `app.dependency_overrides`

- **File:** [`examples/001_testclient_and_dependency_overrides.py`](./examples/001_testclient_and_dependency_overrides.py)
- **Purpose:** Shows how to define a `PaymentGateway` protocol, inject it with `Depends`, override it in tests with `FakePaymentGateway` for both success (`201`) and upstream failure (`502`) scenarios, validate `422` schema rejections, and guarantee cleanup via `try / finally`.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\001_testclient_and_dependency_overrides.py
  ```
- **Expected Output:**
  ```text
  [PASS] 001_testclient_and_dependency_overrides verified all assertions.
  ```
- **Limitations:** Uses an in-memory fake rather than a real HTTP mock server (such as `respx`), which is ideal for service-layer unit/API tests.

### Example 002: Async Testing with `httpx.AsyncClient` and `ASGITransport`

- **File:** [`examples/002_async_httpx_testing.py`](./examples/002_async_httpx_testing.py)
- **Purpose:** Demonstrates testing an asynchronous FastAPI app with `lifespan` state and `asyncio.Lock` by dispatching concurrent requests through `asyncio.gather` and `httpx.ASGITransport(app=app)`.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\002_async_httpx_testing.py
  ```
- **Expected Output:**
  ```text
  [PASS] 002_async_httpx_testing verified concurrent ASGI requests.
  ```
- **Limitations:** Manually enters `async with lifespan(app):` because `httpx.ASGITransport` does not run ASGI lifespan events automatically.

### Example 003: Typed Configuration, Health Probes, Structured Logs, and Prometheus Metrics

- **File:** [`examples/003_settings_health_probes_and_metrics.py`](./examples/003_settings_health_probes_and_metrics.py)
- **Purpose:** Builds an observable FastAPI app factory with environment-driven `AppSettings`, `/health/live`, `/health/ready` (toggling between `200` and `503`), structured JSON access logs, and a `/metrics` Prometheus exposition endpoint using low-cardinality route templates.
- **Run Command:**
  ```powershell
  cmd /c py -3.12 094_FastAPI\012_Testing_Configuration_and_Observability\examples\003_settings_health_probes_and_metrics.py
  ```
- **Expected Output:**
  ```text
  [PASS] 003_settings_health_probes_and_metrics verified probes, logs, and Prometheus metrics.
  ```
- **Limitations:** Stores metrics in single-process memory. In multi-worker Gunicorn/Uvicorn deployments, use `prometheus_client` multiprocess mode or push/aggregate via an OpenTelemetry collector.

---

## 5. Common Mistakes and Pitfalls

1. **Forgetting `with TestClient(app) as client:`:** Skipping the context manager prevents `lifespan` startup code from executing, leaving `app.state` attributes missing (`AttributeError`).
2. **Leaking `app.dependency_overrides` between tests:** Always clear overrides in a `finally` block or `pytest` fixture teardown.
3. **Querying the database inside `/health/live`:** Causes cascading pod restarts during brief database failovers. Keep database checks exclusively in `/health/ready`.
4. **Recording raw request paths as Prometheus labels:** Causes unbounded cardinality growth and Prometheus OOM crashes. Always use the parameterized route template (`route.path`).
5. **Caching settings globally and mutating `os.environ` in tests without clearing `@lru_cache`:** Remember to call `get_settings.cache_clear()` or pass an explicit `AppSettings` object into `create_app(settings)`.
6. **Using `@app.middleware("http")` blindly on streaming responses:** `BaseHTTPMiddleware` can buffer streaming bodies in older setups; for production latency-sensitive instrumentation, prefer pure ASGI middleware (covered in Chapters 008, 014, and 015).

---

## 6. Practice Exercises

1. **Database Rollback Fixture:** Write a `pytest` fixture that opens a SQLAlchemy transaction before each test, overrides `get_db`, and rolls back the transaction in teardown so every test sees a pristine database without recreating tables.
2. **Dependency Override for Authentication:** Add an `X-API-Key` dependency to Example 001 and write tests covering missing key (`401`), wrong key (`403`), and overridden test user (`201`).
3. **Latency Histogram Buckets:** Extend `MetricsRegistry` in Example 003 to emit Prometheus histogram buckets (`le="0.01"`, `le="0.05"`, `le="0.25"`, `le="+Inf"`) so p95 and p99 latencies can be computed with `histogram_quantile()`.
4. **Readiness Timeout Guard:** Modify `/health/ready` to run an async database check wrapped in `asyncio.wait_for(..., timeout=1.0)` so a hung database returns `503` promptly instead of hanging the probe.

---

[Next Chapter: 013 - Files, Uploads, Forms, and Templates ->](../013_Files_Uploads_Forms_and_Templates/013_Files_Uploads_Forms_and_Templates_English.md)
