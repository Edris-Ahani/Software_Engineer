"""Chapter 002 - Example 002: Object Identity, Mutability, and Copy Semantics.

Purpose:
    Demonstrate that Python variables are name bindings to heap objects rather
    than raw memory boxes. Contrast `is` (identity) against `==` (value equality),
    show immutable rebinding vs. mutable in-place mutation, and compare aliasing,
    shallow copying (`copy.copy`), and deep copying (`copy.deepcopy`).

Concepts demonstrated:
    - `id()` object identity and `is` vs `==`
    - Why `is` should be reserved for singletons like `None`
    - Immutable objects (`int`, `str`, `tuple`) creating new objects on update
    - Mutable aliasing bugs when sharing nested structures
    - Shallow copy (`copy.copy`) vs deep copy (`copy.deepcopy`)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/002_identity_mutability_and_references.py
    Linux / macOS (from 093_Python/):
        python3 002_Variables_Data_Types_and_Operators/examples/002_identity_mutability_and_references.py
"""

from __future__ import annotations

import copy


def demo_identity_vs_equality() -> None:
    """Contrast value equality (`==`) with object identity (`is`)."""
    print("=== 1. Identity (`is`) vs. Value Equality (`==`) ===")
    list_a = [1, 2, 3]
    list_b = [1, 2, 3]
    list_alias = list_a

    print(f"  list_a == list_b     : {list_a == list_b} (same values)")
    print(f"  list_a is list_b     : {list_a is list_b} (distinct objects)")
    print(f"  list_a is list_alias : {list_a is list_alias} (same id={id(list_a)})")

    sentinel = None
    print(f"  sentinel is None     : {sentinel is None} (idiomatic singleton check)")

    # Construct distinct integer objects outside CPython's small-int cache (-5..256)
    big_x = int("100000")
    big_y = int("100000")
    print(f"  big_x == big_y       : {big_x == big_y}")
    print(f"  big_x is big_y       : {big_x is big_y} (never use `is` for numbers/strings)")


def demo_immutability_rebinding() -> None:
    """Show that modifying an immutable object rebinds the variable to a new id."""
    print("\n=== 2. Immutability & Name Rebinding ===")
    text = "python"
    original_id = id(text)
    text = text + "3"
    print(f"  Original id: {original_id}")
    print(f"  New id     : {id(text)} (changed={original_id != id(text)}, value={text!r})")


def demo_aliasing_vs_shallow_vs_deep() -> None:
    """Compare direct aliasing, shallow copy, and deep copy on nested dicts/lists."""
    print("\n=== 3. Aliasing vs. Shallow Copy vs. Deep Copy ===")
    original: dict[str, object] = {
        "service": "billing",
        "ports": [8080, 8443],
    }

    alias = original
    shallow = copy.copy(original)
    deep = copy.deepcopy(original)

    # Mutate top-level key and nested list inside `original`
    original["service"] = "billing-v2"
    ports = original["ports"]
    assert isinstance(ports, list)
    ports.append(9090)

    print(f"  original : {original}")
    print(f"  alias    : {alias}   <-- sees BOTH top-level and nested changes")
    print(f"  shallow  : {shallow} <-- top-level isolated, nested list SHARED!")
    print(f"  deep     : {deep}    <-- fully isolated snapshot")


def main() -> None:
    """Execute all object model and copying demonstrations."""
    demo_identity_vs_equality()
    demo_immutability_rebinding()
    demo_aliasing_vs_shallow_vs_deep()


if __name__ == "__main__":
    main()
