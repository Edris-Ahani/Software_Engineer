"""Chapter 014 - Example 002: Pure ASGI Token-Bucket Rate Limiter Middleware.

Implements a low-overhead pure ASGI middleware (avoiding BaseHTTPMiddleware
buffering overhead) using an in-memory Token Bucket per client IP / API key.
Returns standard rate-limit headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`,
`X-RateLimit-Reset`) and HTTP 429 Too Many Requests with `Retry-After`.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from starlette.types import ASGIApp, Message, Receive, Scope, Send


@dataclass
class TokenBucket:
    """Mutable token-bucket state for one client identifier."""

    tokens: float
    last_refill: float


class TokenBucketRateLimitMiddleware:
    """Pure ASGI middleware enforcing a token-bucket rate limit per client."""

    def __init__(
        self,
        app: ASGIApp,
        capacity: int = 5,
        refill_per_second: float = 1.0,
        exempt_paths: set[str] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self.capacity = capacity
        self.refill_per_second = refill_per_second
        self.exempt_paths = exempt_paths or {"/health/live"}
        self.clock = clock
        self._buckets: dict[str, TokenBucket] = {}

    def _client_key(self, scope: Scope) -> str:
        """Identify caller by X-API-Key header if present, otherwise client IP."""
        for raw_key, raw_value in scope.get("headers", []):
            if raw_key.lower() == b"x-api-key":
                return f"key:{raw_value.decode('latin-1').strip()}"
        client = scope.get("client")
        host = client[0] if client else "unknown"
        return f"ip:{host}"

    def _consume(self, key: str) -> tuple[bool, int, int]:
        """Attempt to consume 1 token. Returns (allowed, remaining, retry_after_seconds)."""
        now = self.clock()
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = TokenBucket(tokens=float(self.capacity), last_refill=now)
            self._buckets[key] = bucket
        else:
            elapsed = max(0.0, now - bucket.last_refill)
            bucket.tokens = min(
                float(self.capacity),
                bucket.tokens + elapsed * self.refill_per_second,
            )
            bucket.last_refill = now

        if bucket.tokens >= 1.0:
            bucket.tokens -= 1.0
            remaining = int(math.floor(bucket.tokens))
            return True, remaining, 0

        missing_tokens = 1.0 - bucket.tokens
        retry_after = max(1, int(math.ceil(missing_tokens / self.refill_per_second)))
        return False, 0, retry_after

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") in self.exempt_paths:
            await self.app(scope, receive, send)
            return

        key = self._client_key(scope)
        allowed, remaining, retry_after = self._consume(key)
        reset_seconds = retry_after if not allowed else int(
            math.ceil((self.capacity - remaining) / self.refill_per_second)
        )

        if not allowed:
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please retry later.",
                    "retry_after_seconds": retry_after,
                },
                headers={
                    "X-RateLimit-Limit": str(self.capacity),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_seconds),
                    "Retry-After": str(retry_after),
                },
            )
            await response(scope, receive, send)
            return

        async def send_with_rate_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-ratelimit-limit", str(self.capacity).encode("ascii")),
                        (b"x-ratelimit-remaining", str(remaining).encode("ascii")),
                        (b"x-ratelimit-reset", str(reset_seconds).encode("ascii")),
                    ]
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_rate_headers)


def create_rate_limited_app(
    capacity: int = 3,
    refill_per_second: float = 0.5,
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    """Create a FastAPI app wrapped with TokenBucketRateLimitMiddleware."""
    application = FastAPI(title="Rate Limited API", version="1.0.0")
    application.add_middleware(
        TokenBucketRateLimitMiddleware,
        capacity=capacity,
        refill_per_second=refill_per_second,
        exempt_paths={"/health/live"},
        clock=clock,
    )

    @application.get("/health/live")
    def health() -> dict[str, str]:
        return {"status": "alive"}

    @application.get("/api/v1/search")
    def search(q: str = "fastapi") -> dict[str, str]:
        return {"query": q, "result": "ok"}

    return application


app = create_rate_limited_app()


def run_self_test() -> None:
    """Verify burst allowance, 429 enforcement, token refill, client isolation, and exempt paths."""
    fake_time = [1000.0]

    def fake_clock() -> float:
        return fake_time[0]

    test_app = create_rate_limited_app(
        capacity=3,
        refill_per_second=0.5,  # 1 token every 2 seconds
        clock=fake_clock,
    )

    with TestClient(test_app) as client:
        # 1. Client A consumes all 3 burst tokens
        for expected_remaining in [2, 1, 0]:
            res = client.get("/api/v1/search", headers={"X-API-Key": "tenant-a"})
            assert res.status_code == 200, res.text
            assert res.headers["x-ratelimit-limit"] == "3"
            assert res.headers["x-ratelimit-remaining"] == str(expected_remaining)

        # 2. 4th immediate request from Client A is rejected with 429 + Retry-After
        blocked = client.get("/api/v1/search", headers={"X-API-Key": "tenant-a"})
        assert blocked.status_code == 429, blocked.text
        assert blocked.headers["retry-after"] == "2"
        assert blocked.headers["x-ratelimit-remaining"] == "0"

        # 3. Client B has an independent bucket and succeeds immediately
        tenant_b = client.get("/api/v1/search", headers={"X-API-Key": "tenant-b"})
        assert tenant_b.status_code == 200
        assert tenant_b.headers["x-ratelimit-remaining"] == "2"

        # 4. Exempt health path is never throttled
        for _ in range(5):
            assert client.get("/health/live", headers={"X-API-Key": "tenant-a"}).status_code == 200

        # 5. Advance virtual clock by 2.0s -> 1 token refills -> Client A succeeds again
        fake_time[0] += 2.0
        recovered = client.get("/api/v1/search", headers={"X-API-Key": "tenant-a"})
        assert recovered.status_code == 200, recovered.text
        assert recovered.headers["x-ratelimit-remaining"] == "0"

    print("[PASS] 002_in_memory_rate_limiter_middleware verified burst, 429, Retry-After, and refill.")


if __name__ == "__main__":
    run_self_test()
