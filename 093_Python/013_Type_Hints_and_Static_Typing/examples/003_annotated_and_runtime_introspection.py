"""
Purpose:
    Demonstrate `typing.Annotated` and runtime type-hint introspection
    (`get_type_hints`, `get_origin`, `get_args`) to build a lightweight
    validation engine similar to how FastAPI and Pydantic inspect annotations.

Concepts demonstrated:
    - Attaching validation metadata via `typing.Annotated[T, Meta1, Meta2]`
    - Resolving annotations at runtime with `get_type_hints(..., include_extras=True)`
    - Unwrapping generic types (`list[str]`, `int | None`, `Annotated[...]`)
      using `get_origin` and `get_args`
    - Understanding that Python does NOT enforce type hints automatically unless
      explicitly inspected at runtime

How to run:
    Windows: cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py
    Linux/macOS: python3 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py
"""

from __future__ import annotations

import types
from dataclasses import dataclass
from typing import Annotated, Any, Union, get_args, get_origin, get_type_hints


@dataclass(frozen=True)
class Range:
    """Numeric range constraint attached via Annotated."""

    min_value: float
    max_value: float


@dataclass(frozen=True)
class MinLength:
    """Minimum string or sequence length constraint attached via Annotated."""

    length: int


@dataclass
class UserRegistration:
    """Schema using Annotated metadata for declarative validation rules."""

    username: Annotated[str, MinLength(3)]
    age: Annotated[int, Range(13, 120)]
    tags: list[str]
    referral_code: str | None = None


def _matches_type(value: Any, expected_type: Any) -> bool:
    """Check whether `value` matches a basic, generic, or union type annotation."""
    origin = get_origin(expected_type)
    args = get_args(expected_type)

    if origin is None:
        return isinstance(value, expected_type)

    if origin in (Union, types.UnionType):
        return any(_matches_type(value, member) for member in args)

    if origin is list:
        if not isinstance(value, list):
            return False
        (elem_type,) = args
        return all(_matches_type(elem, elem_type) for elem in value)

    return isinstance(value, origin)


def validate_instance(obj: object) -> list[str]:
    """Validate dataclass fields using runtime type hints and Annotated metadata."""
    errors: list[str] = []
    hints = get_type_hints(type(obj), include_extras=True)

    for field_name, annotation in hints.items():
        value = getattr(obj, field_name)
        origin = get_origin(annotation)

        metadata: tuple[Any, ...] = ()
        base_type = annotation
        if origin is Annotated:
            args = get_args(annotation)
            base_type = args[0]
            metadata = args[1:]

        if not _matches_type(value, base_type):
            errors.append(
                f"Field '{field_name}' expected {base_type}, got {type(value).__name__} ({value!r})"
            )
            continue

        for rule in metadata:
            if isinstance(rule, Range) and not (rule.min_value <= value <= rule.max_value):
                errors.append(
                    f"Field '{field_name}' value {value} out of range [{rule.min_value}, {rule.max_value}]"
                )
            elif isinstance(rule, MinLength) and len(value) < rule.length:
                errors.append(
                    f"Field '{field_name}' length {len(value)} is shorter than {rule.length}"
                )

    return errors


def inspect_schema(cls: type) -> None:
    """Print resolved type hints, origins, and arguments for a class."""
    hints = get_type_hints(cls, include_extras=True)
    for field_name, hint in hints.items():
        print(
            f"  {field_name:14s} -> origin={get_origin(hint)!r}, args={get_args(hint)!r}"
        )


def main() -> None:
    """Demonstrate runtime annotation inspection and validation."""
    print("=== Introspecting UserRegistration Annotations ===")
    inspect_schema(UserRegistration)

    print("\n=== Validating a Correct Instance ===")
    valid_user = UserRegistration(
        username="edris_dev",
        age=29,
        tags=["python", "backend"],
        referral_code=None,
    )
    valid_errors = validate_instance(valid_user)
    print(f"Valid user errors: {valid_errors}")
    assert valid_errors == []

    print("\n=== Validating an Invalid Instance (Runtime Check) ===")
    # Python permits constructing this object because hints are not enforced natively.
    invalid_user = UserRegistration(
        username="ab",
        age=150,
        tags=["python", 123],  # type: ignore[list-item]
        referral_code=42,  # type: ignore[arg-type]
    )
    invalid_errors = validate_instance(invalid_user)
    for err in invalid_errors:
        print(f"  - {err}")

    assert len(invalid_errors) == 4
    print("\nAll assertions passed successfully.")


if __name__ == "__main__":
    main()
