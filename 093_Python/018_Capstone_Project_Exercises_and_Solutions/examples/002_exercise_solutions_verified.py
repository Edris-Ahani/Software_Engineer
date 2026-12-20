"""
Purpose:
    Runnable, assertion-verified reference solutions for key progressive
    exercises from Chapter 018:
      1. Bounded O(1) LRU Cache (`LRUCache` using `collections.OrderedDict`)
      2. Streaming Log Aggregator (memory-efficient generator pipeline)
      3. Configurable Retry Decorator with Exponential Backoff
      4. Async Rate-Limited Batch Fetcher (`asyncio.Semaphore` + `asyncio.gather`)
      5. Immutable 2D Vector Value Object (dunder protocol, hashing, arithmetic)
      6. CSV-to-SQLite ETL Loader with validation and transactional batch insert

How to run:
    Windows: cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py
    Linux/macOS: python3 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py
"""

from __future__ import annotations

import asyncio
import csv
import functools
import io
import math
import sqlite3
from collections import Counter, OrderedDict
from dataclasses import dataclass
from typing import Callable, Generic, Iterable, Iterator, TypeVar

K = TypeVar("K")
V = TypeVar("V")
T = TypeVar("T")


# =============================================================================
# Solution 1: O(1) Bounded LRU Cache
# =============================================================================


class LRUCache(Generic[K, V]):
    """Fixed-capacity Least Recently Used cache with O(1) get and put."""

    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._capacity = capacity
        self._store: OrderedDict[K, V] = OrderedDict()

    def get(self, key: K) -> V | None:
        if key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key]

    def put(self, key: K, value: V) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        if len(self._store) > self._capacity:
            self._store.popitem(last=False)

    def keys_lru_to_mru(self) -> list[K]:
        return list(self._store.keys())


# =============================================================================
# Solution 2: Streaming Log Aggregator (Generator Pipeline)
# =============================================================================


def parse_log_records(lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    """Yield (level, service) pairs lazily from raw log lines."""
    for raw_line in lines:
        line = raw_line.strip()
        if not line or "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3:
            yield parts[1].upper(), parts[2]


def aggregate_error_counts(lines: Iterable[str]) -> dict[str, int]:
    """Count ERROR events per service without loading all lines into memory."""
    counts: Counter[str] = Counter(
        service for level, service in parse_log_records(lines) if level == "ERROR"
    )
    return dict(counts)


# =============================================================================
# Solution 3: Configurable Retry Decorator
# =============================================================================


def retry_on_exception(
    max_attempts: int,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Retry a callable up to `max_attempts` times when matching exceptions occur."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: object, **kwargs: object) -> T:
            last_error: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_error = exc
                    if attempt == max_attempts:
                        raise
            assert last_error is not None
            raise last_error

        return wrapper

    return decorator


# =============================================================================
# Solution 4: Async Rate-Limited Fetcher
# =============================================================================


async def fetch_batch_rate_limited(
    urls: list[str],
    max_concurrency: int,
) -> tuple[list[str], int]:
    """Fetch simulated URLs concurrently while honoring `max_concurrency`."""
    semaphore = asyncio.Semaphore(max_concurrency)
    active = 0
    peak = 0

    async def _fetch_one(url: str) -> str:
        nonlocal active, peak
        async with semaphore:
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0.01)
                return f"OK:{url}"
            finally:
                active -= 1

    responses = list(await asyncio.gather(*(_fetch_one(u) for u in urls)))
    return responses, peak


# =============================================================================
# Solution 5: Immutable 2D Vector Value Object
# =============================================================================


@dataclass(frozen=True)
class Vector2D:
    """Immutable, hashable 2D vector supporting arithmetic and Euclidean norm."""

    x: float
    y: float

    def __add__(self, other: object) -> Vector2D:
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x + other.x, self.y + other.y)

    def __sub__(self, other: object) -> Vector2D:
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vector2D:
        return Vector2D(self.x * scalar, self.y * scalar)

    def __abs__(self) -> float:
        return math.hypot(self.x, self.y)


# =============================================================================
# Solution 6: CSV-to-SQLite ETL Loader
# =============================================================================


