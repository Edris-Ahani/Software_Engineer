# Chapter 018: Capstone Project, Progressive Exercises, Model Solutions, and Troubleshooting

**Language:** English | [Persian](./018_Capstone_Project_Exercises_and_Solutions_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 017 — Python Internals, Memory, and Performance](../017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_English.md)

---

## 1. Capstone Project: Clean Architecture Expense & Budget Tracker

The capstone script ([001_capstone_expense_tracker.py](./examples/001_capstone_expense_tracker.py)) brings together concepts from across the entire Python curriculum into a cohesive, zero-dependency, production-inspired application.

### Architectural Overview (Dependency Inversion & Clean Separation)

```text
+-----------------------------------------------------------------+
| 4. End-to-End Verification / Entry Point (main)                 |
|    Wires SqliteExpenseRepository -> ExpenseService              |
+-----------------------------------------------------------------+
                              |
                              v
+-----------------------------------------------------------------+
| 3. Application Layer (ExpenseService)                           |
|    Validation, Decimal->cents parsing, budget alerts, analytics,|
|    JSON report export. Depends ONLY on ExpenseRepository!       |
+-----------------------------------------------------------------+
                              |
                              v
+-----------------------------------------------------------------+
| 1. Domain Layer (Zero Infrastructure Imports)                   |
|    Expense, BudgetStatus, MonthlyReport (frozen dataclasses)    |
|    ExpenseTrackerError, ValidationError                         |
|    ExpenseRepository (typing.Protocol)                          |
+-----------------------------------------------------------------+
                              ^
                              | implements structurally
+-----------------------------------------------------------------+
| 2. Infrastructure Layer (SqliteExpenseRepository)               |
|    Parameterized SQLite queries, CHECK constraints, indexes,    |
|    ON CONFLICT UPSERT, atomic `with self._conn:` transactions   |
+-----------------------------------------------------------------+
```

### Key Engineering Decisions Demonstrated

1. **No Floating-Point Money Bugs**: All monetary inputs are parsed with `decimal.Decimal` and persisted as exact integer `amount_cents`, eliminating classic binary float drift (`0.1 + 0.2 != 0.3`).
2. **Immutable Domain Entities**: `Expense`, `BudgetStatus`, and `MonthlyReport` use `@dataclass(frozen=True)`, preventing accidental mutation across layers.
3. **Structural Dependency Injection**: `ExpenseService` accepts `repository: ExpenseRepository` (a `typing.Protocol`). You can swap `SqliteExpenseRepository` for an in-memory dictionary repository in unit tests without modifying a single line of business logic.
4. **Database Integrity**: SQLite enforces `CHECK (amount_cents > 0)`, composite primary key `(month, category)` on `budgets` with atomic `ON CONFLICT ... DO UPDATE`, and an index on `expense_date`.
5. **Zero Leftover Artifacts**: The verification run executes inside `tempfile.TemporaryDirectory`, creating a real SQLite file and JSON report, verifying every assertion, and automatically deleting all temporary files upon exit.

---

## 2. Twelve Progressive Exercises (Beginner → Senior)

Attempt each exercise on your own before reading the model solutions in Section 3. Six of the intermediate-to-senior exercises are also packaged as assertion-verified runnable code in [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py).

### Tier 1: Fundamentals (Beginner)
1. **Temperature Converter with Validation:** Write `celsius_to_fahrenheit(c: float) -> float` that rejects temperatures below absolute zero (`-273.15°C`) with a `ValueError`.
2. **Word Frequency Normalizer:** Given a multi-line string containing punctuation and mixed casing, return the top 3 most frequent words (lowercased, punctuation stripped) sorted by count descending, then alphabetically.
3. **Safe Nested Dictionary Lookup:** Write `deep_get(data: dict, keys: list[str], default=None)` that traverses nested dictionaries safely without raising `KeyError` or `TypeError`.
4. **Chunked List Batcher:** Write a generator `chunked(items: Sequence[T], size: int) -> Iterator[Sequence[T]]` that yields slices of length `size` (with the final slice possibly shorter) and validates `size >= 1`.

