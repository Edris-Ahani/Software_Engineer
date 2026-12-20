"""Demonstrate reusable validation descriptors and callable objects (__call__).

Purpose:
    Show how Python's descriptor protocol (`__set_name__`, `__get__`, `__set__`)
    powers reusable attribute validation without repeating boilerplate properties,
    and how `__call__` creates stateful callable objects.

Concepts demonstrated:
    - Data descriptors (`__get__`, `__set__`, `__set_name__`)
    - Class-level vs instance-level attribute access (`instance is None`)
    - Eliminating repeated `@property` validation logic across models
    - Stateful callable objects implementing `__call__`

How to run:
    Windows: cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py
    Linux/macOS: python3 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py
"""

from __future__ import annotations

from typing import Any


class NonEmptyString:
    """Data descriptor enforcing a non-empty, whitespace-trimmed string."""

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self.public_name = name
        self.storage_name = f"_{name}"

    def __get__(self, instance: Any, owner: type[Any] | None = None) -> Any:
        if instance is None:
            return self
        return getattr(instance, self.storage_name)

    def __set__(self, instance: Any, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{self.public_name} must be a non-empty string")
        setattr(instance, self.storage_name, value.strip())


class ValidatedRange:
    """Data descriptor enforcing numeric bounds [min_value, max_value]."""

    def __init__(self, min_value: float, max_value: float) -> None:
        self.min_value = min_value
        self.max_value = max_value

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self.public_name = name
        self.storage_name = f"_{name}"

    def __get__(self, instance: Any, owner: type[Any] | None = None) -> Any:
        if instance is None:
            return self
        return getattr(instance, self.storage_name)

    def __set__(self, instance: Any, value: int | float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{self.public_name} must be numeric")
        if not (self.min_value <= value <= self.max_value):
            raise ValueError(
                f"{self.public_name} must be between {self.min_value} and {self.max_value}, "
                f"got {value}"
            )
        setattr(instance, self.storage_name, value)


class ServiceConfig:
    """Domain model reusing validation descriptors across multiple fields."""

    name = NonEmptyString()
    port = ValidatedRange(1, 65535)
    timeout_sec = ValidatedRange(0.1, 120.0)

    def __init__(self, name: str, port: int, timeout_sec: float) -> None:
        self.name = name
        self.port = port
        self.timeout_sec = timeout_sec

    def __repr__(self) -> str:
        return (
            f"ServiceConfig(name={self.name!r}, port={self.port}, "
            f"timeout_sec={self.timeout_sec})"
        )


class LinearScaler:
    """Stateful callable object implementing __call__."""

    def __init__(self, factor: float, offset: float = 0.0) -> None:
        self.factor = factor
        self.offset = offset
        self.call_count = 0

    def __call__(self, value: float) -> float:
        self.call_count += 1
        return value * self.factor + self.offset


def main() -> None:
    """Demonstrate descriptor validation and stateful callable objects."""
    print("=== 1. Valid Descriptor-Backed Model ===")
    cfg = ServiceConfig("  auth-api  ", port=8443, timeout_sec=5.0)
    print(f"Constructed config       : {cfg}")
    print(f"Class-level descriptor   : {type(ServiceConfig.port).__name__}")
    print()

    print("=== 2. Descriptor Validation Rejections ===")
    invalid_cases = [
        ("blank name", lambda: ServiceConfig("   ", 8080, 1.0)),
        ("out-of-range port", lambda: ServiceConfig("api", 70000, 1.0)),
        ("bool instead of int", lambda: ServiceConfig("api", True, 1.0)),
    ]
    for label, action in invalid_cases:
        try:
            action()
        except (TypeError, ValueError) as exc:
            print(f"  Blocked ({label}): {exc}")
    print()

    print("=== 3. Callable Object (__call__) ===")
    c_to_f = LinearScaler(factor=1.8, offset=32.0)
    print(f"callable(c_to_f) : {callable(c_to_f)}")
    temps_f = [c_to_f(c) for c in (0.0, 20.0, 100.0)]
    print(f"Converted F      : {temps_f}")
    print(f"Invocations      : {c_to_f.call_count}")


if __name__ == "__main__":
    main()