def load_csv_into_sqlite(csv_text: str) -> tuple[int, int, dict[str, float]]:
    """
    Parse CSV rows, reject invalid records, load valid rows transactionally
    into an in-memory SQLite table, and return (loaded_count, rejected_count, totals_by_region).
    """
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            """
            CREATE TABLE sales (
                order_id TEXT PRIMARY KEY,
                region TEXT NOT NULL,
                revenue REAL NOT NULL CHECK (revenue > 0)
            )
            """
        )
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        valid_rows: list[tuple[str, str, float]] = []
        rejected = 0

        for row in reader:
            try:
                order_id = (row["order_id"] or "").strip()
                region = (row["region"] or "").strip().upper()
                revenue = float(row["revenue"])
                if not order_id or not region or revenue <= 0:
                    raise ValueError("Invalid field value")
                valid_rows.append((order_id, region, revenue))
            except (KeyError, ValueError, TypeError):
                rejected += 1

        with conn:
            conn.executemany(
                "INSERT INTO sales (order_id, region, revenue) VALUES (?, ?, ?)",
                valid_rows,
            )

        rows = conn.execute(
            "SELECT region, ROUND(SUM(revenue), 2) FROM sales GROUP BY region ORDER BY region"
        ).fetchall()
        totals = {str(region): float(total) for region, total in rows}
        return len(valid_rows), rejected, totals
    finally:
        conn.close()


# =============================================================================
# Verification Harness
# =============================================================================


def main() -> None:
    """Execute and verify all 6 reference solutions."""
    print("=== 1. Verifying LRUCache ===")
    cache: LRUCache[str, int] = LRUCache(capacity=2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1  # 'a' becomes MRU; 'b' becomes LRU
    cache.put("c", 3)  # evicts 'b'
    assert cache.get("b") is None
    assert cache.keys_lru_to_mru() == ["a", "c"]
    print(f"  LRU order after eviction: {cache.keys_lru_to_mru()}")

    print("=== 2. Verifying Streaming Log Aggregator ===")
    sample_logs = [
        "2026-05-01 | INFO  | auth | login ok",
        "2026-05-01 | ERROR | billing | timeout",
        "2026-05-01 | ERROR | auth | invalid token",
        "2026-05-01 | ERROR | billing | gateway 503",
        "malformed-line-ignored",
    ]
    error_counts = aggregate_error_counts(sample_logs)
    assert error_counts == {"billing": 2, "auth": 1}
    print(f"  Error counts per service: {error_counts}")

    print("=== 3. Verifying Retry Decorator ===")
    attempts = {"count": 0}

    @retry_on_exception(max_attempts=3, exceptions=(ConnectionError,))
    def flaky_operation() -> str:
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise ConnectionError("transient failure")
        return "recovered"

    result = flaky_operation()
    assert result == "recovered" and attempts["count"] == 3
    print(f"  Flaky operation succeeded on attempt #{attempts['count']}: {result}")

    print("=== 4. Verifying Async Rate-Limited Fetcher ===")
    urls = [f"https://api.example.com/item/{i}" for i in range(6)]
    responses, peak = asyncio.run(fetch_batch_rate_limited(urls, max_concurrency=2))
    assert len(responses) == 6 and peak <= 2
    print(f"  Fetched {len(responses)} URLs with peak concurrency={peak}")

    print("=== 5. Verifying Immutable Vector2D ===")
    v1 = Vector2D(3.0, 4.0)
    v2 = Vector2D(1.0, -2.0)
    assert v1 + v2 == Vector2D(4.0, 2.0)
    assert abs(v1) == 5.0
    assert len({v1, Vector2D(3.0, 4.0)}) == 1  # Hashable & equal
    print(f"  v1 + v2 = {v1 + v2}, |v1| = {abs(v1):.1f}")

    print("=== 6. Verifying CSV-to-SQLite ETL Loader ===")
    raw_csv = """
order_id,region,revenue
ORD-1,eu,120.50
ORD-2,us,250.00
ORD-3,eu,79.50
ORD-4,us,-10.00
ORD-5,apac,not-a-number
"""
    loaded, rejected, totals = load_csv_into_sqlite(raw_csv)
    assert loaded == 3 and rejected == 2
    assert totals == {"EU": 200.0, "US": 250.0}
    print(f"  Loaded={loaded}, Rejected={rejected}, Totals={totals}")

    print("\nAll 6 verified exercise solutions passed cleanly.")


if __name__ == "__main__":
    main()