### Tier 2: Intermediate Python
5. **Immutable 2D Vector Value Object (`Vector2D`):** Implement a frozen, hashable 2D vector supporting `+`, `-`, scalar `*`, and `abs(v)` (Euclidean norm) while returning `NotImplemented` for unsupported operand types. *(Verified in Example 002)*
6. **Streaming Log Aggregator:** Given an arbitrarily large iterable of lines formatted `TIMESTAMP | LEVEL | SERVICE | MESSAGE`, count `ERROR` occurrences per service lazily using generators so peak memory stays $O(\text{unique services})$. *(Verified in Example 002)*
7. **Configurable Retry Decorator:** Write `@retry_on_exception(max_attempts, exceptions=(Exception,))` preserving wrapped function metadata via `functools.wraps` and re-raising the final exception after exhausting attempts. *(Verified in Example 002)*
8. **Context Manager Timer:** Implement a reusable context manager `measured_block(label: str)` (via `@contextlib.contextmanager`) that measures elapsed wall time using `time.perf_counter()` even when an exception occurs inside the `with` block.

### Tier 3: Senior & Systems Engineering
9. **$O(1)$ Bounded LRU Cache (`LRUCache[K, V]`):** Build a generic fixed-capacity Least Recently Used cache supporting $O(1)$ `get(key)` and `put(key, value)` using `collections.OrderedDict`. *(Verified in Example 002)*
10. **Async Rate-Limited Batch Fetcher:** Write `async def fetch_batch_rate_limited(urls: list[str], max_concurrency: int)` using `asyncio.Semaphore` and `asyncio.gather` so no more than `max_concurrency` coroutines execute simultaneously. *(Verified in Example 002)*
11. **CSV-to-SQLite Transactional ETL Loader:** Parse CSV sales records, filter out invalid/negative rows, insert valid rows atomically via `executemany`, and aggregate revenue per region using SQL `GROUP BY`. *(Verified in Example 002)*
12. **Thread-Safe TTL Cache:** Design a thread-safe in-memory cache (`TTLCache`) using `threading.RLock` and an injectable monotonic clock (`time.monotonic`) that expires entries automatically after `ttl_seconds` without spawning background threads.

---

## 3. Complete Model Solutions (Exercises 1–12)

### Solution 1: Temperature Converter
```python
def celsius_to_fahrenheit(c: float) -> float:
    if c < -273.15:
        raise ValueError("Temperature cannot be below absolute zero (-273.15 C)")
    return round((c * 9 / 5) + 32, 2)
```

### Solution 2: Word Frequency Normalizer
```python
import re
from collections import Counter


def top_words(text: str, limit: int = 3) -> list[tuple[str, int]]:
    tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    counts = Counter(tokens)
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
```

### Solution 3: Safe Nested Dictionary Lookup
```python
from typing import Any


def deep_get(data: dict[str, Any], keys: list[str], default: Any = None) -> Any:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current
```

### Solution 4: Chunked List Batcher
```python
from typing import Iterator, Sequence, TypeVar

T = TypeVar("T")


def chunked(items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    if size < 1:
        raise ValueError("Chunk size must be >= 1")
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]
```

### Solution 5: Immutable `Vector2D` *(Runnable in Example 002)*
```python
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Vector2D:
    x: float
    y: float

    def __add__(self, other: object) -> "Vector2D":
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x + other.x, self.y + other.y)

    def __sub__(self, other: object) -> "Vector2D":
        if not isinstance(other, Vector2D):
            return NotImplemented
        return Vector2D(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> "Vector2D":
        return Vector2D(self.x * scalar, self.y * scalar)

    def __abs__(self) -> float:
        return math.hypot(self.x, self.y)
```

