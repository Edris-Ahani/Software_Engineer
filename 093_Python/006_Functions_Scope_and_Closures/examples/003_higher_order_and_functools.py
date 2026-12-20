"""Chapter 006 - Example 003: Higher-Order Functions and `functools` Utilities.

Purpose:
    Demonstrate first-class functions in Python: function factories returning
    functions, partial application (`functools.partial`), memoization with
    `functools.lru_cache`, type-based polymorphism via `functools.singledispatch`,
    and folding sequences with `functools.reduce`.

Concepts demonstrated:
    - Returning configured functions from higher-order factories
    - Freezing positional/keyword arguments with `functools.partial`
    - Speeding up recursive/repeated pure functions with `@lru_cache` + `cache_info()`
    - Polymorphic formatting with `@singledispatch` without `if isinstance(...)` chains
    - Composing a transformation pipeline with `functools.reduce`

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/003_higher_order_and_functools.py
    Linux / macOS (from 093_Python/):
        python3 006_Functions_Scope_and_Closures/examples/003_higher_order_and_functools.py
"""

from __future__ import annotations

from functools import lru_cache, partial, reduce, singledispatch
from typing import Callable


def make_threshold_filter(min_value: float) -> Callable[[float], bool]:
    """Higher-order function returning a reusable predicate."""
    def is_above(value: float) -> bool:
        return value >= min_value
    return is_above


def apply_discount(price: float, percent: float, currency: str = "USD") -> str:
    """Compute a discounted price string (target for `functools.partial`)."""
    final_price = price * (1.0 - percent / 100.0)
    return f"{currency} {final_price:.2f}"


@lru_cache(maxsize=128)
def fibonacci(n: int) -> int:
    """Compute the nth Fibonacci number in O(n) via LRU memoization."""
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


@singledispatch
def summarize(value: object) -> str:
    """Generic fallback formatter dispatched by the type of the first argument."""
    return f"<generic {type(value).__name__}: {value!r}>"


@summarize.register
def _(value: int) -> str:
    return f"Integer(value={value}, parity={'even' if value % 2 == 0 else 'odd'})"


@summarize.register
def _(value: list) -> str:
    return f"List(length={len(value)}, preview={value[:3]})"


@summarize.register
def _(value: dict) -> str:
    return f"Dict(keys={sorted(value.keys())})"


def demo_factories_and_partial() -> None:
    """Show returning functions and partial argument binding."""
    print("=== 1. Higher-Order Function Factory & `functools.partial` ===")
    high_latency = make_threshold_filter(50.0)
    samples = [12.5, 51.0, 49.9, 120.3, 8.2]
    flagged = [val for val in samples if high_latency(val)]
    print(f"  Samples >= 50.0ms: {flagged}")

    vip_usd_discount = partial(apply_discount, percent=20.0, currency="USD")
    print(f"  VIP price for 150.0 -> {vip_usd_discount(150.0)}")
    print(f"  VIP price for 80.0  -> {vip_usd_discount(80.0)}")


def demo_lru_cache() -> None:
    """Demonstrate dramatic memoization hit rate with `@lru_cache`."""
    print("\n=== 2. Memoization with `@functools.lru_cache` ===")
    fibonacci.cache_clear()
    result = fibonacci(35)
    info = fibonacci.cache_info()
    print(f"  fibonacci(35) = {result:,}")
    print(f"  cache_info    = hits={info.hits}, misses={info.misses}, currsize={info.currsize}")


def demo_singledispatch_and_reduce() -> None:
    """Showcase `@singledispatch` polymorphism and pipeline `reduce`."""
    print("\n=== 3. `@functools.singledispatch` ===")
    for item in (42, [10, 20, 30, 40], {"b": 2, "a": 1}, 3.14):
        print(f"  {summarize(item)}")

    print("\n=== 4. Pipeline Composition with `functools.reduce` ===")
    pipeline: list[Callable[[str], str]] = [
        str.strip,
        str.lower,
        lambda s: s.replace(" ", "_"),
    ]
    raw_input = "  Senior Python Engineer  "
    normalized = reduce(lambda acc, fn: fn(acc), pipeline, raw_input)
    print(f"  {raw_input!r} -> {normalized!r}")


def main() -> None:
    """Execute all higher-order function and `functools` demonstrations."""
    demo_factories_and_partial()
    demo_lru_cache()
    demo_singledispatch_and_reduce()


if __name__ == "__main__":
    main()
