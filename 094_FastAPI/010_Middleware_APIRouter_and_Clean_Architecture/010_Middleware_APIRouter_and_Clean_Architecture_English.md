[Persian](./010_Middleware_APIRouter_and_Clean_Architecture_Persian.md) | [Topic Index](../README_English.md) | [Previous: Ch 009 - Authentication, Authorization, and Security](../009_Authentication_Authorization_and_Security/009_Authentication_Authorization_and_Security_English.md) | [Next: Ch 011 - WebSockets, SSE, and Streaming](../011_WebSockets_SSE_and_Streaming/011_WebSockets_SSE_and_Streaming_English.md)

# Chapter 010: Middleware, Modular `APIRouter`, and Clean Architecture

A single `main.py` works wonderfully for a prototype, but production APIs grow quickly into dozens of endpoints, multiple versions, cross-cutting observability concerns, and evolving business rules. Mastering **modular `APIRouter` composition**, **pure ASGI middleware**, and **layered Clean Architecture** ensures your codebase stays testable, maintainable, and decoupled from framework and database lock-in.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Organize large FastAPI applications into modular `APIRouter` units with shared prefixes, OpenAPI tags, router-level dependencies, and clean `/api/v1` → `/api/v2` versioning.
2. Write high-performance **pure ASGI middleware** (`__call__(scope, receive, send)`) and explain why it outperforms `BaseHTTPMiddleware` (`@app.middleware("http")`).
3. Propagate per-request correlation IDs (`X-Request-ID`) cleanly across async tasks using `contextvars.ContextVar` without passing `Request` objects into domain services.
4. Structure a FastAPI application using Clean Architecture (Domain Entities, Repository `Protocol` ports, Services, Infrastructure Adapters, and HTTP Routers) with SOLID Dependency Inversion.
5. Understand middleware execution order (the LIFO "onion" model) and swap dependencies cleanly in tests with `app.dependency_overrides`.

---

## 1. Modular `APIRouter` Composition & API Versioning

`APIRouter` behaves like a mini FastAPI application that groups cohesive endpoints together. You can attach:

- `prefix="/items"` — prepended automatically to every route in the router.
- `tags=["Items v2"]` — groups routes cleanly inside Swagger UI (`/docs`) and ReDoc (`/redoc`).
- `dependencies=[Depends(...)]` — runs shared guards (API keys, tenant validation, rate limits, deprecation headers) before every route in that router without repeating parameters in every function signature.

### Versioning Strategy: URL Path Prefix (`/api/v1` vs `/api/v2`)

```python
app = FastAPI(title="Catalog Service")
app.include_router(router_v1, prefix="/api/v1")
app.include_router(router_v2, prefix="/api/v2")
```

- **When to bump a major version (`v1` → `v2`):** Only for **breaking changes** (removing fields, renaming keys, changing types such as `float` dollars to structured `MoneyV2` cents). Adding optional fields is backward-compatible and does not require a new version.
- **Signaling Deprecation:** Attach standard HTTP `Deprecation: true` and `Sunset: <date>` headers via a router-level dependency on `v1` so API consumers can migrate proactively.

---

## 2. Pure ASGI Middleware vs. `BaseHTTPMiddleware`