### Solution 6: Streaming Log Aggregator *(Runnable in Example 002)*
```python
from collections import Counter
from typing import Iterable, Iterator


def parse_log_records(lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    for raw_line in lines:
        line = raw_line.strip()
        if not line or "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3:
            yield parts[1].upper(), parts[2]


def aggregate_error_counts(lines: Iterable[str]) -> dict[str, int]:
    return dict(Counter(svc for lvl, svc in parse_log_records(lines) if lvl == "ERROR"))
```

### Solution 7: Configurable Retry Decorator *(Runnable in Example 002)*
```python
import functools
from typing import Callable, TypeVar

T = TypeVar("T")


def retry_on_exception(
    max_attempts: int,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: object, **kwargs: object) -> T:
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == max_attempts:
                        raise
            raise RuntimeError("Unreachable")

        return wrapper

    return decorator
```

### Solution 8: Context Manager Timer
```python
import contextlib
import time
from typing import Iterator


@contextlib.contextmanager
def measured_block(label: str) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"[{label}] elapsed: {elapsed_ms:.2f} ms")
```

### Solution 9: $O(1)$ Bounded LRU Cache *(Runnable in Example 002)*
```python
from collections import OrderedDict
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class LRUCache(Generic[K, V]):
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
```

### Solution 10: Async Rate-Limited Batch Fetcher *(Runnable in Example 002)*
```python
import asyncio


async def fetch_batch_rate_limited(urls: list[str], max_concurrency: int) -> list[str]:
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _fetch_one(url: str) -> str:
        async with semaphore:
            await asyncio.sleep(0.01)
            return f"OK:{url}"

    return list(await asyncio.gather(*(_fetch_one(u) for u in urls)))
```

### Solution 11: CSV-to-SQLite Transactional ETL Loader *(Runnable in Example 002)*
See the full implementation (`load_csv_into_sqlite`) in [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py), which streams rows with `csv.DictReader`, separates valid from malformed rows, bulk-inserts transactionally with `conn.executemany`, and aggregates totals per region via SQL `GROUP BY`.

### Solution 12: Thread-Safe TTL Cache
```python
import threading
import time
from typing import Callable, Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class TTLCache(Generic[K, V]):
    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.RLock()
        self._data: dict[K, tuple[V, float]] = {}

    def set(self, key: K, value: V) -> None:
        with self._lock:
            self._data[key] = (value, self._clock() + self._ttl)

    def get(self, key: K) -> V | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if self._clock() >= expires_at:
                del self._data[key]
                return None
            return value
```

---

## 4. Runnable Examples

Both scripts use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_capstone_expense_tracker.py](./examples/001_capstone_expense_tracker.py)
- **Purpose:** Runs the complete Clean Architecture Expense & Budget Tracker (Domain + SQLite Repository + Service Layer + JSON Export) with automated assertions inside a self-cleaning temporary directory.
- **Run (Windows):** `cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py`
- **Run (Linux/macOS):** `python3 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py`
- **Input:** Built-in May/June 2026 expenses and category budgets (`food`, `cloud`, `transport`).
- **Expected Output Summary:** Persists 6 expenses, rejects a negative expense with `ValidationError`, computes May 2026 total (`$561.50` across 5 May entries, excluding June), emits `OVER BUDGET [cloud]` and `HIGH USAGE [food]` alerts, writes and verifies valid JSON, and auto-cleans temp files.
- **Limitations:** Runs as a single-file module for effortless execution; in a production repository, split Domain, Infrastructure, Service, and CLI layers into separate files under `src/expense_tracker/`.

