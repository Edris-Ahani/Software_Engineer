# Chapter 014: Concurrency, Parallelism, and Asyncio

**Language:** English | [Persian](./014_Concurrency_Parallelism_and_Asyncio_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 013 — Type Hints and Static Typing](../013_Type_Hints_and_Static_Typing/013_Type_Hints_and_Static_Typing_English.md) | [Next: Chapter 015 — Testing, Logging, and Debugging →](../015_Testing_Logging_and_Debugging/015_Testing_Logging_and_Debugging_English.md)

---

## 1. Concurrency vs. Parallelism & The CPython GIL

Before choosing a concurrency tool in Python, you must distinguish **what** your bottleneck is:

- **Concurrency** means structuring a program so multiple tasks make progress over overlapping time intervals (even on a single CPU core, by switching tasks while another waits on I/O).
- **Parallelism** means executing multiple instructions simultaneously on multiple physical CPU cores.

### The Global Interpreter Lock (GIL)

Standard CPython uses reference counting for memory management (covered in depth in Chapter 017). To keep internal C structures thread-safe without locking every single object, CPython protects Python bytecode execution with a single mutex called the **GIL (Global Interpreter Lock)**:

- Only **one thread** executes Python bytecode at a time within a single CPython process.
- **Crucially**, CPython **releases the GIL** during blocking I/O (network sockets, disk reads, `time.sleep()`) and inside many C-extension numeric operations (NumPy, zlib, hashing).
- Therefore, **threads speed up I/O-bound workloads**, but **do not speed up pure-Python CPU-bound loops**.
- *(Note: Starting experimentally in Python 3.13 via PEP 703, a "free-threaded" build removes the GIL, though standard builds still keep it enabled by default.)*

### Decision Matrix: Picking the Right Tool

| Workload Type | Best Python Tool | Why |
| --- | --- | --- |
| High-concurrency network I/O (hundreds to thousands of sockets, web APIs, scrapers) | **`asyncio`** | Single-threaded event loop; minimal memory overhead per coroutine; explicit suspension points (`await`). |
| Moderate I/O with blocking sync libraries (`requests`, legacy DB drivers, filesystem) | **`threading` / `ThreadPoolExecutor`** | Easy mental model; releases GIL during blocking calls; works with non-async libraries. |
| Pure-Python CPU-bound work (parsing, cryptography, image processing, math) | **`multiprocessing` / `ProcessPoolExecutor`** | Each worker runs its own Python interpreter and its own GIL across separate CPU cores. |

---

## 2. Multi-Threading: Locks, Queues, and `ThreadPoolExecutor`

### Race Conditions and `threading.Lock`

Even with the GIL, compound operations like reading a value, modifying it, and writing it back are **not atomic** — the OS scheduler can switch threads between bytecode instructions. Protecting shared mutable state requires a **`threading.Lock`** (always acquired via `with lock:` so exceptions cannot leave the lock stuck forever):

```python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self.value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self.value += 1
```

Other useful synchronization primitives in `threading`:
- `threading.RLock`: Re-entrant lock that the same thread can acquire multiple times.
- `threading.Event`: One-way signal flag (`set()`, `wait()`, `clear()`) for graceful shutdown.
- `threading.Semaphore`: Limits how many threads can enter a resource pool concurrently.

### Thread-Safe Coordination with `queue.Queue`

Instead of sharing mutable lists protected by manual locks, prefer passing messages through **`queue.Queue`**. It handles locking internally, supports backpressure (`maxsize`), and pairs cleanly with a `None` sentinel to shut down worker threads deterministically.

### High-Level Pools: `concurrent.futures.ThreadPoolExecutor`

Manually spawning and joining raw `Thread` objects is error-prone. `ThreadPoolExecutor` manages a fixed worker pool, propagates exceptions cleanly via `Future.result()`, and lets you stream completions as they arrive with `as_completed()`:

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

with ThreadPoolExecutor(max_workers=4) as executor:
    futures = [executor.submit(fetch_url, url) for url in urls]
    for fut in as_completed(futures):
        print(fut.result())
