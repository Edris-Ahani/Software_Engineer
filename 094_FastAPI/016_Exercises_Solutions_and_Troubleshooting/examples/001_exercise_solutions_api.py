"""Chapter 016 - Example 001: Reference Solutions API.

Implements four production-grade FastAPI exercise solutions in one verifiable app:
1. Cursor-paginated Notes API (`/api/v1/notes`)
2. Idempotency-Key protected Payments API (`/api/v1/payments`)
3. Constant-time API-key authenticated + rate-limited Webhook receiver (`/api/v1/webhooks/events`)
4. Standardized RFC 7807 Problem Details (`application/problem+json`) error responses
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from collections import deque
from typing import Any
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

WEBHOOK_API_SECRET = "whsec_demo_constant_time_secret_2026"


class ProblemError(Exception):
    """Domain error rendered as an RFC 7807 Problem Details JSON payload."""

    def __init__(self, status_code: int, title: str, detail: str, error_type: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type


class NoteCreate(BaseModel):
    """Input payload for creating a note."""

    title: str = Field(min_length=2, max_length=120)
    body: str = Field(min_length=1, max_length=2000)


class NoteOut(BaseModel):
    """Serialized note."""

    id: int
    title: str
    body: str


class NotesCursorPage(BaseModel):
    """Keyset-paginated notes response."""

    items: list[NoteOut]
    next_cursor: str | None
    has_more: bool


class PaymentCreate(BaseModel):
    """Input payload for creating an idempotent payment."""

    order_id: str = Field(min_length=3, max_length=64)
    amount_cents: int = Field(gt=0, le=50_000_000)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class PaymentOut(BaseModel):
    """Payment receipt."""

    payment_id: str
    order_id: str
    amount_cents: int
    currency: str
    status: str


class WebhookEvent(BaseModel):
    """Inbound webhook event payload."""

    event_id: str = Field(min_length=3, max_length=64)
    event_type: str = Field(min_length=3, max_length=64)
    data: dict[str, Any] = Field(default_factory=dict)


def encode_note_cursor(last_id: int) -> str:
    raw = json.dumps({"last_id": last_id}).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_note_cursor(cursor: str) -> int:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        parsed = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        last_id = int(parsed["last_id"])
        if last_id < 0:
            raise ValueError("Negative cursor")
        return last_id
    except Exception as exc:
        raise ProblemError(
            status_code=status.HTTP_400_BAD_REQUEST,
            title="Invalid Cursor",
            detail="The provided pagination cursor is malformed.",
            error_type="https://api.example.com/problems/invalid-cursor",
        ) from exc


def payload_fingerprint(payload: BaseModel) -> str:
    canonical = json.dumps(payload.model_dump(), sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class SlidingWindowLimiter:
    """In-memory sliding-window rate limiter for webhook endpoints."""

    def __init__(self, max_requests: int = 3, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, now: float | None = None) -> tuple[bool, int]:
        current = time.monotonic() if now is None else now
        window = self._hits.setdefault(key, deque())
        cutoff = current - self.window_seconds
        while window and window[0] <= cutoff:
            window.popleft()

        if len(window) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (current - window[0])) + 1)
            return False, retry_after

        window.append(current)
        return True, 0


def create_solutions_app(webhook_max_requests: int = 3) -> FastAPI:
    """Construct the Chapter 016 reference solutions application."""
    application = FastAPI(title="Chapter 016 Exercise Solutions API", version="1.0.0")

    notes_store: list[NoteOut] = []
    # Map Idempotency-Key -> (payload_hash, serialized PaymentOut dict)
    idempotency_store: dict[str, tuple[str, dict[str, Any]]] = {}
    received_webhooks: list[WebhookEvent] = []
    limiter = SlidingWindowLimiter(max_requests=webhook_max_requests, window_seconds=60.0)

    application.state.notes_store = notes_store
    application.state.idempotency_store = idempotency_store
    application.state.received_webhooks = received_webhooks
    application.state.limiter = limiter

    @application.exception_handler(ProblemError)
    async def handle_problem_error(request: Request, exc: ProblemError) -> JSONResponse:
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

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            media_type="application/problem+json",
            content={
                "type": "https://api.example.com/problems/validation-error",
                "title": "Validation Error",
                "status": status.HTTP_422_UNPROCESSABLE_ENTITY,
                "detail": "Request validation failed.",
                "instance": str(request.url.path),
                "errors": [
                    {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]}
                    for e in exc.errors()
                ],
            },
        )

    # --- Solution A: Cursor-Paginated Notes API ---
    @application.post("/api/v1/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
    def create_note(payload: NoteCreate) -> NoteOut:
        note = NoteOut(id=len(notes_store) + 1, title=payload.title, body=payload.body)
        notes_store.append(note)
        return note

    @application.get("/api/v1/notes", response_model=NotesCursorPage)
    def list_notes(
        limit: int = Query(default=2, ge=1, le=50),
        cursor: str | None = Query(default=None),
    ) -> NotesCursorPage:
        after_id = decode_note_cursor(cursor) if cursor is not None else 0
        filtered = [note for note in notes_store if note.id > after_id]
        window = filtered[: limit + 1]
        has_more = len(window) > limit
        items = window[:limit]
        next_cursor = encode_note_cursor(items[-1].id) if (has_more and items) else None
        return NotesCursorPage(items=items, next_cursor=next_cursor, has_more=has_more)

    @application.get("/api/v1/notes/{note_id}", response_model=NoteOut)
    def get_note(note_id: int) -> NoteOut:
        for note in notes_store:
            if note.id == note_id:
                return note
        raise ProblemError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Note Not Found",
            detail=f"Note {note_id} does not exist.",
            error_type="https://api.example.com/problems/note-not-found",
        )

    # --- Solution B: Idempotency-Key POST Endpoint ---
    @application.post(
        "/api/v1/payments",
        response_model=PaymentOut,
        status_code=status.HTTP_201_CREATED,
    )
    def create_payment(
        payload: PaymentCreate,
        response: Response,
        idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=128),
    ) -> PaymentOut:
        fingerprint = payload_fingerprint(payload)
        cached = idempotency_store.get(idempotency_key)

        if cached is not None:
            saved_fingerprint, saved_body = cached
            if saved_fingerprint != fingerprint:
                raise ProblemError(
                    status_code=status.HTTP_409_CONFLICT,
                    title="Idempotency Conflict",
                    detail="Idempotency-Key was already used with a different request payload.",
                    error_type="https://api.example.com/problems/idempotency-conflict",
                )
            response.headers["X-Idempotent-Replay"] = "true"
            return PaymentOut(**saved_body)

        payment = PaymentOut(
            payment_id=f"pay_{uuid4().hex[:12]}",
            order_id=payload.order_id,
            amount_cents=payload.amount_cents,
            currency=payload.currency,
            status="captured",
        )
        idempotency_store[idempotency_key] = (fingerprint, payment.model_dump())
        response.headers["X-Idempotent-Replay"] = "false"
        return payment

    # --- Solution C: API Key + Rate-Limited Webhook Receiver ---
    def verify_webhook_secret(
        x_webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
    ) -> str:
        if x_webhook_secret is None or not hmac.compare_digest(
            x_webhook_secret, WEBHOOK_API_SECRET
        ):
            raise ProblemError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                title="Invalid Webhook Secret",
                detail="Missing or invalid X-Webhook-Secret header.",
                error_type="https://api.example.com/problems/invalid-webhook-secret",
            )
        return x_webhook_secret

    @application.post(
        "/api/v1/webhooks/events",
        status_code=status.HTTP_202_ACCEPTED,
    )
    def receive_webhook(
        event: WebhookEvent,
        request: Request,
        _secret: str = Depends(verify_webhook_secret),
    ) -> Response:
        caller_key = request.client.host if request.client else "unknown"
        allowed, retry_after = limiter.check(caller_key)
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                media_type="application/problem+json",
                headers={"Retry-After": str(retry_after)},
                content={
                    "type": "https://api.example.com/problems/rate-limited",
                    "title": "Rate Limit Exceeded",
                    "status": 429,
                    "detail": "Webhook rate limit exceeded.",
                    "instance": str(request.url.path),
                },
            )
        received_webhooks.append(event)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"accepted": True, "event_id": event.event_id},
        )

    return application


app = create_solutions_app()


def run_self_test() -> None:
    """Verify all four reference solution endpoints and RFC 7807 error contracts."""
    test_app = create_solutions_app(webhook_max_requests=2)

    with TestClient(test_app) as client:
        # 1. Cursor-paginated Notes API
        for idx in range(1, 6):
            r = client.post(
                "/api/v1/notes",
                json={"title": f"Note {idx}", "body": f"Content for note {idx}"},
            )
            assert r.status_code == 201, r.text

        collected: list[int] = []
        cursor: str | None = None
        while True:
            params: dict[str, Any] = {"limit": 2}
            if cursor is not None:
                params["cursor"] = cursor
            page = client.get("/api/v1/notes", params=params)
            assert page.status_code == 200
            body = page.json()
            collected.extend(item["id"] for item in body["items"])
            if not body["has_more"]:
                break
            cursor = body["next_cursor"]
        assert collected == [1, 2, 3, 4, 5]

        missing_note = client.get("/api/v1/notes/999")
        assert missing_note.status_code == 404
        assert missing_note.headers["content-type"].startswith("application/problem+json")

        # 2. Idempotency-Key Payments API
        idem_headers = {"Idempotency-Key": "idem-key-order-777"}
        p1 = client.post(
            "/api/v1/payments",
            headers=idem_headers,
            json={"order_id": "ord_777", "amount_cents": 4500, "currency": "USD"},
        )
        assert p1.status_code == 201
        assert p1.headers["x-idempotent-replay"] == "false"

        # Replay returns exact same payment_id without double charging
        p2 = client.post(
            "/api/v1/payments",
            headers=idem_headers,
            json={"order_id": "ord_777", "amount_cents": 4500, "currency": "USD"},
        )
        assert p2.status_code == 201
        assert p2.headers["x-idempotent-replay"] == "true"
        assert p2.json()["payment_id"] == p1.json()["payment_id"]

        # Same key with different payload -> 409 RFC 7807 conflict
        p3 = client.post(
            "/api/v1/payments",
            headers=idem_headers,
            json={"order_id": "ord_777", "amount_cents": 9999, "currency": "USD"},
        )
        assert p3.status_code == 409
        assert p3.headers["content-type"].startswith("application/problem+json")

        # 3. API-key + Rate-limited Webhook receiver
        bad_secret = client.post(
            "/api/v1/webhooks/events",
            headers={"X-Webhook-Secret": "wrong-secret"},
            json={"event_id": "evt_0", "event_type": "invoice.paid"},
        )
        assert bad_secret.status_code == 401

        good_headers = {"X-Webhook-Secret": WEBHOOK_API_SECRET}
        assert (
            client.post(
                "/api/v1/webhooks/events",
                headers=good_headers,
                json={"event_id": "evt_1", "event_type": "invoice.paid"},
            ).status_code
            == 202
        )
        assert (
            client.post(
                "/api/v1/webhooks/events",
                headers=good_headers,
                json={"event_id": "evt_2", "event_type": "invoice.paid"},
            ).status_code
            == 202
        )
        throttled = client.post(
            "/api/v1/webhooks/events",
            headers=good_headers,
            json={"event_id": "evt_3", "event_type": "invoice.paid"},
        )
        assert throttled.status_code == 429
        assert "retry-after" in throttled.headers

        # 4. RFC 7807 validation error
        invalid = client.post("/api/v1/notes", json={"title": "x", "body": ""})
        assert invalid.status_code == 422
        assert invalid.headers["content-type"].startswith("application/problem+json")
        assert len(invalid.json()["errors"]) >= 2

    print("[PASS] 001_exercise_solutions_api verified notes cursor, idempotency, webhooks, and RFC 7807.")


if __name__ == "__main__":
    run_self_test()
