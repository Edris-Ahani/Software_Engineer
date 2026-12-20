"""Compare custom iterator classes, yield generators, yield from, and send/close.

Purpose:
    Demonstrate the Python iterator protocol (`__iter__`/`__next__`), show how
    generator functions simplify lazy sequences, illustrate delegating sub-generators
    with `yield from`, and preview bidirectional generator control via `send()`
    and `close()`.

Concepts demonstrated:
    - Custom iterator class implementing `__iter__` and `__next__`
    - Lazy infinite generator (`fibonacci_gen`)
    - Sub-generator delegation with `yield from` for flattening nested pages
    - Driving a stateful generator with `send()` and stopping it via `close()`

How to run:
    Windows: cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py
    Linux/macOS: python3 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py
"""

from __future__ import annotations

from typing import Generator, Iterator


class CountdownIterator:
    """Manual iterator class counting down from start to 1."""

    def __init__(self, start: int) -> None:
        self._current = start

    def __iter__(self) -> CountdownIterator:
        return self

    def __next__(self) -> int:
        if self._current <= 0:
            raise StopIteration
        value = self._current
        self._current -= 1
        return value


def fibonacci_gen() -> Iterator[int]:
    """Lazily yield an unbounded stream of Fibonacci numbers in O(1) memory."""
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


def fetch_paginated_items(pages: list[list[str]]) -> Iterator[str]:
    """Flatten multiple pages lazily using `yield from`."""
    for page in pages:
        yield from page


def running_average() -> Generator[float, float, None]:
    """Stateful generator accepting new observations via .send()."""
    total = 0.0
    count = 0
    average = 0.0
    try:
        while True:
            value = yield average
            total += value
            count += 1
            average = total / count
    except GeneratorExit:
        print("  [running_average] Generator closed cleanly.")


def main() -> None:
    """Run iterator, generator, yield-from, and send/close demonstrations."""
    print("=== 1. Custom Iterator Class ===")
    cd = CountdownIterator(4)
    print(f"Countdown values : {list(cd)}")
    print(f"Second iteration : {list(cd)} (exhausted iterator)")
    print()

    print("=== 2. Lazy Infinite Generator (First 8 Fibonacci Numbers) ===")
    fib = fibonacci_gen()
    first_eight = [next(fib) for _ in range(8)]
    print(f"Fibonacci[:8]    : {first_eight}")
    print()

    print("=== 3. Delegating Sub-Iterables with yield from ===")
    pages = [["item-1", "item-2"], ["item-3"], ["item-4", "item-5"]]
    print(f"Flattened pages  : {list(fetch_paginated_items(pages))}")
    print()

    print("=== 4. Generator send() and close() ===")
    avg_gen = running_average()
    initial = next(avg_gen)  # Prime the generator up to the first yield
    print(f"Primed initial   : {initial:.2f}")
    for sample in (10.0, 20.0, 30.0):
        updated = avg_gen.send(sample)
        print(f"Sent {sample:>4.1f} -> running average = {updated:.2f}")
    avg_gen.close()


if __name__ == "__main__":
    main()
