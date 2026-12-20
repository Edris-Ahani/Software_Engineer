# Chapter 015: Testing, Logging, and Debugging

**Language:** English | [Persian](./015_Testing_Logging_and_Debugging_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 014 — Concurrency, Parallelism, and Asyncio](../014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_English.md) | [Next: Chapter 016 — Standard Library and Database SQLite →](../016_Standard_Library_and_Database_SQLite/016_Standard_Library_and_Database_SQLite_English.md)

---

## 1. Automated Testing: `unittest`, Mocking, and `pytest`

Reliable software does not rely on manual print-and-pray checks. Python ships with **`unittest`** in the standard library (zero dependencies) and pairs seamlessly with **`pytest`** (the de-facto industry test runner).

### Structuring Clean Unit Tests (AAA Pattern)

Every well-written test follows **Arrange – Act – Assert**:
1. **Arrange**: Prepare input fixtures and isolate external dependencies (databases, payment APIs, clocks).
2. **Act**: Invoke the single behavior under test.
3. **Assert**: Verify the return value, raised exception, or collaborator interaction.

### Key `unittest` Features

- **`unittest.TestCase` lifecycle**: `setUp()` / `tearDown()` run before/after *each* test method; `setUpClass()` / `tearDownClass()` run once per class.
- **`self.subTest(...)`**: Runs table-driven parameterized checks inside a single test method without stopping at the first failing row.
- **`self.assertRaises(ValueError)`**: Verifies that invalid inputs trigger expected domain exceptions.
- **Dependency Isolation with `unittest.mock`**:
  - **`Mock()` / `MagicMock()`**: Replaces injected dependencies (such as a `PaymentGateway` Protocol) and lets you verify `assert_called_once_with(...)` or `assert_not_called()`.
  - **`@patch("module_where_used.symbol")`**: Temporarily replaces a module-level function or class during a test. **Golden rule of `patch`:** always patch the name *where it is looked up*, not where it was originally defined!

### How `pytest` Builds on the Same Principles

In real-world projects, **`pytest`** (installable via `pip install pytest`) can run existing `unittest.TestCase` suites directly while also allowing concise plain-function tests with native `assert`, `@pytest.mark.parametrize`, and dependency-injected fixtures:

```python
# pytest style (requires installing pytest)
import pytest


@pytest.mark.parametrize("price,discount,expected", [(1000, 10, 900), (500, 100, 0)])
def test_discount(price: int, discount: int, expected: int) -> None:
    assert calculate_discounted_price(price, discount) == expected
```

---

## 2. Production Logging with `logging` and `contextvars`

`print()` is acceptable for quick throwaway scripts, never for libraries or backend services. Python's standard **`logging`** module separates *what* happened (Logger), *where* it goes (Handler), *which* events pass (Level & Filter), and *how* it looks (Formatter).

### Architecture of Python `logging`

- **Hierarchical Loggers**: Naming loggers with dot-separated module paths (`logging.getLogger(__name__)` or `app.orders`, `app.payments`) forms a tree. Child loggers propagate records upward to parent handlers automatically.
- **Log Levels (Ascending Severity)**: `DEBUG (10)` < `INFO (20)` < `WARNING (30)` < `ERROR (40)` < `CRITICAL (50)`.
- **Library Rule**: Library code should create loggers (`logging.getLogger(__name__)`) and **never** configure handlers or call `logging.basicConfig()` globally; only the application entry point configures handlers and formatting.
- **Lazy Formatting**: Prefer `logger.info("Processed order %s for $%.2f", order_id, amount)` over eager f-strings in hot loops so string interpolation is skipped when the log level is disabled.
- **Structured JSON Logging + Correlation IDs**: In production microservices, plain text logs are painful to search. Subclassing `logging.Formatter` to emit single-line JSON and storing a per-request ID in **`contextvars.ContextVar`** ensures every log line across nested functions (and async tasks!) automatically carries the same `correlation_id`.
- **Exception Tracebacks**: Inside an `except` block, call `logger.exception("Payment failed")` (equivalent to `logger.error(..., exc_info=True)`) to capture the full stack trace cleanly.

---

## 3. Debugging Tools: `breakpoint()`, `pdb`, and `faulthandler`

When tests or logs aren't enough to pinpoint a subtle bug:

- **`breakpoint()` (Python 3.7+)**: Drops into Python's interactive debugger (`pdb`) at that exact line without manually importing `pdb`. You can disable all breakpoints in CI via `PYTHONBREAKPOINT=0`.
- **Essential `pdb` commands**:
  - `n` (next line), `s` (step into function), `c` (continue), `r` (return from current function)
  - `p expr` / `pp expr` (evaluate and pretty-print expression)
  - `l` (list source code), `w` (print call stack / where), `q` (quit)
- **`faulthandler`**: Dumps Python tracebacks for all threads on segfaults (`SIGSEGV`) or deadlocks (`faulthandler.dump_traceback_later(30)`).

---

## 4. Measuring Performance & Memory: `perf_counter`, `cProfile`, and `tracemalloc`

Never optimize blindly — **measure first**.

1. **Elapsed Wall Time (`time.perf_counter()`)**: Uses the highest-resolution monotonic clock available on the OS (immune to system clock adjustments). Never benchmark with `time.time()`.
2. **Function-Level CPU Profiling (`cProfile` + `pstats`)**: Records call counts, self time (`tottime`), and cumulative time including sub-calls (`cumtime`). You can run it programmatically (as in Example 003) or from the terminal:
   ```bash
   # Windows
   cmd /c py -3.12 -m cProfile -s cumulative my_script.py
   ```
