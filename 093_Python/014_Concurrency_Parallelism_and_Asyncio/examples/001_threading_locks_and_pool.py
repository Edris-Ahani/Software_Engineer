"""
Purpose:
    Demonstrate multi-threading in Python: illustrating a race condition on
    shared state, fixing it with `threading.Lock`, coordinating producer and
    consumer threads with `queue.Queue`, and executing concurrent I/O tasks
    with `concurrent.futures.ThreadPoolExecutor`.

Concepts demonstrated:
    - Why read-modify-write operations are not thread-safe without synchronization
    - Mutual exclusion using `threading.Lock` as a context manager
    - Thread-safe producer-consumer pipelines with `queue.Queue` and sentinel values
    - Managing worker threads cleanly with `ThreadPoolExecutor`

How to run:
    Windows: cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio/examples/001_threading_locks_and_pool.py
    Linux/macOS: python3 014_Concurrency_Parallelism_and_Asyncio/examples/001_threading_locks_and_pool.py
"""

from __future__ import annotations

import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


class UnsafeCounter:
    """Demonstrates lost updates when threads interleave read-modify-write."""

    def __init__(self) -> None:
        self.value = 0

    def increment(self) -> None:
        current = self.value
        # Yielding briefly exposes the non-atomic gap between read and write.
        time.sleep(0.0001)
        self.value = current + 1


class SafeCounter:
    """Protects shared mutable state using a threading.Lock."""

    def __init__(self) -> None:
        self.value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            current = self.value
            time.sleep(0.0001)
            self.value = current + 1


def run_counter_experiment(counter: UnsafeCounter | SafeCounter, num_threads: int, loops: int) -> int:
    """Launch worker threads that each increment `counter` `loops` times."""
    def worker() -> None:
        for _ in range(loops):
            counter.increment()

    threads = [threading.Thread(target=worker) for _ in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return counter.value


def run_producer_consumer_demo() -> list[str]:
    """Transfer work items safely from a producer thread to two consumers."""
    work_queue: queue.Queue[str | None] = queue.Queue(maxsize=4)
    results: list[str] = []
    results_lock = threading.Lock()
    num_consumers = 2

    def producer() -> None:
        for idx in range(1, 7):
            work_queue.put(f"job-{idx}")
        # Send one sentinel per consumer to signal clean shutdown.
        for _ in range(num_consumers):
            work_queue.put(None)

    def consumer(worker_name: str) -> None:
        while True:
            item = work_queue.get()
            try:
                if item is None:
                    return
                time.sleep(0.01)
                with results_lock:
                    results.append(f"{item} processed by {worker_name}")
            finally:
                work_queue.task_done()

    prod_thread = threading.Thread(target=producer)
    cons_threads = [
        threading.Thread(target=consumer, args=(f"worker-{i}",))
        for i in range(1, num_consumers + 1)
    ]

    prod_thread.start()
    for t in cons_threads:
        t.start()

    prod_thread.join()
    work_queue.join()
    for t in cons_threads:
        t.join()

    return sorted(results)


def simulated_io_fetch(service_name: str, delay_seconds: float) -> tuple[str, float]:
    """Simulate a blocking network request that releases the GIL while waiting."""
    start = time.perf_counter()
    time.sleep(delay_seconds)
    elapsed = time.perf_counter() - start
    return service_name, elapsed


def main() -> None:
    """Run all threading demonstrations."""
    expected = 5 * 20  # 5 threads x 20 increments = 100

    print("=== 1. Race Condition vs threading.Lock ===")
    unsafe_result = run_counter_experiment(UnsafeCounter(), num_threads=5, loops=20)
    safe_result = run_counter_experiment(SafeCounter(), num_threads=5, loops=20)
    print(f"Expected total: {expected}")
    print(f"UnsafeCounter result (lost updates expected): {unsafe_result}")
    print(f"SafeCounter result   (lock-protected):        {safe_result}")
    assert safe_result == expected

    print("\n=== 2. Producer-Consumer with queue.Queue ===")
    processed = run_producer_consumer_demo()
    for entry in processed:
        print(f"  - {entry}")
    assert len(processed) == 6

    print("\n=== 3. Concurrent I/O with ThreadPoolExecutor ===")
    tasks = [
        ("auth-service", 0.08),
        ("billing-service", 0.06),
        ("inventory-service", 0.05),
        ("shipping-service", 0.07),
    ]
    wall_start = time.perf_counter()
    completed: list[tuple[str, float]] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(simulated_io_fetch, name, delay)
            for name, delay in tasks
        ]
        for future in as_completed(futures):
            completed.append(future.result())
    wall_elapsed = time.perf_counter() - wall_start

    for name, duration in sorted(completed):
        print(f"  - {name}: {duration:.3f}s")
    print(f"Sequential sum would be ~0.260s; concurrent wall time: {wall_elapsed:.3f}s")
    assert len(completed) == 4
    print("\nAll threading demonstrations passed successfully.")


if __name__ == "__main__":
    main()
