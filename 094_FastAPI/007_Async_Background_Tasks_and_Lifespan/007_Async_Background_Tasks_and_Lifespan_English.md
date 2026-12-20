[Persian](./007_Async_Background_Tasks_and_Lifespan_Persian.md) | [Topic Index](../README_English.md) | [Previous: Ch 006 - Dependency Injection Deep Dive](../006_Dependency_Injection_Deep_Dive/006_Dependency_Injection_Deep_Dive_English.md) | [Next: Ch 008 - Databases, SQLAlchemy 2, and Migrations](../008_Databases_SQLAlchemy_2_and_Migrations/008_Databases_SQLAlchemy_2_and_Migrations_English.md)

# Chapter 007: Async Concurrency, Background Tasks, and Application Lifespan

FastAPI is built on top of Starlette and AnyIO, making asynchronous execution one of its defining strengths. However, writing `async def` blindly can actually make an API **slower** than standard synchronous Python if you accidentally block the event loop. Similarly, understanding how post-response work (`BackgroundTasks`) differs from distributed task queues (Celery/ARQ/Dramatiq), and how ASGI `lifespan` manages shared resources across startup and shutdown, separates toy prototypes from resilient production services.

---

## Learning Objectives

By the end of this chapter, you will be able to:

1. Explain how FastAPI dispatches `async def` vs. `def` path operations and dependencies across the asyncio event loop and AnyIO's worker thread pool.
2. Prevent event-loop starvation by choosing the right function signature or offloading blocking calls with `asyncio.to_thread(...)`.
3. Schedule lightweight post-response work using `BackgroundTasks` (both inside routes and dependencies) and know when to graduate to an external message broker.
4. Manage process-wide resources (connection pools, HTTP clients, ML models, caches) safely using `@asynccontextmanager async def lifespan(app)` and `app.state`.
5. Test lifespan-enabled apps properly using `with TestClient(app) as client:`.

---

## 1. How FastAPI Executes `async def` vs. `def`

Under the hood, an ASGI server such as Uvicorn runs a **single-threaded event loop** per worker process. When an HTTP request arrives, FastAPI inspects whether your endpoint (and each dependency) is a coroutine function (`async def`) or a regular function (`def`):

```text
Incoming HTTP Request (Uvicorn / ASGI Event Loop Thread)
   │
   ├── Endpoint is `async def`
   │     └── Executed DIRECTLY on the main event loop thread.
   │         Must ONLY perform non-blocking `await` operations!
   │
   └── Endpoint is `def`
         └── Offloaded via AnyIO to the external worker thread pool
             (default capacity: 40 threads via CapacityLimiter).
             Safe for blocking I/O (sync SQLAlchemy, requests, file I/O).
```

### Decision Matrix: `def` vs. `async def`

| Scenario | Recommended Signature | Why |
| :--- | :--- | :--- |
| Using async drivers (`httpx.AsyncClient`, `asyncpg`, `redis.asyncio`, `motor`) | `async def` | Suspends at `await` without occupying a thread; supports thousands of concurrent in-flight requests. |
| Using sync blocking drivers (`psycopg2`, sync `sqlalchemy`, `requests`, `boto3`, local disk I/O) | `def` | FastAPI automatically runs it in AnyIO's thread pool so the event loop stays responsive. |
| Mixed endpoint: mostly async calls plus one legacy blocking function | `async def` + `await asyncio.to_thread(fn, ...)` | Keeps async orchestration non-blocking while isolating the single blocking call on a worker thread. |
| CPU-bound workloads (image encoding, heavy NumPy/ML inference, bcrypt hashing) | Offload to `ProcessPoolExecutor`, dedicated worker queue, or `asyncio.to_thread` (for C-extensions that release the GIL) | Python's GIL prevents threads from parallelizing pure Python CPU work; running it on the event loop freezes every concurrent client. |

### The #1 Concurrency Anti-Pattern: Blocking Inside `async def`

```python
import time
from fastapi import FastAPI

app = FastAPI()


# BAD: Blocks the single event loop thread for 2 seconds.
# Every other concurrent request on this worker process stalls!
@app.get("/bad-blocking-async")
async def bad_endpoint() -> dict[str, str]:
    time.sleep(2.0)
    return {"status": "stalled everyone"}


# GOOD Option A: Use a plain `def` so FastAPI uses the worker thread pool.
@app.get("/good-sync")
def good_sync_endpoint() -> dict[str, str]:
    time.sleep(2.0)
    return {"status": "ran on worker thread"}


# GOOD Option B: Use `asyncio.to_thread` inside `async def`.
@app.get("/good-offloaded")
async def good_offloaded_endpoint() -> dict[str, str]:
    import asyncio

    await asyncio.to_thread(time.sleep, 2.0)
    return {"status": "safely offloaded"}
```

