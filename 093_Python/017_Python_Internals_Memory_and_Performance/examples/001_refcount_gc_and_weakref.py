"""
Purpose:
    Demonstrate CPython memory management internals: reference counting with
    `sys.getrefcount`, reference cycle detection and collection via `gc`, and
    non-owning caches using `weakref.ref` and `weakref.WeakValueDictionary`.

Concepts demonstrated:
    - How CPython immediately frees objects when reference count reaches zero
    - Why `sys.getrefcount(obj)` includes +1 for its own argument reference
    - How reference cycles prevent immediate deallocation and require cyclic GC
    - Using `weakref.ref` and `weakref.WeakValueDictionary` to avoid memory leaks
      in caches and observer registries

How to run:
    Windows: cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/001_refcount_gc_and_weakref.py
    Linux/macOS: python3 017_Python_Internals_Memory_and_Performance/examples/001_refcount_gc_and_weakref.py
"""

from __future__ import annotations

import gc
import sys
import weakref


class TrackedNode:
    """Node that records finalization events to observe GC behavior."""

    finalized_names: list[str] = []

    def __init__(self, name: str) -> None:
        self.name = name
        self.partner: TrackedNode | None = None

    def __del__(self) -> None:
        TrackedNode.finalized_names.append(self.name)


class CachedDocument:
    """Arbitrary custom object supporting weak references (built-in dict/list do not)."""

    def __init__(self, doc_id: str, payload: str) -> None:
        self.doc_id = doc_id
        self.payload = payload


def demo_reference_counting() -> None:
    """Show reference count changes as aliases are created and deleted."""
    print("=== 1. Reference Counting (sys.getrefcount) ===")
    obj = ["python", "internals"]
    # Note: passing `obj` to sys.getrefcount temporarily adds 1 reference.
    base_count = sys.getrefcount(obj)
    alias_a = obj
    alias_b = obj
    after_aliases = sys.getrefcount(obj)
    del alias_a
    del alias_b
    after_deletes = sys.getrefcount(obj)

    print(f"Base refcount (includes temporary call arg): {base_count}")
    print(f"After 2 extra aliases:                       {after_aliases}")
    print(f"After deleting aliases:                      {after_deletes}")
    assert after_aliases == base_count + 2
    assert after_deletes == base_count


def demo_reference_cycle_and_gc() -> None:
    """Create a cyclic reference pair and reclaim it via cyclic garbage collection."""
    print("\n=== 2. Reference Cycle & Cyclic GC ===")
    TrackedNode.finalized_names.clear()
    gc.collect()

    node_a = TrackedNode("Node-A")
    node_b = TrackedNode("Node-B")
    node_a.partner = node_b
    node_b.partner = node_a

    # Keep weak references so we can observe liveness without keeping nodes alive.
    weak_a = weakref.ref(node_a)
    weak_b = weakref.ref(node_b)

    del node_a
    del node_b
    print(f"Immediately after del (cycle still alive): weak_a={weak_a()}, weak_b={weak_b()}")
    assert weak_a() is not None and weak_b() is not None

    collected = gc.collect()
    print(f"After gc.collect() (reclaimed {collected} objects): weak_a={weak_a()}, weak_b={weak_b()}")
    print(f"Finalized nodes: {TrackedNode.finalized_names}")
    assert weak_a() is None and weak_b() is None
    assert set(TrackedNode.finalized_names) == {"Node-A", "Node-B"}


def demo_weak_value_cache() -> None:
    """Show automatic eviction from WeakValueDictionary when strong refs disappear."""
    print("\n=== 3. Non-Owning Cache with WeakValueDictionary ===")
    cache: weakref.WeakValueDictionary[str, CachedDocument] = weakref.WeakValueDictionary()

    doc_1 = CachedDocument("doc-1", "Architecture RFC")
    doc_2 = CachedDocument("doc-2", "Performance Report")
    cache[doc_1.doc_id] = doc_1
    cache[doc_2.doc_id] = doc_2
    print(f"Cache keys while both live: {sorted(cache.keys())}")
    assert len(cache) == 2

    # Drop the only strong reference to doc_1.
    del doc_1
    gc.collect()
    print(f"Cache keys after dropping doc_1: {sorted(cache.keys())}")
    assert list(cache.keys()) == ["doc-2"]


def main() -> None:
    """Run all memory-management demonstrations."""
    demo_reference_counting()
    demo_reference_cycle_and_gc()
    demo_weak_value_cache()
    print("\nAll memory and weakref assertions passed successfully.")


if __name__ == "__main__":
    main()
