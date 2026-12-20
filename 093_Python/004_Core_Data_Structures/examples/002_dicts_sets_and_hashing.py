"""Chapter 004 - Example 002: Dictionaries, Sets, Views, and Hashability.

Purpose:
    Demonstrate Python's hash-table containers (`dict`, `set`, `frozenset`):
    safe lookups with `.get()` and `.setdefault()`, PEP 584 dict merge (`|`),
    dynamic dictionary views, mathematical set algebra, and hashability rules.

Concepts demonstrated:
    - O(1) average lookup/insertion in `dict` and `set`
    - Safe access with `.get()`, grouping with `.setdefault()`
    - Merging dictionaries with `|` and in-place `|=` (Python 3.9+)
    - Live dictionary views (`.keys()`, `.values()`, `.items()`) reflecting updates
    - Set operations (`|`, `&`, `-`, `^`) and immutable `frozenset` as dict keys
    - Why mutable objects like `list` cannot be hashed (`TypeError`)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 004_Core_Data_Structures/examples/002_dicts_sets_and_hashing.py
    Linux / macOS (from 093_Python/):
        python3 004_Core_Data_Structures/examples/002_dicts_sets_and_hashing.py
"""

from __future__ import annotations


def demo_dict_operations_and_views() -> None:
    """Show dict lookup, grouping, PEP 584 merging, and live views."""
    print("=== 1. Dict Methods, Merge (`|`), and Live Views ===")
    defaults = {"host": "127.0.0.1", "port": 8000, "debug": False}
    overrides = {"port": 9000, "debug": True}

    # Non-mutating merge: right-hand keys win on collision
    effective_config = defaults | overrides
    print(f"  defaults         : {defaults}")
    print(f"  effective_config : {effective_config}")
    print(f"  timeout via get(): {effective_config.get('timeout', 30)}")

    # Dynamic view updates automatically when the underlying dict mutates
    keys_view = effective_config.keys()
    effective_config["workers"] = 4
    print(f"  Live keys view after adding 'workers': {list(keys_view)}")

    # Grouping items with `setdefault`
    pairs = [("backend", "FastAPI"), ("data", "Polars"), ("backend", "Django")]
    grouped: dict[str, list[str]] = {}
    for category, tool in pairs:
        grouped.setdefault(category, []).append(tool)
    print(f"  Grouped via setdefault: {grouped}")


def demo_sets_and_frozenset() -> None:
    """Perform set algebra and use `frozenset` as a hashable dictionary key."""
    print("\n=== 2. Set Algebra & Hashability (`frozenset`) ===")
    required_scopes = {"read:users", "write:orders", "read:metrics"}
    token_scopes = {"read:users", "read:metrics", "read:logs"}

    print(f"  Union (|)                : {sorted(required_scopes | token_scopes)}")
    print(f"  Intersection (&)         : {sorted(required_scopes & token_scopes)}")
    print(f"  Missing scopes (-)       : {sorted(required_scopes - token_scopes)}")
    print(f"  Symmetric difference (^) : {sorted(required_scopes ^ token_scopes)}")
    print(f"  Has all required?        : {required_scopes <= token_scopes}")

    # `frozenset` is immutable and hashable, so it can serve as a cache key
    role_matrix: dict[frozenset[str], str] = {
        frozenset({"read", "write"}): "editor",
        frozenset({"read"}): "viewer",
    }
    lookup_key = frozenset({"write", "read"})  # Order-independent lookup!
    print(f"  Role for {set(lookup_key)}: {role_matrix[lookup_key]}")

    # Demonstrate unhashable mutable list
    try:
        _ = hash([1, 2, 3])  # type: ignore[arg-type]
    except TypeError as exc:
        print(f"  Hashing a list raised TypeError: {exc}")


def main() -> None:
    """Execute dictionary, set, and hashability demonstrations."""
    demo_dict_operations_and_views()
    demo_sets_and_frozenset()


if __name__ == "__main__":
    main()
