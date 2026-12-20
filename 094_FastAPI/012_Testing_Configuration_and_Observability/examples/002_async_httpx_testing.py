"""Chapter 012 - Example 002: Async Endpoint Testing with httpx.AsyncClient.

Demonstrates in-process asynchronous testing of FastAPI endpoints using
`httpx.AsyncClient` and `httpx.ASGITransport(app=app)`, including concurrent
requests via `asyncio.gather` and lifespan state initialization.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field


class JobCreate(BaseModel):
    """Input payload for submitting an asynchronous background job."""

    name: str = Field(min_length=2, max_length=80)
    priority: int = Field(default=5, ge=1, le=10)


class JobOut(BaseModel):
    """Serialized representation of a submitted job."""

    id: int
    name: str
    priority: int
    state: str


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize and clean up async application state."""
    application.state.jobs = {}
    application.state.next_id = 1
    application.state.lock = asyncio.Lock()
    try:
        yield
    finally:
        application.state.jobs.clear()


app = FastAPI(
    title="Async Job Queue API - HTTPX Testing Example",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post("/api/v1/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(payload: JobCreate, request: Request) -> JobOut:
    """Create a job safely under an asyncio.Lock to prevent ID race conditions."""
    await asyncio.sleep(0.01)
    async with request.app.state.lock:
        job_id = request.app.state.next_id
        request.app.state.next_id += 1
        job = JobOut(
            id=job_id,
            name=payload.name,
            priority=payload.priority,
            state="queued",
        )
        request.app.state.jobs[job_id] = job
    return job


@app.get("/api/v1/jobs", response_model=list[JobOut])
async def list_jobs(request: Request) -> list[JobOut]:
    """Return all queued jobs sorted by ascending ID."""
    return sorted(request.app.state.jobs.values(), key=lambda item: item.id)


@app.get("/api/v1/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: int, request: Request) -> JobOut:
    """Retrieve a single job by ID or return 404."""
    job = request.app.state.jobs.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} was not found.",
        )
    return job


async def run_async_self_test() -> None:
    """Exercise async endpoints concurrently through ASGI transport."""
    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            responses = await asyncio.gather(
                client.post("/api/v1/jobs", json={"name": "resize-images", "priority": 2}),
                client.post("/api/v1/jobs", json={"name": "send-digest", "priority": 7}),
                client.post("/api/v1/jobs", json={"name": "rebuild-index", "priority": 1}),
            )

            assert all(res.status_code == 201 for res in responses)
            created_ids = sorted(res.json()["id"] for res in responses)
            assert created_ids == [1, 2, 3], f"Unexpected IDs: {created_ids}"

            listed = await client.get("/api/v1/jobs")
            assert listed.status_code == 200
            assert len(listed.json()) == 3

            single = await client.get("/api/v1/jobs/2")
            assert single.status_code == 200
            assert single.json()["state"] == "queued"

            missing = await client.get("/api/v1/jobs/999")
            assert missing.status_code == 404

    print("[PASS] 002_async_httpx_testing verified concurrent ASGI requests.")


if __name__ == "__main__":
    asyncio.run(run_async_self_test())
