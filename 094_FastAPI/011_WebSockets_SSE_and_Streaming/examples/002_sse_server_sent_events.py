"""
Example 002: Server-Sent Events (SSE) with Standard `id:`, `event:`, and `data:` Frames.

Demonstrates:
1. Streaming real-time server-to-client progress updates over standard HTTP using
   `text/event-stream` media type and `StreamingResponse`.
2. Formatting spec-compliant SSE frames (`id:`, `event:`, `data:`, terminated by
   a blank line `\\n\\n`), including `Last-Event-ID` resume support.
3. Disabling proxy buffering (`Cache-Control: no-cache`, `X-Accel-Buffering: no`)
   and checking `await request.is_disconnected()` inside the async generator.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, Header, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

app = FastAPI(title="Server-Sent Events (SSE) Demo")


def format_sse_frame(event_id: int, event_name: str, payload: dict[str, Any]) -> str:
    """Serialize one event into the W3C Server-Sent Events wire format."""
    data_json = json.dumps(payload, separators=(",", ":"))
    return f"id: {event_id}\nevent: {event_name}\ndata: {data_json}\n\n"


@app.get("/events/job/{job_id}")
async def stream_job_progress(
    job_id: str,
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Stream step-by-step job progress events via SSE with resume support."""
    resume_after = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0

    steps: list[tuple[int, str, dict[str, Any]]] = [
        (1, "progress", {"job_id": job_id, "step": "download", "percent": 25}),
        (2, "progress", {"job_id": job_id, "step": "transform", "percent": 60}),
        (3, "progress", {"job_id": job_id, "step": "verify", "percent": 90}),
        (4, "completed", {"job_id": job_id, "step": "done", "percent": 100}),
    ]

    async def event_generator() -> AsyncIterator[str]:
        for event_id, event_name, payload in steps:
            if event_id <= resume_after:
                continue
            if await request.is_disconnected():
                break
            await asyncio.sleep(0.005)
            yield format_sse_frame(event_id, event_name, payload)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def parse_sse_blocks(raw_body: str) -> list[dict[str, Any]]:
    """Parse raw SSE stream text into structured event dictionaries for verification."""
    events: list[dict[str, Any]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        parsed: dict[str, Any] = {}
        for line in block.splitlines():
            key, _, value = line.partition(":")
            value = value.strip()
            if key == "data":
                parsed["data"] = json.loads(value)
            else:
                parsed[key] = value
        events.append(parsed)
    return events


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Full SSE stream from event 1 to 4
        with client.stream("GET", "/events/job/build-42") as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            assert response.headers["cache-control"] == "no-cache"
            assert response.headers["x-accel-buffering"] == "no"
            full_text = "".join(response.iter_text())

        parsed_full = parse_sse_blocks(full_text)
        print("Full SSE events received ->", len(parsed_full))
        for ev in parsed_full:
            print("  frame ->", ev)

        assert len(parsed_full) == 4
        assert parsed_full[0]["id"] == "1"
        assert parsed_full[0]["event"] == "progress"
        assert parsed_full[-1]["id"] == "4"
        assert parsed_full[-1]["event"] == "completed"
        assert parsed_full[-1]["data"]["percent"] == 100

        # 2. Resume SSE stream using Last-Event-ID: 2 (should only emit events 3 & 4)
        with client.stream(
            "GET",
            "/events/job/build-42",
            headers={"Last-Event-ID": "2"},
        ) as resumed:
            assert resumed.status_code == 200
            resumed_text = "".join(resumed.iter_text())

        parsed_resumed = parse_sse_blocks(resumed_text)
        print("Resumed SSE events after Last-Event-ID=2 ->", [e["id"] for e in parsed_resumed])
        assert [e["id"] for e in parsed_resumed] == ["3", "4"]

    print("All Server-Sent Events assertions passed.")