```

---

## 3. Cooperative Concurrency with `asyncio`

`asyncio` runs a single-threaded **event loop** that switches between coroutines whenever a coroutine hits `await` on an I/O operation (socket read, timer, async DB query).

### Core Building Blocks

1. **Coroutines (`async def` / `await`)**: Calling an `async def` function returns a coroutine object; it does not execute until awaited or scheduled as a `Task`.
2. **Entry Point (`asyncio.run(main())`)**: Creates a fresh event loop, runs the root coroutine, and closes the loop cleanly.
3. **Concurrent Fan-Out (`asyncio.gather`)**: Runs multiple awaitables concurrently and collects results in submission order (works identically on Python 3.10 and Python 3.12).
4. **Structured Concurrency (`asyncio.TaskGroup` — Python 3.11+)**: Automatically cancels sibling tasks if one raises an exception and bundles multiple failures into an `ExceptionGroup`:

```python
# Python 3.11+ structured concurrency pattern
async def fetch_all(urls: list[str]) -> list[str]:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(fetch_one(u)) for u in urls]
    return [t.result() for t in tasks]
```

*(Note: When targeting Python 3.10 compatibility, use `asyncio.gather` as demonstrated in Example 002.)*

### Backpressure, Timeouts, and Blocking Calls

- **Bounded Concurrency (`asyncio.Semaphore(n)`)**: Never launch 10,000 unbounded HTTP requests at once; guard them with `async with semaphore:` so at most `n` requests are in flight simultaneously.
- **Timeouts (`asyncio.wait_for(coro, timeout=...)`)**: Cancels slow operations and raises `asyncio.TimeoutError` (note: in Python 3.11+, `asyncio.TimeoutError` is an alias for built-in `TimeoutError`, and `asyncio.timeout(...)` context manager is also available).
- **Never block the event loop**: Calling `time.sleep()`, synchronous `requests.get()`, or heavy CPU code directly inside `async def` freezes **every** coroutine on the loop! Offload unavoidable blocking calls to a background thread pool via **`await asyncio.to_thread(blocking_fn, *args)`**.

---

## 4. True Parallelism with `multiprocessing` and `ProcessPoolExecutor`

To harness multiple CPU cores for pure-Python computation, spawn separate OS processes using **`concurrent.futures.ProcessPoolExecutor`**.

### Critical Platform Differences: `spawn` vs `fork`

- On **Windows** and **macOS**, Python uses the **`spawn`** start method: each child process starts a brand-new Python interpreter and **imports your script module from top to bottom**.
- If you launch a `ProcessPoolExecutor` at top level without `if __name__ == "__main__":`, every child process recursively spawns more children until the OS crashes (`RuntimeError: An attempt has been made to start a new process before the current process has finished its bootstrapping phase`).
- All worker functions and their arguments/return values must be **picklable** (top-level functions/classes, no local lambdas or unpicklable open file handles).
- **Overhead Awareness**: Creating processes and serializing data across process boundaries costs milliseconds to hundreds of milliseconds. Always chunk work into coarse-grained tasks so computation time outweighs IPC overhead.

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_threading_locks_and_pool.py](./examples/001_threading_locks_and_pool.py)
- **Purpose:** Contrasts an unsynchronized `UnsafeCounter` (losing updates due to a race condition) against a `threading.Lock`-protected `SafeCounter`, implements a thread-safe producer-consumer pipeline with `queue.Queue`, and executes concurrent simulated I/O with `ThreadPoolExecutor`.
- **Run (Windows):** `cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/001_threading_locks_and_pool.py`
- **Run (Linux/macOS):** `python3 014_Concurrency_Parallelism_and_Asyncio/examples/001_threading_locks_and_pool.py`
- **Input:** Built-in simulated workloads (5 threads × 20 increments, 6 queued jobs, 4 simulated service calls).
- **Expected Output Summary:** `UnsafeCounter` reports well below 100 (typically ~20–30) due to lost updates while `SafeCounter` hits exactly `100`; all 6 jobs are processed cleanly by 2 consumers; 4 concurrent calls totaling ~0.26s complete in ~0.08s wall time.
- **Limitations:** Exact `UnsafeCounter` final value varies slightly per run because thread scheduling is non-deterministic.

### Example 002: [002_asyncio_gather_semaphore_and_timeouts.py](./examples/002_asyncio_gather_semaphore_and_timeouts.py)
- **Purpose:** Demonstrates `asyncio.gather`, bounding active requests with `asyncio.Semaphore(2)`, enforcing per-request deadlines via `asyncio.wait_for`, and offloading blocking work via `asyncio.to_thread`.
- **Run (Windows):** `cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py`
- **Run (Linux/macOS):** `python3 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py`
- **Input:** Built-in simulated endpoint latencies.
- **Expected Output Summary:** Confirms peak active coroutines never exceeds `2`, fast endpoint returns `200 OK` while slow endpoint returns `TIMEOUT`, and two 50 ms blocking calls offloaded with `asyncio.to_thread` finish together in ~60 ms.
- **Limitations:** Uses `asyncio.gather` for 3.10/3.12 compatibility; in 3.11+ codebases, prefer `asyncio.TaskGroup` for automatic sibling cancellation.

### Example 003: [003_multiprocessing_cpu_bound.py](./examples/003_multiprocessing_cpu_bound.py)
- **Purpose:** Counts prime numbers up to 180,000 sequentially vs. across worker processes with `ProcessPoolExecutor` and proper Windows `if __name__ == "__main__":` guarding.
- **Run (Windows):** `cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/003_multiprocessing_cpu_bound.py`
- **Run (Linux/macOS):** `python3 014_Concurrency_Parallelism_and_Asyncio/examples/003_multiprocessing_cpu_bound.py`
- **Input:** Range `[2, 180_000)` split into chunks across up to 4 workers.
- **Expected Output Summary:** Both sequential and parallel runs compute exactly `16,342` primes and pass all assertions, printing timing comparison and noting Windows spawn overhead on small workloads.
- **Limitations:** Because Windows `spawn` startup takes ~0.2–0.5s, speedup becomes dramatic once workloads run for multiple seconds per chunk.

---

## 6. Common Mistakes & Pitfalls

1. **Calling `time.sleep()` or blocking HTTP/DB clients inside `async def`**: Freezes the entire event loop. Use `await asyncio.sleep()`, async drivers (`httpx`, `asyncpg`), or `await asyncio.to_thread(...)`.
2. **Forgetting to keep a strong reference to fire-and-forget `asyncio.create_task()`**: Python's garbage collector may prematurely destroy unreferenced tasks mid-execution! Always store references in a `set` or await them.
3. **Swallowing `asyncio.CancelledError`**: Catching bare `BaseException` or swallowing `CancelledError` breaks timeouts and graceful shutdown.
4. **Deadlocks from acquiring multiple locks in inconsistent orders**: If Thread A acquires `lock1` then `lock2` while Thread B acquires `lock2` then `lock1`, both freeze forever. Always enforce a strict lock ordering.
5. **Omitting `if __name__ == "__main__":` in multiprocessing scripts on Windows/macOS**: Causes recursive process spawning and crashes.
6. **Passing unpicklable objects (lambdas, closures, DB connections) to `ProcessPoolExecutor`**: Raises `PicklingError` or `AttributeError`. Keep worker functions top-level and pass plain serializable data.

---

## 7. Mini Practice Exercises

1. **Graceful Thread Shutdown with `threading.Event`:** Write a background heartbeat thread that logs a message every 0.1 seconds until a `stop_event = threading.Event()` is set by the main thread after 0.45 seconds, then joins cleanly.
2. **Async Retry with Timeout:** Write an `async def fetch_with_retry(coro_factory, retries: int, timeout_s: float)` helper that retries a timed-out coroutine with exponential backoff (`0.05 * 2**attempt`) and raises the final `TimeoutError` if all attempts fail.
3. **Chunk-Size Tuning for `ProcessPoolExecutor`:** Modify Example 003 to test `upper_bound = 500_000` with `chunks = 4`, `chunks = 16`, and `chunks = 1000` (too fine-grained) and measure how IPC serialization overhead impacts wall-clock time.
