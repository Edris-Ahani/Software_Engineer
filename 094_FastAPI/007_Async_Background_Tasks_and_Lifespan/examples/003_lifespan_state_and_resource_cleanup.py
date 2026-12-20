"""
Example 003: FastAPI Lifespan Context Manager, Shared State, and Cleanup.

Demonstrates:
1. Using `@asynccontextmanager async def lifespan(app: FastAPI)` instead of the
   deprecated `@app.on_event("startup")` / `@app.on_event("shutdown")` hooks.
2. Initializing shared resources (simulated HTTP connection pool and ML cache)
   once on startup and attaching them to `app.state`.
3. Guaranteeing cleanup in a `try ... finally` block when the server shuts down.
4. Verifying both startup and shutdown lifecycle transitions via `with TestClient(app):`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient


class ResourcePool:
    """Simulated shared connection pool with explicit open/close lifecycle."""

    def __init__(self, dsn: str, max_connections: int) -> None:
        self.dsn = dsn
        self.max_connections = max_connections
        self.is_open = False
        self.queries_executed = 0

    async def open(self) -> None:
        """Allocate underlying pool resources."""
        self.is_open = True

    async def execute(self, operation: str) -> dict[str, Any]:
        """Run an operation using the active pool."""
        if not self.is_open:
            raise RuntimeError("ResourcePool is closed")
        self.queries_executed += 1
        return {
            "dsn": self.dsn,
            "operation": operation,
            "query_number": self.queries_executed,
        }

    async def close(self) -> None:
        """Release all pooled connections."""
        self.is_open = False


LIFECYCLE_EVENTS: list[str] = []


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize shared resources before serving traffic and clean up on exit."""
    LIFECYCLE_EVENTS.append("startup:begin")
    pool = ResourcePool(dsn="pool://primary-cache:6379", max_connections=16)
    await pool.open()

    application.state.resource_pool = pool
    application.state.feature_flags = {"smart_ranking": True, "beta_export": False}
    LIFECYCLE_EVENTS.append("startup:ready")

    try:
        yield
    finally:
        LIFECYCLE_EVENTS.append("shutdown:begin")
        await pool.close()
        LIFECYCLE_EVENTS.append("shutdown:complete")


app = FastAPI(title="Lifespan State and Cleanup Demo", lifespan=lifespan)


def get_resource_pool(request: Request) -> ResourcePool:
    """Dependency retrieving the lifespan-managed ResourcePool from app.state."""
    return request.app.state.resource_pool


@app.get("/health")
async def health_check(
    request: Request,
    pool: ResourcePool = Depends(get_resource_pool),
) -> dict[str, Any]:
    """Expose runtime health based on the live lifespan-managed pool."""
    return {
        "status": "ok" if pool.is_open else "degraded",
        "pool_open": pool.is_open,
        "max_connections": pool.max_connections,
        "feature_flags": request.app.state.feature_flags,
    }


@app.post("/work")
async def run_pooled_work(
    operation: str = "fetch-recommendations",
    pool: ResourcePool = Depends(get_resource_pool),
) -> dict[str, Any]:
    """Execute a request using the shared pool initialized during lifespan startup."""
    return await pool.execute(operation=operation)


if __name__ == "__main__":
    LIFECYCLE_EVENTS.clear()

    # Using `TestClient` as a context manager triggers the ASGI lifespan events.
    with TestClient(app) as client:
        assert LIFECYCLE_EVENTS == ["startup:begin", "startup:ready"]

        health_resp = client.get("/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        print("GET /health ->", health_data)
        assert health_data["pool_open"] is True
        assert health_data["feature_flags"]["smart_ranking"] is True

        work_resp = client.post("/work", params={"operation": "warm-user-feed"})
        assert work_resp.status_code == 200
        work_data = work_resp.json()
        print("POST /work ->", work_data)
        assert work_data["query_number"] == 1

    # After exiting the `with` block, lifespan shutdown must have closed the pool.
    print("Lifecycle events ->", LIFECYCLE_EVENTS)
    assert LIFECYCLE_EVENTS == [
        "startup:begin",
        "startup:ready",
        "shutdown:begin",
        "shutdown:complete",
    ]
    assert app.state.resource_pool.is_open is False
    print("All lifespan startup/shutdown assertions passed.")
