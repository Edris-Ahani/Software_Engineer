"""
Purpose:
    Demonstrate generic classes, structural typing with Protocol, higher-order
    functions with Callable, and type narrowing with TypeGuard.

Concepts demonstrated:
    - `TypeVar` and `Generic[T]` for reusable type-safe containers
    - `Protocol` (structural subtyping / static duck typing) and `@runtime_checkable`
    - `Callable[[ArgTypes...], ReturnType]` for callback and strategy functions
    - `TypeGuard` for custom runtime predicates that narrow types statically

How to run:
    Windows: cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py
    Linux/macOS: python3 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Generic, Protocol, TypeGuard, TypeVar, runtime_checkable


@runtime_checkable
class Identifiable(Protocol):
    """Any object exposing an integer `id` attribute satisfies this protocol."""

    @property
    def id(self) -> int:
        ...


T = TypeVar("T", bound=Identifiable)
R = TypeVar("R")


class InMemoryRepository(Generic[T]):
    """Generic repository storing any entity that satisfies Identifiable."""

    def __init__(self) -> None:
        self._items: dict[int, T] = {}

    def save(self, entity: T) -> None:
        """Store or overwrite an entity keyed by its `id`."""
        self._items[entity.id] = entity

    def get(self, entity_id: int) -> T | None:
        """Fetch an entity by ID or return None."""
        return self._items.get(entity_id)

    def find_all(self, predicate: Callable[[T], bool] | None = None) -> list[T]:
        """Return all stored entities, optionally filtered by a callback."""
        values = list(self._items.values())
        if predicate is None:
            return values
        return [item for item in values if predicate(item)]

    def map_items(self, transform: Callable[[T], R]) -> list[R]:
        """Apply a transformation callback to every stored entity."""
        return [transform(item) for item in self._items.values()]


@dataclass(frozen=True)
class Product:
    """Notice Product does NOT inherit from Identifiable; it matches structurally."""

    id: int
    name: str
    price: float
    in_stock: bool = True


@dataclass(frozen=True)
class Customer:
    """Customer also satisfies Identifiable without explicit inheritance."""

    id: int
    full_name: str
    tier: str


def is_list_of_strings(values: list[object]) -> TypeGuard[list[str]]:
    """Runtime type guard that narrows `list[object]` to `list[str]`."""
    return all(isinstance(item, str) for item in values)


def join_upper(values: list[object]) -> str:
    """Safely uppercase and join values only when verified as strings."""
    if is_list_of_strings(values):
        # Type checkers now know `values` has type `list[str]`.
        return ", ".join(word.upper() for word in values)
    return "<non-string payload rejected>"


def main() -> None:
    """Demonstrate Generic repository, Protocol checks, Callable, and TypeGuard."""
    product_repo: InMemoryRepository[Product] = InMemoryRepository()
    product_repo.save(Product(id=1, name="Laptop Stand", price=49.99, in_stock=True))
    product_repo.save(Product(id=2, name="Desk Lamp", price=29.50, in_stock=False))
    product_repo.save(Product(id=3, name="Webcam 4K", price=119.00, in_stock=True))

    customer_repo: InMemoryRepository[Customer] = InMemoryRepository()
    customer_repo.save(Customer(id=10, full_name="Sara Lin", tier="enterprise"))

    print("=== Runtime Protocol Verification ===")
    sample_product = product_repo.get(1)
    assert sample_product is not None
    print(f"Product satisfies Identifiable: {isinstance(sample_product, Identifiable)}")
    print(f"Plain dict satisfies Identifiable: {isinstance({'id': 1}, Identifiable)}")

    print("\n=== Generic Repository + Callable Predicate ===")
    available = product_repo.find_all(lambda p: p.in_stock and p.price >= 40.0)
    for item in available:
        print(f"Available: #{item.id} {item.name} (${item.price:.2f})")

    print("\n=== Generic Mapping Callback ===")
    labels = product_repo.map_items(lambda p: f"{p.name} (${p.price:.2f})")
    print("Product labels:", labels)

    print("\n=== TypeGuard Narrowing ===")
    good_payload: list[object] = ["python", "typing", "protocols"]
    mixed_payload: list[object] = ["python", 42, None]
    print("Valid strings:", join_upper(good_payload))
    print("Mixed payload:", join_upper(mixed_payload))

    assert len(available) == 2
    assert customer_repo.get(10) is not None
    assert join_upper(good_payload) == "PYTHON, TYPING, PROTOCOLS"
    assert join_upper(mixed_payload) == "<non-string payload rejected>"
    print("\nAll assertions passed successfully.")


if __name__ == "__main__":
    main()