### Example 002: [002_exercise_solutions_verified.py](./examples/002_exercise_solutions_verified.py)
- **Purpose:** Executes and verifies 6 complete reference solutions (`LRUCache`, streaming log aggregator, retry decorator, async rate-limited fetcher, immutable `Vector2D`, and CSV-to-SQLite ETL loader).
- **Run (Windows):** `cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py`
- **Run (Linux/macOS):** `python3 018_Capstone_Project_Exercises_and_Solutions/examples/002_exercise_solutions_verified.py`
- **Input:** Self-contained test vectors and sample CSV/log strings.
- **Expected Output Summary:** Confirms LRU eviction order `['a', 'c']`, error counts `{'billing': 2, 'auth': 1}`, retry recovery on attempt #3, async peak concurrency `<= 2`, vector math `|Vector2D(3, 4)| == 5.0`, and ETL counts (`Loaded=3, Rejected=2, Totals={'EU': 200.0, 'US': 250.0}`).
- **Limitations:** Uses compact sample datasets so verification finishes in well under 1 second.

---

## 5. Comprehensive Python Troubleshooting Guide

| Symptom / Error | Root Cause | Concrete Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named '...'` | Wrong virtualenv active, or running a file inside a package directly instead of using `-m`. | Activate `.venv` (`py -m pip list`) and invoke packages via `python -m my_pkg.module`. |
| `UnicodeDecodeError: 'charmap' codec can't decode...` (Windows) | Windows defaults `open()` to local code page (`cp1252`/`cp1256`) instead of UTF-8. | Always pass `encoding="utf-8"` explicitly to `open()`, `Path.read_text()`, and `write_text()`. |
| `TypeError: can't subtract offset-naive and offset-aware datetimes` | Mixing `datetime.now()` / `datetime.utcnow()` with `datetime.now(timezone.utc)`. | Standardize exclusively on timezone-aware UTC (`datetime.now(timezone.utc)`). |
| `RuntimeError: An attempt has been made to start a new process...` | Launching `multiprocessing` / `ProcessPoolExecutor` on Windows/macOS without an entry-point guard. | Wrap execution in `if __name__ == "__main__":` and keep worker functions top-level. |
| `sqlite3.OperationalError: database is locked` | Long-running open write transaction or concurrent writers without busy timeout / WAL mode. | Keep transactions short, set `sqlite3.connect(path, timeout=10.0)`, and enable `PRAGMA journal_mode = WAL;`. |
| `AttributeError: 'NoneType' object has no attribute '...'` | Calling a method on a function returning `None` (e.g., `list.sort()` returns `None`, or `dict.get()` missed). | Check `if value is not None:` and use static typing (`str | None`) + `mypy`/`pyright`. |
| Shared state unexpectedly leaks between calls (`def f(items=[]):`) | Mutable default argument evaluated once at function definition time. | Use `items: list[str] | None = None` and initialize `items = [] if items is None else items`. |
| Loop lambdas all return the final loop value (`[lambda: i for i in range(5)]`) | Closures capture variables by late-binding reference, not value. | Capture via default argument: `[lambda i=i: i for i in range(5)]`. |
| `asyncio` app freezes intermittently | Blocking I/O (`time.sleep`, `requests`) or heavy CPU work executed directly inside `async def`. | Replace with async libraries or offload via `await asyncio.to_thread(...)`. |
| `RecursionError: maximum recursion depth exceeded` | Missing base case or deep recursion (>1,000 frames) on a tree/graph. | Rewrite iteratively using an explicit stack (`list` or `deque`). |

---

## 6. Common Mistakes & Pitfalls in Capstone-Scale Projects

1. **Tightly coupling SQLite queries to business logic**: Makes unit testing slow and swapping databases painful. Keep SQL inside a dedicated Repository class behind a `Protocol`.
2. **Storing money as binary `float`**: Causes penny rounding errors (`19.99 + 0.01` edge cases). Always use `Decimal` or integer minor units (`amount_cents`).
3. **Mixing CLI printing (`print`) with service methods**: Return structured domain objects (`MonthlyReport`) from the service layer and let the CLI/API presentation layer format or serialize them.
4. **Skipping `encoding="utf-8"` on Windows file I/O**: Breaks whenever descriptions or JSON exports contain non-ASCII characters.
5. **Forgetting to close DB connections or clean temp files**: Always pair resource acquisition with `try / finally` or context managers (`with tempfile.TemporaryDirectory():`).
