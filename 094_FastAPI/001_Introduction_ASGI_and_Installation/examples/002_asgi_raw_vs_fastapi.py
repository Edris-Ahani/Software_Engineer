"""Example 002: Raw ASGI callable versus equivalent FastAPI application.

Demonstrates:
- How ASGI works under the hood via the (scope, receive, send) coroutine protocol.
- Testing a raw ASGI app with httpx.AsyncClient and ASGITransport.
- Comparing boilerplate, routing, serialization, and error handling against FastAPI.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]


async def raw_asgi_app(scope: Scope, receive: Receive, send: Send) -> None:
    """Minimal raw ASGI 3.0 HTTP application handling GET /ping."""
    if scope["type"] != "http":
        return

    # Drain request body event to follow the ASGI HTTP lifecycle cleanly.
    await receive()

    method = scope["method"]
    path = scope["path"]

    if method == "GET" and path == "/ping":
        status_code = 200
        payload = {"engine": "raw-asgi", "pong": True, "path": path}
    else:
        status_code = 404
        payload = {"detail": "Not Found"}

    body_bytes = json.dumps(payload).encode("utf-8")

    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body_bytes)).encode("ascii")),
            ],
        }
    )
    await send(
        {
            "type": "http.response.body",
            "body": body_bytes,
            "more_body": False,
        }
    )


app = FastAPI(title="FastAPI Equivalent ASGI App")


@app.get("/ping")
async def ping() -> dict[str, Any]:
    """Equivalent FastAPI endpoint backed by Starlette's ASGI router."""
    return {"engine": "fastapi", "pong": True, "path": "/ping"}


async def verify_raw_asgi() -> None:
    """Exercise the raw ASGI coroutine directly over in-memory ASGITransport."""
    transport = httpx.ASGITransport(app=raw_asgi_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://asgi.local"
    ) as client:
        ok_resp = await client.get("/ping")
        assert ok_resp.status_code == 200
        assert ok_resp.json() == {"engine": "raw-asgi", "pong": True, "path": "/ping"}
        print("Raw ASGI GET /ping ->", ok_resp.status_code, ok_resp.json())

        missing_resp = await client.get("/unknown")
        assert missing_resp.status_code == 404
        assert missing_resp.json() == {"detail": "Not Found"}
        print("Raw ASGI GET /unknown ->", missing_resp.status_code, missing_resp.json())


def verify_fastapi_equivalent() -> None:
    """Exercise the equivalent FastAPI ASGI app via TestClient."""
    client = TestClient(app)

    ok_resp = client.get("/ping")
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"engine": "fastapi", "pong": True, "path": "/ping"}
    print("FastAPI  GET /ping ->", ok_resp.status_code, ok_resp.json())

    missing_resp = client.get("/unknown")
    assert missing_resp.status_code == 404
    assert missing_resp.json() == {"detail": "Not Found"}
    print("FastAPI  GET /unknown ->", missing_resp.status_code, missing_resp.json())


def run_self_tests() -> None:
    """Run both raw ASGI and FastAPI verification suites."""
    asyncio.run(verify_raw_asgi())
    verify_fastapi_equivalent()
    print("All Chapter 001 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
