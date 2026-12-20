"""
Purpose:
    Demonstrate cooperative concurrency with `asyncio`, compatible with both
    Python 3.10 and Python 3.12.

Concepts demonstrated:
    - Coroutines (`async def` / `await`) and concurrent scheduling with `asyncio.gather`
    - Bounding concurrency with `asyncio.Semaphore` to protect downstream services
    - Enforcing per-operation deadlines with `asyncio.wait_for` and handling `asyncio.TimeoutError`
    - Offloading blocking synchronous work to a worker thread with `asyncio.to_thread`

How to run:
    Windows: cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py
    Linux/macOS: python3 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class FetchResult:
    """Result record returned by a simulated asynchronous API call."""

    endpoint: str
    status: str
    latency_ms: float


async def fetch_with_limit(
    endpoint: str,
    simulated_delay: float,
    semaphore: asyncio.Semaphore,
    active_tracker: dict[str, int],
) -> FetchResult:
    """Simulate an async HTTP request bounded by a Semaphore."""
    start = time.perf_counter()
    async with semaphore:
        active_tracker["current"] += 1
        active_tracker["peak"] = max(active_tracker["peak"], active_tracker["current"])
        try:
            await asyncio.sleep(simulated_delay)
            elapsed_ms = (time.perf_counter() - start) * 1000
            return FetchResult(endpoint=endpoint, status="200 OK", latency_ms=elapsed_ms)
        finally:
            active_tracker["current"] -= 1


async def fetch_with_timeout(endpoint: str, simulated_delay: float, timeout_s: float) -> FetchResult:
    """Wrap an async operation with a strict timeout deadline."""
    start = time.perf_counter()

    async def _call() -> FetchResult:
        await asyncio.sleep(simulated_delay)
        elapsed_ms = (time.perf_counter() - start) * 1000
        return FetchResult(endpoint=endpoint, status="200 OK", latency_ms=elapsed_ms)

    try:
        return await asyncio.wait_for(_call(), timeout=timeout_s)
    except asyncio.TimeoutError:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return FetchResult(endpoint=endpoint, status="TIMEOUT", latency_ms=elapsed_ms)


def blocking_legacy_disk_read(filename: str) -> str:
    """Simulate a synchronous, blocking library call that must not block the event loop."""
    time.sleep(0.05)
    return f"loaded-bytes-from:{filename}"


async def run_async_demos() -> None:
    """Orchestrate semaphore, timeout, and thread-offloading demonstrations."""
    print("=== 1. Bounded Concurrency with asyncio.Semaphore + asyncio.gather ===")
    max_concurrent = 2
    semaphore = asyncio.Semaphore(max_concurrent)
    tracker = {"current": 0, "peak": 0}

    endpoints = [
        ("/users", 0.04),
        ("/orders", 0.05),
        ("/products", 0.03),
        ("/reviews", 0.04),
        ("/metrics", 0.03),
    ]
    start = time.perf_counter()
    results = await asyncio.gather(
        *(fetch_with_limit(ep, delay, semaphore, tracker) for ep, delay in endpoints)
    )
    total_wall = time.perf_counter() - start

    for res in results:
        print(f"  {res.endpoint:10s} -> {res.status} ({res.latency_ms:.1f} ms)")
    print(f"Peak active coroutines: {tracker['peak']} (limit={max_concurrent})")
    print(f"Total wall time: {total_wall:.3f}s")
    assert tracker["peak"] <= max_concurrent
    assert len(results) == len(endpoints)

    print("\n=== 2. Enforcing Deadlines with asyncio.wait_for ===")
    fast_res, slow_res = await asyncio.gather(
        fetch_with_timeout("/health", simulated_delay=0.02, timeout_s=0.08),
        fetch_with_timeout("/slow-report", simulated_delay=0.25, timeout_s=0.05),
    )
    print(f"  {fast_res.endpoint:12s} -> {fast_res.status} ({fast_res.latency_ms:.1f} ms)")
    print(f"  {slow_res.endpoint:12s} -> {slow_res.status} ({slow_res.latency_ms:.1f} ms)")
    assert fast_res.status == "200 OK"
    assert slow_res.status == "TIMEOUT"

    print("\n=== 3. Offloading Blocking I/O with asyncio.to_thread ===")
    start_offload = time.perf_counter()
    disk_a, disk_b = await asyncio.gather(
        asyncio.to_thread(blocking_legacy_disk_read, "config.json"),
        asyncio.to_thread(blocking_legacy_disk_read, "schema.json"),
    )
    offload_wall = time.perf_counter() - start_offload
    print(f"  Offloaded results: {disk_a}, {disk_b}")
    print(f"  Two 50ms blocking calls completed concurrently in {offload_wall:.3f}s")
    assert disk_a == "loaded-bytes-from:config.json"
    assert disk_b == "loaded-bytes-from:schema.json"
    print("\nAll asyncio demonstrations passed successfully.")


def main() -> None:
    """Entry point running the asyncio event loop."""
    asyncio.run(run_async_demos())


if __name__ == "__main__":
    main()