> **Note on Thread Pool Saturation:** AnyIO's default thread pool limit is `40` tokens per worker process. If 40 concurrent slow `def` requests block simultaneously, the 41st `def` request waits for a free thread—even though `async def` endpoints continue executing immediately. You can tune `anyio.to_thread.current_default_thread_limiter().total_tokens` during lifespan startup if profiling justifies it, though migrating high-concurrency I/O to async drivers is usually cleaner.

---

## 2. Post-Response Work with `BackgroundTasks`

Sometimes an endpoint needs to trigger side effects—writing an audit log, sending a transactional email, invalidating a cache, or posting a webhook—without forcing the client to wait for that secondary operation to finish before receiving the HTTP status code.

FastAPI exposes Starlette's `BackgroundTasks` class as a special parameter you can declare in **both** path operations and dependencies:

```python
from fastapi import BackgroundTasks, Depends, FastAPI, status

app = FastAPI()


def write_audit(event: str) -> None:
    print(f"Audit: {event}")


def add_request_audit(background_tasks: BackgroundTasks) -> None:
    background_tasks.add_task(write_audit, "route.called")


@app.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
async def submit_job(
    background_tasks: BackgroundTasks,
    _: None = Depends(add_request_audit),
) -> dict[str, str]:
    background_tasks.add_task(write_audit, "job.accepted")
    return {"status": "accepted"}
```

### Execution Semantics You Must Know

1. **Sequential Execution:** All tasks added to `BackgroundTasks` (across dependencies and the endpoint) are merged into a single list and run **sequentially in FIFO order** after the HTTP response body is finalized.
2. **Same Sync/Async Rules:** A `def` background task runs in AnyIO's thread pool; an `async def` background task runs directly on the event loop.
3. **Same Process Memory:** Tasks run inside the **same Uvicorn worker process** that served the request. If the container restarts, crashes, or receives `SIGKILL`, pending background tasks are **permanently lost**.
4. **Database Session Trap:** Never pass a request-scoped database `Session` (from a `yield` dependency) into a background task! Depending on FastAPI version and exit order, the session may already be closed or committed when the task runs. Instead, pass primitive IDs (e.g., `order_id: int`) and open a fresh session inside the background task.

### `BackgroundTasks` vs. Distributed Task Queues

| Dimension | FastAPI `BackgroundTasks` | Celery / ARQ / Dramatiq / Cloud Tasks |
| :--- | :--- | :--- |
| Infrastructure | Zero extra services | Requires broker (Redis, RabbitMQ, SQS, Postgres) + separate worker processes |
| Durability & Retries | None (lost on crash; no built-in retry/DLQ) | Persistent queue, exponential backoff retries, dead-letter queues |
| Best Fit | Fast (<1–2s), non-critical side effects (audit logs, metrics, lightweight webhooks) | Heavy jobs (PDF/video processing, billing, bulk emails, guaranteed delivery) |
| Scaling | Shares CPU/memory with web workers | Independently scaled worker fleet |

---

## 3. Application Lifespan (`@asynccontextmanager`)

Historically, FastAPI apps used `@app.on_event("startup")` and `@app.on_event("shutdown")`. Both are now **deprecated** in favor of the unified ASGI `lifespan` async context manager introduced in Starlette/FastAPI.

### Why `lifespan` Is Superior

- **Single Lexical Scope:** Variables created during startup remain naturally in scope for shutdown cleanup—no awkward global mutable placeholders required.
- **Guaranteed Cleanup:** Wrapping `yield` in `try ... finally` ensures pools, HTTP clients, and file handles are closed gracefully even if an exception occurs.
- **Shared State via `app.state`:** Attach long-lived singletons (`httpx.AsyncClient`, SQLAlchemy `AsyncEngine`, Redis pool, loaded ML model) to `app.state` and expose them cleanly through FastAPI dependencies using `request.app.state`.

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 1. Startup phase (runs BEFORE accepting any HTTP traffic)
    client = create_shared_http_client()
    app.state.http_client = client
    try:
        yield
    finally:
        # 2. Shutdown phase (runs AFTER in-flight requests drain)
        await client.aclose()


app = FastAPI(lifespan=lifespan)


def get_http_client(request: Request):
    return request.app.state.http_client
