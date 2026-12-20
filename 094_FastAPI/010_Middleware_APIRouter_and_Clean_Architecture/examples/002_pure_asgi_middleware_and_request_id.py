"""
Example 002: Pure ASGI Middleware with ContextVar Request ID and Timing Header.

Demonstrates:
1. Implementing a pure ASGI middleware (`__call__(scope, receive, send)`) instead
   of Starlette's `BaseHTTPMiddleware`, avoiding body buffering, streaming stalls,
   and ContextVar leakage issues.
2. Propagating an inbound `X-Request-ID` header (or generating a fresh UUID4) via
   `contextvars.ContextVar` so deep service/logging functions can read it cleanly.
3. Injecting `X-Request-ID` and `X-Process-Time-Ms` into `http.response.start`
   and resetting the ContextVar token in `finally`.
"""

from __future__ import annotations

import time
import uuid
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Async-safe per-request correlation ID accessible anywhere in the call stack.
REQUEST_ID_CTX: ContextVar[str] = ContextVar("request_id", default="-")


def get_current_request_id() -> str:
    """Helper used by domain services or structured loggers without passing Request."""
    return REQUEST_ID_CTX.get()


class RequestContextMiddleware:
    """Pure ASGI middleware managing X-Request-ID and X-Process-Time-Ms headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Read inbound X-Request-ID from raw ASGI byte headers if present.
        inbound_id: str | None = None
        for key, value in scope.get("headers", []):
            if key.lower() == b"x-request-id":
                inbound_id = value.decode("latin-1").strip()
                break

        request_id = inbound_id or uuid.uuid4().hex
        token = REQUEST_ID_CTX.set(request_id)
        start_time = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Process-Time-Ms"] = f"{elapsed_ms:.3f}"
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            REQUEST_ID_CTX.reset(token)


def deep_business_operation(query: str) -> dict[str, Any]:
    """Deep function reading correlation ID from ContextVar without touching FastAPI Request."""
    return {
        "query": query,
        "observed_request_id": get_current_request_id(),
    }


app = FastAPI(title="Pure ASGI Middleware and Request ID Demo")
app.add_middleware(RequestContextMiddleware)


@app.get("/search")
async def search_endpoint(q: str = "fastapi") -> dict[str, Any]:
    return deep_business_operation(q)


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Server generates a fresh X-Request-ID when client omits it
        r1 = client.get("/search", params={"q": "asgi"})
        assert r1.status_code == 200
        generated_id = r1.headers.get("x-request-id")
        timing_ms = r1.headers.get("x-process-time-ms")
        assert generated_id is not None and len(generated_id) == 32
        assert timing_ms is not None and float(timing_ms) >= 0.0
        assert r1.json()["observed_request_id"] == generated_id
        print("Auto-generated request ID ->", generated_id, "timing(ms):", timing_ms)

        # 2. Server preserves client-supplied X-Request-ID end-to-end
        custom_id = "req-trace-abc-987"
        r2 = client.get("/search", params={"q": "middleware"}, headers={"X-Request-ID": custom_id})
        assert r2.status_code == 200
        assert r2.headers.get("x-request-id") == custom_id
        assert r2.json()["observed_request_id"] == custom_id
        print("Propagated custom request ID ->", r2.json())

        # 3. ContextVar is cleanly reset outside the request lifecycle
        assert get_current_request_id() == "-"

    print("All pure ASGI middleware assertions passed.")
