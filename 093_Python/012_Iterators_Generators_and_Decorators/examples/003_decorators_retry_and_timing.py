"""Demonstrate function decorators, parameterized retry, class decorators, and stacking.

Purpose:
    Show practical decorator patterns used in production Python code:
    preserving function metadata with `@functools.wraps`, building a timing
    decorator, building a parameterized `@retry(max_attempts=...)` decorator,
    applying a class decorator, and observing decorator stacking order.

Concepts demonstrated:
    - Preserving `__name__`, `__doc__`, and `__wrapped__` with `functools.wraps`
    - Basic function decorator (`@timed`)
    - Parameterized decorator factory (`@retry(max_attempts=3)`)
    - Class decorator registering classes in a registry
    - Exact bottom-up decoration vs top-down call execution order

How to run:
    Windows: cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py
    Linux/macOS: python3 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py
"""

from __future__ import annotations

import functools
import time
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])
C = TypeVar("C", bound=type[Any])

PLUGIN_REGISTRY: dict[str, type[Any]] = {}


def timed(func: F) -> F:
    """Measure and print execution duration while preserving metadata."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            print(f"  [timed] {func.__name__} finished in {elapsed_ms:.3f} ms")

    return wrapper  # type: ignore[return-value]


def retry(
    max_attempts: int = 3,
    exceptions: tuple[type[Exception], ...] = (RuntimeError,),
) -> Callable[[F], F]:
    """Parameterized decorator retrying transient failures up to max_attempts."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_error: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_error = exc
                    print(
                        f"  [retry] {func.__name__} attempt {attempt}/{max_attempts} "
                        f"failed: {exc}"
                    )
            assert last_error is not None
            raise last_error

        return wrapper  # type: ignore[return-value]

    return decorator


def register_plugin(name: str) -> Callable[[C], C]:
    """Class decorator that registers a class in PLUGIN_REGISTRY."""

    def decorator(cls: C) -> C:
        PLUGIN_REGISTRY[name] = cls
        return cls

    return decorator


def tag_stage(label: str) -> Callable[[F], F]:
    """Helper decorator to illustrate stacking order explicitly."""

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            print(f"  -> entering {label}")
            result = func(*args, **kwargs)
            print(f"  <- exiting  {label}")
            return result

        return wrapper  # type: ignore[return-value]

    return decorator


@register_plugin("csv_exporter")
class CsvExporter:
    """Example registered exporter plugin."""


@timed
@retry(max_attempts=3, exceptions=(ConnectionError,))
def fetch_unstable_data(state: dict[str, int]) -> str:
    """Simulate a network call that fails twice before succeeding."""
    state["calls"] += 1
    if state["calls"] < 3:
        raise ConnectionError("Temporary upstream timeout")
    return "payload-ok"


@tag_stage("outer")
@tag_stage("inner")
def greet(name: str) -> str:
    """Simple function showing stacked decorator execution order."""
    print(f"     inside greet({name!r})")
    return f"Hello, {name}!"


def main() -> None:
    """Run timing, retry, metadata, class registration, and stacking demos."""
    print("=== 1. Stacked @timed + @retry & Metadata Preservation ===")
    state = {"calls": 0}
    result = fetch_unstable_data(state)
    print(f"Result                 : {result!r}")
    print(f"Preserved __name__     : {fetch_unstable_data.__name__!r}")
    print(f"Preserved __doc__      : {fetch_unstable_data.__doc__!r}")
    print()

    print("=== 2. Class Decorator Registry ===")
    print(f"Registered plugins     : {list(PLUGIN_REGISTRY.keys())}")
    print()

    print("=== 3. Decorator Stacking Order ===")
    greeting = greet("Python")
    print(f"Returned greeting      : {greeting!r}")


if __name__ == "__main__":
    main()