FastAPI exposes `@app.middleware("http")` (which wraps Starlette's `BaseHTTPMiddleware`). While convenient for quick demos, **`BaseHTTPMiddleware` has well-documented production caveats**:

| Dimension | `BaseHTTPMiddleware` (`@app.middleware("http")`) | Pure ASGI Middleware (`__call__(scope, receive, send)`) |
| :--- | :--- | :--- |
| Streaming / SSE / Large Files | Spawns an internal AnyIO task group & memory stream; can add latency or break streaming backpressure | Zero buffering; passes every `http.response.body` chunk directly through |
| WebSockets | Only intercepts HTTP (ignores WebSockets implicitly) | Full control over `scope["type"]` (`http`, `websocket`, `lifespan`) |
| `ContextVar` & Exceptions | Historically tricky with `ContextVar` propagation across internal task groups | Runs in the exact same task context; `ContextVar.set()` / `reset()` works deterministically |
| Performance Overhead | Noticeable per-request allocation overhead | Minimal—matches Starlette's built-in core middlewares (`CORSMiddleware`, `GZipMiddleware`) |

### Anatomy of Pure ASGI Middleware

```python
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class TimingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Powered-By"] = "FastAPI-ASGI"
            await send(message)

        await self.app(scope, receive, send_wrapper)
```

### Middleware Execution Order (LIFO "Onion" Model)

Remember that `app.add_middleware(...)` wraps the application from the **inside out**. The **last** middleware added runs **first** on the inbound request and **last** on the outbound response:

```python
app.add_middleware(InnerMiddleware)   # Runs 2nd on request, 1st on response
app.add_middleware(OuterMiddleware)   # Runs 1st on request, 2nd on response
```

```text
Request  ──▶ OuterMiddleware ──▶ InnerMiddleware ──▶ FastAPI Route
Response ◀── OuterMiddleware ◀── InnerMiddleware ◀── FastAPI Route
```

> **Practical Implication:** Add `CORSMiddleware` and `RequestContextMiddleware` **last** (outermost) so that even error responses (`401`, `422`, `500`) generated by inner layers still receive CORS and `X-Request-ID` headers!

---

## 3. Clean Architecture & Project Layout

Clean Architecture enforces one foundational rule: **dependencies point inward toward pure business logic**. Your core domain entities and services should never import `fastapi`, `starlette`, or `sqlalchemy` directly.

```text
┌──────────────────────────────────────────────────────────┐
│ Interface / HTTP Layer (FastAPI APIRouters, Pydantic DTOs)│
│  └── translates HTTP <-> Service & DomainErrors -> HTTP  │
├──────────────────────────────────────────────────────────┤
│ Infrastructure Layer (SQLAlchemy Repos, Redis, HTTP APIs) │
│  └── implements Port Protocols                           │
├──────────────────────────────────────────────────────────┤
│ Application / Service Layer (Use Cases, Orchestration)    │
│  └── depends ONLY on Domain + Repository Protocols       │
├──────────────────────────────────────────────────────────┤
│ Domain Layer (Pure Dataclasses, Invariants, Exceptions)   │
│  └── ZERO framework or database imports                  │
└──────────────────────────────────────────────────────────┘
```

### Recommended Production Directory Structure

```text
my_fastapi_service/
├── app/
│   ├── main.py                  # App factory, lifespan, middleware, router mounting
│   ├── core/
│   │   ├── config.py            # Environment settings
│   │   ├── logging.py           # Structured JSON logger reading REQUEST_ID_CTX
│   │   └── middleware.py        # Pure ASGI middlewares (RequestID, SecurityHeaders)
│   ├── domain/
│   │   └── tasks/
│   │       ├── entities.py      # Pure dataclasses / value objects
│   │       ├── exceptions.py    # Domain-specific exceptions
│   │       └── ports.py         # typing.Protocol repository interfaces
│   ├── services/
│   │   └── task_service.py      # Business rules & transaction coordination
│   ├── infrastructure/
│   │   └── db/
│   │       ├── session.py       # SQLAlchemy engine & sessionmaker
│   │       └── task_repo.py     # Concrete SQLAlchemy implementation of TaskRepository
│   └── api/
│       └── v1/
│           ├── schemas.py       # Pydantic request/response DTOs
│           ├── deps.py          # FastAPI Depends() wiring
│           └── routes_tasks.py  # Thin APIRouter handlers
└── tests/
    ├── unit/                    # Tests TaskService with fake in-memory repo (no DB!)
    └── integration/             # Tests HTTP routes via TestClient + dependency_overrides
```

---

## 4. Runnable Examples

| # | File | What It Demonstrates | Run Command (Windows) |
| :--- | :--- | :--- | :--- |
| 001 | [`001_api_routers_and_versioning.py`](./examples/001_api_routers_and_versioning.py) | Modular `APIRouter` for `/api/v1/items` (with `Deprecation`/`Sunset` headers) and `/api/v2/items`, shared tags, prefixes, and router-level `dependencies`. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/001_api_routers_and_versioning.py` |
| 002 | [`002_pure_asgi_middleware_and_request_id.py`](./examples/002_pure_asgi_middleware_and_request_id.py) | Pure ASGI middleware injecting `X-Request-ID` (propagated or generated) via `ContextVar` and `X-Process-Time-Ms` without buffering responses. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/002_pure_asgi_middleware_and_request_id.py` |
| 003 | [`003_layered_clean_architecture_app.py`](./examples/003_layered_clean_architecture_app.py) | Complete in-file Domain / Repository `Protocol` / `TaskService` / `InMemoryTaskRepository` / FastAPI `APIRouter` separation verified with `app.dependency_overrides`. | `cmd /c py -3.12 094_FastAPI/010_Middleware_APIRouter_and_Clean_Architecture/examples/003_layered_clean_architecture_app.py` |

### Expected Output & Limitations

- **Expected Output:** Each script prints verified route responses and injected headers (`X-Request-ID`, `X-Process-Time-Ms`, `Deprecation`), confirms `ContextVar` cleanup and DI override isolation, and exits with code `0`.
- **Limitations:** Example 003 places all five architectural layers in a single runnable script for convenience; in real projects split them across separate packages (`domain/`, `services/`, `infrastructure/`, `api/`) so static import linters can enforce dependency direction.

---

## 5. Common Mistakes & Pitfalls

1. **Raising `HTTPException` inside Domain Services:** Couples business logic to HTTP status codes, making services awkward to reuse in CLI tools, WebSockets, or background workers. Raise semantic domain exceptions (`TaskNotFoundError`) and map them to HTTP errors in the API layer or via `@app.exception_handler`.
2. **Using `BaseHTTPMiddleware` on streaming/SSE endpoints:** Can buffer chunks unexpectedly or stall client disconnects. Write pure ASGI middleware instead.
3. **Forgetting `ContextVar.reset(token)` in `finally`:** Leaks request metadata into subsequent operations if the context is reused. Always pair `token = ctx.set(...)` with `try ... finally: ctx.reset(token)`.
4. **Adding `CORSMiddleware` before authentication/error middlewares:** If an outer middleware short-circuits with an error response, the inner `CORSMiddleware` never runs and browsers hide the response behind a CORS error. Keep `CORSMiddleware` outermost.
5. **Passing FastAPI `Request` or `Session` everywhere:** Keep domain entities pure; pass only explicit primitives/entities and repository ports into services.
6. **Over-engineering tiny CRUD utilities:** Clean Architecture shines in services with real domain rules and multiple storage/delivery adapters. Don't create five boilerplate files for a 20-line health-check microservice.

---

## 6. Practice Exercises

1. **Global Domain Exception Handler:** Refactor `003_layered_clean_architecture_app.py` to remove the `try / except` blocks inside `create_task_endpoint` and `complete_task_endpoint`, replacing them with `@app.exception_handler(DuplicateTaskTitleError)` (`409`) and `@app.exception_handler(TaskNotFoundError)` (`404`).
2. **Response Size Pure ASGI Middleware:** Extend `002_pure_asgi_middleware_and_request_id.py` with a second pure ASGI middleware that counts total bytes sent across all `http.response.body` messages and records `(request_id, path, status_code, bytes_sent)` into an in-memory access log list without buffering the body.
3. **Repository Adapter Swap:** Write a second repository class `SQLiteTaskRepository` conforming to the `TaskRepository` `Protocol` in `003_layered_clean_architecture_app.py`, wire it into `get_task_repository`, and prove that `TaskService` and `tasks_router` need **zero** line changes.

---

## References

- [FastAPI Bigger Applications — Multiple Files (`APIRouter`)](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Starlette Pure ASGI Middleware Guide](https://www.starlette.io/middleware/#pure-asgi-middleware)
- [Python `contextvars` Official Documentation](https://docs.python.org/3/library/contextvars.html)
- [Python `typing.Protocol` (PEP 544)](https://peps.python.org/pep-0544/)
