"""Chapter 004 - Example 003: Comprehensions and `collections` Power Tools.

Purpose:
    Demonstrate Pythonic list, dictionary, and set comprehensions alongside
    specialized standard-library containers from `collections`: `deque`,
    `Counter`, `defaultdict`, and `ChainMap`.

Concepts demonstrated:
    - List, dict, and set comprehensions with filtering conditions
    - `collections.deque(maxlen=...)` for O(1) FIFO queues and sliding windows
    - `collections.Counter` for frequency analysis and `.most_common(k)`
    - `collections.defaultdict` eliminating boilerplate key-initialization checks
    - `collections.ChainMap` for layered configuration lookup (CLI > ENV > defaults)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
    Linux / macOS (from 093_Python/):
        python3 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
"""

from __future__ import annotations

from collections import ChainMap, Counter, defaultdict, deque


def demo_comprehensions() -> None:
    """Build lists, dicts, and sets concisely with comprehensions."""
    print("=== 1. List, Dict, and Set Comprehensions ===")
    raw_scores = [("ali", 92), ("sara", 67), ("reza", 88), ("nima", 92), ("mina", 54)]

    passing_names = [name.title() for name, score in raw_scores if score >= 70]
    score_map = {name: score for name, score in raw_scores}
    unique_tens = {score // 10 * 10 for _, score in raw_scores}

    print(f"  Passing names (list comp) : {passing_names}")
    print(f"  Score lookup (dict comp)  : {score_map}")
    print(f"  Score buckets (set comp)  : {sorted(unique_tens)}")


def demo_deque_and_counter() -> None:
    """Use `deque` as a bounded sliding window and `Counter` for tallying."""
    print("\n=== 2. `deque` Sliding Window & `Counter` ===")
    recent_events: deque[str] = deque(maxlen=3)
    for event in ("login", "view_item", "add_cart", "checkout", "logout"):
        recent_events.append(event)  # O(1), automatically drops oldest when full
    print(f"  Last 3 events (deque maxlen=3): {list(recent_events)}")

    recent_events.appendleft("urgent_alert")  # O(1) left push
    print(f"  After appendleft              : {list(recent_events)}")

    status_stream = [200, 200, 404, 200, 500, 404, 200, 201, 500, 200]
    counts = Counter(status_stream)
    print(f"  HTTP status counts            : {dict(counts)}")
    print(f"  Top 2 status codes            : {counts.most_common(2)}")


def demo_defaultdict_and_chainmap() -> None:
    """Group data with `defaultdict` and layer configs with `ChainMap`."""
    print("\n=== 3. `defaultdict` & `ChainMap` ===")
    log_entries = [
        ("auth", "token_ok"),
        ("billing", "charge_ok"),
        ("auth", "token_expired"),
        ("search", "index_warm"),
    ]
    by_service: defaultdict[str, list[str]] = defaultdict(list)
    for service, msg in log_entries:
        by_service[service].append(msg)
    print(f"  Grouped logs (defaultdict)    : {dict(by_service)}")

    # Layered configuration: first mapping has highest priority, without copying dicts
    cli_args = {"workers": 8}
    env_vars = {"workers": 4, "log_level": "WARNING"}
    defaults = {"workers": 2, "log_level": "INFO", "timeout": 30}

    config = ChainMap(cli_args, env_vars, defaults)
    print(
        f"  Effective ChainMap config     : "
        f"workers={config['workers']}, log_level={config['log_level']}, timeout={config['timeout']}"
    )


def main() -> None:
    """Run all comprehension and `collections` demonstrations."""
    demo_comprehensions()
    demo_deque_and_counter()
    demo_defaultdict_and_chainmap()


if __name__ == "__main__":
    main()