```

> **Testing Pitfall with `TestClient`:** Creating `client = TestClient(app)` **without** a `with` statement does **not** trigger the ASGI `lifespan` startup/shutdown events! Always write:
> ```python
> with TestClient(app) as client:
>     response = client.get("/health")
> ```

---

## 4. Runnable Examples

All examples in this chapter are self-contained and include an automated verification harness in `if __name__ == "__main__":`.

| # | File | What It Demonstrates | Run Command (Windows) |
| :--- | :--- | :--- | :--- |
| 001 | [`001_sync_vs_async_and_threadpool.py`](./examples/001_sync_vs_async_and_threadpool.py) | Compares thread IDs across `async def`, `def` (AnyIO worker thread pool), and `asyncio.to_thread` offloading. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/001_sync_vs_async_and_threadpool.py` |
| 002 | [`002_background_tasks_audit_and_emails.py`](./examples/002_background_tasks_audit_and_emails.py) | Combines dependency-registered and route-registered `BackgroundTasks` (both sync and async) for audit logging and notifications. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/002_background_tasks_audit_and_emails.py` |
| 003 | [`003_lifespan_state_and_resource_cleanup.py`](./examples/003_lifespan_state_and_resource_cleanup.py) | Initializes a shared `ResourcePool` in `@asynccontextmanager async def lifespan`, injects it via `app.state`, and verifies shutdown cleanup. | `cmd /c py -3.12 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples/003_lifespan_state_and_resource_cleanup.py` |

### Expected Output & Limitations

- **Expected Output:** Each script prints the JSON responses returned by `TestClient`, asserts thread separation / background task execution / lifecycle transitions, and ends with `All ... assertions passed.` (exit code `0`).
- **Running as a Live Server:** Because each script exposes a module-level `app`, you can also serve any example interactively, e.g.:
  ```powershell
  cmd /c py -3.12 -m uvicorn 001_sync_vs_async_and_threadpool:app --app-dir 094_FastAPI/007_Async_Background_Tasks_and_Lifespan/examples --reload
  ```
- **Limitations:** Example 002 uses in-memory lists (`AUDIT_LOG`, `SENT_NOTIFICATIONS`) instead of a real SMTP server or database so it runs offline with zero external dependencies. Example 003 simulates a connection pool rather than opening a live Redis/PostgreSQL socket.

---

## 5. Common Mistakes & Pitfalls

1. **Calling `requests.get()` or `time.sleep()` inside `async def`:** Freezes the entire event loop for all concurrent users. Switch to `httpx.AsyncClient` / `asyncio.sleep`, change the route to `def`, or wrap the blocking call in `await asyncio.to_thread(...)`.
2. **Creating a new `httpx.AsyncClient` or DB engine inside every request:** Leaks sockets and destroys TCP/TLS keep-alive pooling. Create shared clients once in `lifespan` and close them in `finally`.
3. **Passing request-scoped DB sessions to `BackgroundTasks`:** Leads to `DetachedInstanceError` or closed-session errors. Pass entity IDs and open a dedicated session inside the task.
4. **Assuming `BackgroundTasks` survives process restarts:** In-process tasks offer no delivery guarantee. Use a persistent broker (Celery, ARQ, Dramatiq, or a transactional outbox table) for critical business workflows.
5. **Forgetting `with TestClient(app) as client:` in tests:** Causes `AttributeError: 'State' object has no attribute '...'` because `lifespan` never ran.
6. **Mixing `@app.on_event` and `lifespan=`:** In FastAPI, if you pass `lifespan=` to `FastAPI(...)`, legacy `@app.on_event("startup")` handlers are ignored. Migrate everything into `lifespan`.

---

## 6. Practice Exercises

1. **Thread-Pool Concurrency Benchmark:** Extend `001_sync_vs_async_and_threadpool.py` by adding a `/cpu-heavy` endpoint that computes a sum of squares in a loop. Compare its latency impact on `/async-native` when executed directly inside `async def` vs. inside `asyncio.to_thread` vs. a `ProcessPoolExecutor`.
2. **Failure-Safe Background Webhook:** Modify `002_background_tasks_audit_and_emails.py` so `dispatch_order_notification` simulates a transient error on the first attempt and logs the failure cleanly into a `FAILED_NOTIFICATIONS` list with structured error context instead of raising an unhandled exception.
3. **Graceful Readiness Probe:** Extend `003_lifespan_state_and_resource_cleanup.py` to track `app.state.is_ready = False` at startup, flip it to `True` only after the pool opens, and return HTTP `503 Service Unavailable` from `/ready` whenever `is_ready` is `False` or `pool.is_open` is `False`.

---

## References

- [FastAPI Concurrency and async / await](https://fastapi.tiangolo.com/async/)
- [FastAPI Background Tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [FastAPI Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- [Starlette Lifespan Specification](https://www.starlette.io/lifespan/)
