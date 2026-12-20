"""
Example 003: Streaming Large Event Feeds with Newline-Delimited JSON (NDJSON).

Demonstrates:
1. Streaming potentially large datasets incrementally using `StreamingResponse`
   with `media_type="application/x-ndjson"` so server memory stays O(1) instead
   of buffering an entire JSON array in RAM.
2. Consuming the stream line-by-line on the client using `client.stream(...)`
   and `response.iter_lines()`.
3. Highlighting why NDJSON excels for log exports, ETL pipelines, and AI/analytics
   event feeds compared to monolithic JSON arrays.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

app = FastAPI(title="NDJSON Streaming Response Demo")


@app.get("/streams/telemetry")
async def stream_telemetry_ndjson(
    count: int = Query(default=25, ge=1, le=10_000),
    sensor: str = Query(default="gpu-node-01"),
) -> StreamingResponse:
    """Stream telemetry records incrementally as newline-delimited JSON objects."""

    async def ndjson_generator() -> AsyncIterator[bytes]:
        for seq in range(1, count + 1):
            record = {
                "seq": seq,
                "sensor": sensor,
                "temperature_c": round(48.0 + (seq % 10) * 0.4, 2),
                "utilization_pct": min(100, 30 + (seq * 3) % 70),
            }
            yield (json.dumps(record, separators=(",", ":")) + "\n").encode("utf-8")
            if seq % 10 == 0:
                # Yield control periodically so other concurrent requests stay responsive.
                await asyncio.sleep(0)

    return StreamingResponse(
        ndjson_generator(),
        media_type="application/x-ndjson",
        headers={"X-Stream-Format": "ndjson"},
    )


if __name__ == "__main__":
    with TestClient(app) as client:
        records: list[dict[str, object]] = []
        with client.stream(
            "GET",
            "/streams/telemetry",
            params={"count": 50, "sensor": "cluster-west-3"},
        ) as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("application/x-ndjson")
            assert response.headers["x-stream-format"] == "ndjson"

            for line in response.iter_lines():
                if line:
                    records.append(json.loads(line))

        print(f"Streamed {len(records)} NDJSON records.")
        print("First record ->", records[0])
        print("Last record  ->", records[-1])

        assert len(records) == 50
        assert records[0]["seq"] == 1
        assert records[0]["sensor"] == "cluster-west-3"
        assert records[-1]["seq"] == 50

    print("All NDJSON StreamingResponse assertions passed.")
