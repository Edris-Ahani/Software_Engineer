"""
Example 001: Sync vs. Async Endpoints and Thread Pool Offloading in FastAPI.

Demonstrates:
1. `async def` endpoints execute directly on the main asyncio event loop thread.
2. Standard `def` endpoints are automatically offloaded by FastAPI/Starlette to
   AnyIO's worker thread pool so blocking I/O does not stall the event loop.
3. Blocking calls inside an `async def` endpoint can be safely offloaded with
   `asyncio.to_thread(...)`.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI(title="Sync vs Async and Threadpool Demo")

# Track the thread ID that runs the ASGI event loop once initialized.
EVENT_LOOP_THREAD_ID: int | None = None


def blocking_io_simulation(duration_seconds: float, label: str) -> dict[str, Any]:
    """Simulate a synchronous, blocking I/O library call (e.g., legacy DB driver)."""
    time.sleep(duration_seconds)
    return {
        "label": label,
        "worker_thread_id": threading.get_ident(),
        "worker_thread_name": threading.current_thread().name,
        "duration_seconds": duration_seconds,
    }


@app.get("/async-native")
async def async_native_endpoint() -> dict[str, Any]:
    """Non-blocking coroutine running directly on the main event loop thread."""
    global EVENT_LOOP_THREAD_ID
    current_tid = threading.get_ident()
    EVENT_LOOP_THREAD_ID = current_tid

    await asyncio.sleep(0.02)
    return {
        "mode": "async_native",
        "thread_id": current_tid,
        "thread_name": threading.current_thread().name,
        "runs_on_event_loop_thread": True,
    }


@app.get("/sync-threadpool")
def sync_threadpool_endpoint() -> dict[str, Any]:
    """Synchronous endpoint automatically dispatched to AnyIO's worker thread pool."""
    result = blocking_io_simulation(duration_seconds=0.02, label="sync-def-route")
    return {
        "mode": "sync_threadpool",
        "thread_id": result["worker_thread_id"],
        "thread_name": result["worker_thread_name"],
        "different_from_event_loop": (
            EVENT_LOOP_THREAD_ID is not None
            and result["worker_thread_id"] != EVENT_LOOP_THREAD_ID
        ),
        "details": result,
    }


@app.get("/async-offloaded")
async def async_offloaded_endpoint() -> dict[str, Any]:
    """Async endpoint safely offloading a blocking function via asyncio.to_thread."""
    loop_tid = threading.get_ident()
    result = await asyncio.to_thread(
        blocking_io_simulation,
        0.02,
        "offloaded-via-to-thread",
    )
    return {
        "mode": "async_offloaded",
        "event_loop_thread_id": loop_tid,
        "worker_thread_id": result["worker_thread_id"],
        "worker_thread_name": result["worker_thread_name"],
        "offloaded_to_separate_thread": result["worker_thread_id"] != loop_tid,
        "details": result,
    }


if __name__ == "__main__":
    with TestClient(app) as client:
        r_async = client.get("/async-native")
        assert r_async.status_code == 200
        async_data = r_async.json()
        print("GET /async-native ->", async_data)

        r_sync = client.get("/sync-threadpool")
        assert r_sync.status_code == 200
        sync_data = r_sync.json()
        print("GET /sync-threadpool ->", sync_data)
        assert sync_data["different_from_event_loop"] is True

        r_offload = client.get("/async-offloaded")
        assert r_offload.status_code == 200
        offload_data = r_offload.json()
        print("GET /async-offloaded ->", offload_data)
        assert offload_data["offloaded_to_separate_thread"] is True

    print("All sync/async threadpool assertions passed.")
