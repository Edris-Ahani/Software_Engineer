"""Chapter 003 - Example 002: Loops, enumerate, zip(strict=True), and for...else.

Purpose:
    Demonstrate idiomatic Python iteration patterns: `range`, `enumerate`,
    `zip(..., strict=True)`, `while` loops with bounded retry logic,
    `continue`/`break`, and the often-misunderstood `for...else` ("no-break")
    search pattern.

Concepts demonstrated:
    - Iterating with `enumerate(iterable, start=1)` instead of `range(len(...))`
    - Pairing parallel sequences safely with `zip(..., strict=True)` (Python 3.10+)
    - `continue` skipping invalid items and `break` stopping early
    - `for...else` executing `else` ONLY when the loop finishes without `break`
    - Bounded `while` loop with explicit exit condition to prevent infinite loops

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 003_Control_Flow_and_Loops/examples/002_loops_enumerate_zip_and_else.py
    Linux / macOS (from 093_Python/):
        python3 003_Control_Flow_and_Loops/examples/002_loops_enumerate_zip_and_else.py
"""

from __future__ import annotations

from typing import Sequence


def demo_enumerate_and_zip() -> None:
    """Pair parallel sequences cleanly with `enumerate` and `zip(strict=True)`."""
    print("=== 1. enumerate() and zip(..., strict=True) ===")
    services = ["auth", "payments", "search"]
    latencies_ms = [18.4, 42.1, 11.7]

    for rank, (service, latency) in enumerate(zip(services, latencies_ms, strict=True), start=1):
        print(f"  #{rank} service={service:<10s} p95_latency={latency:.1f}ms")

    # Show how strict=True catches mismatched sequence lengths immediately
    mismatched_ports = [8001, 8002]
    try:
        list(zip(services, mismatched_ports, strict=True))
    except ValueError as exc:
        print(f"  zip(strict=True) caught length mismatch: {exc}")


def find_first_prime(numbers: Sequence[int]) -> int | None:
    """Return the first prime number in `numbers`, illustrating `for...else`."""
    for candidate in numbers:
        if candidate < 2:
            continue
        limit = int(candidate ** 0.5) + 1
        for divisor in range(2, limit):
            if candidate % divisor == 0:
                break
        else:
            # Executed ONLY when the inner loop did NOT hit `break`
            return candidate
    return None


def demo_for_else_and_continue() -> None:
    """Demonstrate `for...else` search semantics and `continue` filtering."""
    print("\n=== 2. `for...else` Search Pattern ===")
    batches = [
        [4, 6, 8, 9, 15],
        [1, 4, 9, 17, 21, 29],
    ]
    for batch in batches:
        prime = find_first_prime(batch)
        print(f"  batch={batch} -> first_prime={prime}")


def demo_bounded_while_backoff() -> None:
    """Simulate a bounded exponential-backoff retry loop using `while`."""
    print("\n=== 3. Bounded `while` Retry Loop ===")
    attempt = 0
    max_attempts = 4
    succeed_on_attempt = 3
    delay_ms = 100

    while attempt < max_attempts:
        attempt += 1
        print(f"  Attempt {attempt}/{max_attempts} (backoff={delay_ms}ms)...")
        if attempt == succeed_on_attempt:
            print("  Connection succeeded!")
            break
        delay_ms *= 2
    else:
        print("  Exhausted all retry attempts without success.")


def main() -> None:
    """Run all iteration and loop demonstrations."""
    demo_enumerate_and_zip()
    demo_for_else_and_continue()
    demo_bounded_while_backoff()


if __name__ == "__main__":
    main()
