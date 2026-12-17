# Chapter 003: Python for Data Engineering

[Persian Version](003_Python_for_Data_Engineering_Persian.md) | [Course Index](../README_English.md) | [Running Guide](../RUNNING_English.md)

---

## 1. Learning Objectives and Prerequisites

By the end of this chapter, you will be able to:

- Build constant-memory streaming data pipelines in Python using **lazy generators (`yield`)** and **bounded batching/chunking**.
- Model strict, self-documenting data contracts using **`@dataclass(frozen=True, slots=True)`** and static type annotations.
- Scale I/O-bound ingestion (REST APIs, object storage, async DB drivers) using **`asyncio`** with bounded concurrency (`asyncio.Semaphore`).
- Implement production reliability primitives: **structured JSON logging**, **exponential backoff with full jitter**, and **idempotent workers**.
- Profile heap allocations (`tracemalloc`) and write deterministic unit tests with `unittest`/`pytest`.

**Prerequisites:** Completion of [Chapter 002](../002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_English.md) and intermediate Python fluency.

Runnable reference in this repository: [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py)

---

## 2. Core Concepts and Execution Architecture

### 2.1 Constant-Memory Streaming Pipeline Topology

Loading a 20 GB NDJSON or CSV export into a Python `list` or `pandas.DataFrame` triggers an Out-Of-Memory (OOM) crash in containerized workers. Streaming pipelines pull one record at a time through chained generators and flush in fixed-size batches to amortize network/database I/O.

```text
+------------------+    yield row     +------------------+    yield valid   +------------------+   batch[500]   +------------------+
| Source Reader    | ---------------> | Schema Parser &  | ---------------> | Chunked Batcher  | -------------> | Idempotent Sink  |
| (File/S3/HTTP)   |   O(1) RAM       | Validator        |   O(1) RAM       | (Bounded Buffer) |  O(batch_size) | (DB / Warehouse) |
+------------------+                  +--------+---------+                  +------------------+                +------------------+
                                               | invalid payload
                                               v
                                      +------------------+
                                      | Dead Letter File |
                                      | / Quarantine DLQ |
                                      +------------------+
```

### 2.2 Concurrency Model Selection in Python

| Workload Type | Bottleneck | Recommended Python Concurrency Model | Notes & Pitfalls |
| :--- | :--- | :--- | :--- |
| **API / S3 / Network Ingestion** | Socket & network latency | `asyncio` + `aiohttp` / `httpx` + `Semaphore` | Avoid blocking calls (e.g., `time.sleep`, sync `requests`) inside the event loop |
| **Legacy Sync SDK / DB Drivers** | Blocking C/socket I/O | `concurrent.futures.ThreadPoolExecutor` | Tune `max_workers` carefully to avoid exhausting DB connection pools |
| **Heavy JSON/Parquet/Crypto Parsing** | CPU & Python GIL | `ProcessPoolExecutor` or Rust/C engines (Polars, PyArrow, DuckDB) | Multiprocessing carries pickle serialization and memory duplication overhead |
| **Single-Stream File Transformation** | Disk & memory | Lazy generators (`yield`) + `itertools.islice` | Near-zero memory footprint (`O(1)` per record or `O(B)` per batch) |

---

## 3. Production Patterns and Code Examples

### 3.1 Lazy Generators, Slots Dataclasses, Chunking, and Structured Logging

```python
from __future__ import annotations

import itertools
import json
import logging
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import TypeVar

T = TypeVar("T")


class JsonFormatter(logging.Formatter):
    """Emit single-line JSON logs compatible with Loki, Datadog, and ELK."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if hasattr(record, "extra_fields"):
            payload.update(record.extra_fields)
        return json.dumps(payload, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class OrderEvent:
    event_id: str
    customer_id: str
    amount: Decimal
    currency: str


def stream_ndjson(file_path: str) -> Iterator[dict[str, object]]:
    """Read newline-delimited JSON lazily with O(1) memory."""
    with open(file_path, "r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                yield json.loads(stripped)


def chunked(iterable: Iterable[T], batch_size: int) -> Iterator[list[T]]:
    """Group any lazy iterable into bounded batches of size batch_size."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    iterator = iter(iterable)
    while batch := list(itertools.islice(iterator, batch_size)):
        yield batch
```

### 3.2 Async I/O Ingestion with Bounded Concurrency, Exponential Backoff, and Jitter

Unbounded `asyncio.gather` across 10,000 URLs will overwhelm upstream APIs and exhaust file descriptors. Combine `asyncio.Semaphore` with **full jitter** retries so failing workers do not synchronize into a thundering herd.