3. **Heap Memory Profiling (`tracemalloc`)**: Tracks exact Python memory allocations (`current, peak = tracemalloc.get_traced_memory()`) and can take snapshots (`take_snapshot().compare_to(...)`) to hunt down memory leaks.

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_unittest_and_mocking.py](./examples/001_unittest_and_mocking.py)
- **Purpose:** Demonstrates a complete self-contained `unittest.TestCase` suite using `setUp`, `subTest`, `assertRaises`, dependency injection with `Mock`, and module patching with `@patch`.
- **Run (Windows):** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py`
- **Run (Linux/macOS):** `python3 015_Testing_Logging_and_Debugging/examples/001_unittest_and_mocking.py`
- **Input:** Built-in `BillingService` and 5 unit test methods.
- **Expected Output Summary:** Runs all 5 test methods verbosely (`Ran 5 tests ... OK`) and verifies 0 failures and 0 errors programmatically.
- **Limitations:** Runs tests inside a single file for portability; in multi-file projects, place tests in a `tests/` directory and run `py -3.12 -m unittest discover -s tests -v` or `pytest`.

### Example 002: [002_structured_logging_setup.py](./examples/002_structured_logging_setup.py)
- **Purpose:** Configures hierarchical loggers (`app.orders`, `app.payments`) with a custom JSON `logging.Formatter`, `StreamHandler`, log-level filtering, `contextvars` request correlation IDs, and `logger.exception` traceback capture.
- **Run (Windows):** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py`
- **Run (Linux/macOS):** `python3 015_Testing_Logging_and_Debugging/examples/002_structured_logging_setup.py`
- **Input:** Two simulated order requests (one high-value triggering a `WARNING`, one negative amount triggering `ERROR` with traceback).
- **Expected Output Summary:** Emits single-line valid JSON log objects containing `timestamp`, `level`, `logger`, `correlation_id`, `message`, structured fields, and formatted exception traceback for the failed order while filtering out `DEBUG` messages.
- **Limitations:** Logs to `stdout`; in production, consider `RotatingFileHandler` or shipping JSON stdout logs to a centralized collector (ELK, Loki, CloudWatch).

### Example 003: [003_profiling_time_and_memory.py](./examples/003_profiling_time_and_memory.py)
- **Purpose:** Compares an $O(n^2)$ vs $O(n)$ duplicate finder with `time.perf_counter()` and `cProfile` + `pstats`, then compares peak heap memory of a 100,000-item list comprehension vs a lazy generator expression using `tracemalloc`.
- **Run (Windows):** `cmd /c py -3.12 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py`
- **Run (Linux/macOS):** `python3 015_Testing_Logging_and_Debugging/examples/003_profiling_time_and_memory.py`
- **Input:** Generated integer datasets of 1,200 and 100,000 items.
- **Expected Output Summary:** Shows $O(n)$ beating $O(n^2)$ by >30x, prints top `cProfile` hotspots ordered by cumulative time, and shows the lazy generator using <1 KiB peak memory compared to ~3,900 KiB for the eager list.
- **Limitations:** `tracemalloc` tracks Python-level heap allocations only (not unmanaged memory allocated inside C extensions via raw `malloc`).

---

## 6. Common Mistakes & Pitfalls

1. **Patching the wrong module path with `@patch`**: If `service.py` does `from rates import fetch_rate`, you must patch `"service.fetch_rate"`, NOT `"rates.fetch_rate"`.
2. **Over-mocking implementation details**: Mocking internal private methods makes tests brittle to refactoring. Mock only external boundaries (network, DB, clock, filesystem).
3. **Duplicate log lines**: Calling `addHandler()` repeatedly on the same logger without clearing or guarding causes every log line to print 2x, 3x, or more; also remember child loggers propagate to the root logger unless `propagate = False`.
4. **Swallowing exceptions without tracebacks**: Writing `logger.error(f"Failed: {e}")` loses the stack trace! Use `logger.exception("Failed to process order")` inside `except` blocks.
5. **Benchmarking with `time.time()` instead of `time.perf_counter()`**: `time.time()` can jump backward on NTP sync and has coarser resolution on Windows.
6. **Leaving `breakpoint()` in committed code**: Always remove debug breakpoints or run CI with `PYTHONBREAKPOINT=0`.

---

## 7. Mini Practice Exercises

1. **Testing Time-Dependent Logic:** Write a `TokenValidator` class that accepts an injectable `clock: Callable[[], float]` (defaulting to `time.time`) and rejects tokens older than 60 seconds. Write `unittest` tests verifying valid and expired tokens deterministically without calling `time.sleep()`.
2. **Log Level Filter & File Handler:** Extend Example 002 to attach a second `logging.FileHandler` (inside `tempfile.TemporaryDirectory`) configured at level `WARNING` so `stdout` receives `INFO+` while the file captures only `WARNING+` and `ERROR` JSON lines.
3. **Memory Snapshot Diff:** Write a small script using `tracemalloc.take_snapshot()` before and after appending 50,000 strings to a list, then call `snapshot2.compare_to(snapshot1, "lineno")` and print the top 3 allocating lines.