```python
import asyncio
import random
from collections.abc import Awaitable, Callable


async def retry_with_jitter(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 5,
    base_delay_sec: float = 0.25,
    max_delay_sec: float = 10.0,
) -> T:
    """Retry transient failures using exponential backoff with full jitter."""
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation()
        except (TimeoutError, ConnectionError) as exc:
            if attempt == max_attempts:
                raise
            ceiling = min(max_delay_sec, base_delay_sec * (2 ** (attempt - 1)))
            sleep_sec = random.uniform(0.0, ceiling)
            await asyncio.sleep(sleep_sec)
    raise RuntimeError("Unreachable retry loop termination")


async def fetch_all_bounded(
    endpoints: list[str],
    fetch_fn: Callable[[str], Awaitable[dict[str, object]]],
    max_concurrency: int = 16,
) -> list[dict[str, object]]:
    """Fetch many endpoints concurrently while enforcing an upper concurrency cap."""
    semaphore = asyncio.Semaphore(max_concurrency)

    async def bounded_worker(url: str) -> dict[str, object]:
        async with semaphore:
            return await retry_with_jitter(lambda: fetch_fn(url))

    return await asyncio.gather(*(bounded_worker(url) for url in endpoints))
```

### 3.3 Idempotent Workers and Memory Profiling

An **idempotent worker** produces the exact same target state whether executed once or retried five times after a network timeout. Achieve idempotency by computing a deterministic key (e.g., `event_id` or `sha256(natural_key)`), deduplicating within batches, and writing via sink `UPSERT` or atomic partition swap.

```python
import tracemalloc


def profile_pipeline_step(fn: Callable[[], int]) -> tuple[int, float]:
    """Measure peak Python heap allocation in MiB for a pipeline step."""
    tracemalloc.start()
    try:
        processed_count = fn()
        _, peak_bytes = tracemalloc.get_traced_memory()
        return processed_count, peak_bytes / (1024 * 1024)
    finally:
        tracemalloc.stop()
```

### 3.4 Deterministic Testing with `unittest` / `pytest`

Test transformation logic purely in memory without touching live cloud services. Inject clock functions, fake sinks, and malformed records to verify quarantine routing and idempotency.

```python
import unittest


class TestChunkedBatching(unittest.TestCase):
    def test_chunked_preserves_order_and_remainder(self) -> None:
        result = list(chunked(range(7), batch_size=3))
        self.assertEqual(result, [[0, 1, 2], [3, 4, 5], [6]])

    def test_chunked_rejects_non_positive_size(self) -> None:
        with self.assertRaises(ValueError):
            list(chunked(range(3), batch_size=0))
```

---

## 4. Common Mistakes and Pitfalls

1. **Materializing Generators Accidentally:** Wrapping a generator in `list(stream_ndjson(...))` or `len(records)` destroys constant-memory guarantees and causes sudden OOM kills in production.
2. **Using `float` for Monetary Values:** Binary floating-point math produces rounding drift (`0.1 + 0.2 != 0.3`). Always parse financial amounts into `Decimal` or integer minor units (`cents`).
3. **Retrying Non-Transient Errors:** Retrying HTTP `400 Bad Request` or `401 Unauthorized` wastes compute and masks bugs. Only retry transient failures (`429`, `502`, `503`, `504`, socket timeouts).
4. **Blocking the `asyncio` Event Loop:** Calling synchronous `requests.get()` or CPU-heavy `gzip.decompress()` inside an `async def` stalls all concurrent coroutines; offload blocking work via `asyncio.to_thread()`.
5. **Unstructured `print()` Debugging:** Plain text logs break automated log parsing, correlation IDs, and alert aggregation in Kubernetes.

---

## 5. Hands-On Exercise: Streaming ETL with Quarantine and Memory Verification

Run and extend the repository's standalone ETL example:

```bash
python examples/001_etl_pipeline_and_data_quality.py
```

On Windows automated shells:

```powershell
cmd /c python examples/001_etl_pipeline_and_data_quality.py
```

**Your Task:**
1. Inspect [../examples/001_etl_pipeline_and_data_quality.py](../examples/001_etl_pipeline_and_data_quality.py) and trace how valid records, duplicate keys, and malformed payloads are separated.
2. Wrap the ingestion stage with `tracemalloc` and generate 100,000 synthetic NDJSON rows streamed via a generator in batches of 1,000.
3. Add a `unittest` test suite covering: (a) duplicate `event_id` idempotency, (b) negative amount rejection into the quarantine sink, and (c) batch remainder handling.

**Acceptance Criteria:**
- Peak memory allocation stays flat (`< 15 MiB`) regardless of whether input is 10,000 or 100,000 rows.
- Running the pipeline twice on the same input produces identical final record counts.
- All unit tests pass via `python -m unittest`.

---

## 6. Official Documentation and References

- [Python `itertools` & Generator Recipes](https://docs.python.org/3/library/itertools.html)
- [Python `dataclasses` Documentation](https://docs.python.org/3/library/dataclasses.html)
- [Python `asyncio` Synchronization Primitives](https://docs.python.org/3/library/asyncio-sync.html)
- [Python `tracemalloc` Memory Profiling](https://docs.python.org/3/library/tracemalloc.html)
- [AWS Architecture Blog — Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)

---

**Navigation:** [Previous: Chapter 002 — Environment and Tooling Setup](../002_Environment_and_Tooling_Setup/002_Environment_and_Tooling_Setup_English.md) | [Next: Chapter 004 — Analytical SQL Deep Dive](../004_Analytical_SQL_Deep_Dive/004_Analytical_SQL_Deep_Dive_English.md)
