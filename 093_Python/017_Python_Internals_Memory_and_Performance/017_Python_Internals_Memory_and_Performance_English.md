# Chapter 017: Python Internals, Memory Management, and Performance

**Language:** English | [Persian](./017_Python_Internals_Memory_and_Performance_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 016 — Standard Library and Database SQLite](../016_Standard_Library_and_Database_SQLite/016_Standard_Library_and_Database_SQLite_English.md) | [Next: Chapter 018 — Capstone Project, Exercises, and Solutions →](../018_Capstone_Project_Exercises_and_Solutions/018_Capstone_Project_Exercises_and_Solutions_English.md)

---

## 1. How CPython Executes Your Code

Understanding what happens underneath `python script.py` demystifies performance bottlenecks:

1. **Parsing & AST**: CPython tokenizes your `.py` source and builds an Abstract Syntax Tree (inspectable via `ast.parse`).
2. **Bytecode Compilation**: The compiler translates the AST into compact stack-based bytecode (`CodeType`), cached on disk in `__pycache__/*.pyc`. You can disassemble any function with the built-in `dis` module (`dis.dis(my_func)`).
3. **Python Virtual Machine (PVM)**: CPython's C evaluation loop executes bytecode instructions one by one. In Python 3.11+, the **Specializing Adaptive Interpreter (PEP 659)** dynamically rewrites hot bytecode instructions (e.g., `BINARY_OP_ADD_INT`, `LOAD_ATTR_INSTANCE_VALUE`) for significant free speedups.
4. **Everything Is a Heap Object (`PyObject`)**: Even an integer or boolean is a heap-allocated C struct containing at minimum a reference count (`ob_refcnt`) and a type pointer (`ob_type`).

---

## 2. Memory Management: Reference Counting, Cyclic GC, and `weakref`

CPython combines **two** memory reclamation mechanisms:

### 1) Reference Counting (Primary, Immediate)

Every `PyObject` stores how many references point to it. When an alias is created (`b = a`), the count increments; when a variable goes out of scope or is deleted (`del b`), it decrements. The instant `ob_refcnt` hits `0`, CPython deallocates the object immediately!
- You can inspect counts via `sys.getrefcount(obj)` — remember the returned number is always **+1 higher** because passing `obj` as an argument creates a temporary reference.
- Small integers (`-5` to `256`) and interned identifier strings are cached globally as singletons, so their reference counts are naturally large (and in Python 3.12+, **immortal objects (PEP 683)** skip reference-count writes completely).

### 2) Generational Cyclic Garbage Collector (`gc`)

Reference counting **cannot** free **reference cycles** — for example, `node_a.partner = node_b` and `node_b.partner = node_a`. Even after `del node_a; del node_b`, both objects still have a reference count of 1!
- CPython tracks container objects (`list`, `dict`, custom class instances) across **three generations (Gen 0, Gen 1, Gen 2)**.
- Periodically (or when `gc.collect()` is called), CPython detects unreachable cycles and breaks/reclaims them.

### 3) Breaking Ownership Cycles with `weakref`

A **weak reference** (`weakref.ref(obj)`) lets you point to an object **without incrementing its reference count**. When no strong references remain, the object is freed immediately and calling the weakref returns `None`.
- **`weakref.WeakValueDictionary`** is ideal for in-memory caches: entries disappear automatically when callers drop strong references, preventing unbounded memory leaks.
- **Limitation**: Built-in `list`, `dict`, `int`, and `str` do not support weak references directly, whereas custom Python classes (and `set`) do.

---

## 3. Object Layout & Memory Optimization with `__slots__`

By default, every instance of a regular Python class allocates a per-instance **`__dict__`** hash table to store arbitrary attributes dynamically. When you create 1,000,000 small coordinate or event objects, those million dictionaries consume hundreds of megabytes of RAM!

Declaring **`__slots__`** replaces the dynamic `__dict__` with fixed C-level descriptor offsets inside the object header:

```python
class SlottedPoint:
    __slots__ = ("x", "y", "z")

    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z
```

Or concisely with dataclasses (Python 3.10+):

```python
from dataclasses import dataclass


@dataclass(slots=True)
class SlottedPoint:
    x: float
    y: float
    z: float
```

### Benefits and Trade-offs of `__slots__`
- **Pros:** Dramatic memory reduction (often 50–80% less RAM per instance) and slightly faster attribute lookup.
- **Cons:** Prevents dynamically adding unlisted attributes (`AttributeError`), disables weak references unless `"__weakref__"` is added to `__slots__`, and requires subclasses to also define `__slots__` (or else a `__dict__` reappears).

---

## 4. Big-O Time Complexity of Core Python Data Structures

Most real-world Python slowdowns are **algorithmic**, not interpreter speed. Know the average-case complexity of core operations:

| Operation | `list` | `collections.deque` | `dict` / `set` |
| --- | --- | --- | --- |
| Index access (`a[i]`) | $O(1)$ | $O(n)$ | — |
| Key / membership (`x in c`) | **$O(n)$** | $O(n)$ | **$O(1)$** |
| Append right (`append`) | $O(1)$ amortized | $O(1)$ | $O(1)$ amortized |
| Pop right (`pop()`) | $O(1)$ | $O(1)$ | $O(1)$ |
| Insert/Pop left (`insert(0)` / `pop(0)`) | **$O(n)$** | **$O(1)$** (`appendleft`/`popleft`) | — |
| Sort (`sorted` / Timsort) | $O(n \log n)$ | — | — |

### High-Impact Micro-Patterns
- **Never use `list` as a FIFO queue (`pop(0)`)**: Every `pop(0)` shifts all remaining pointers in memory! Always use `collections.deque.popleft()`.
- **Never test repeated membership against a `list`**: Convert once to a `set` ($O(n)$ build) and enjoy $O(1)$ lookups forever.
- **String concatenation**: Never do `s += chunk` inside a large loop on unknown sizes; collect pieces in a list and call `"".join(parts)`.
- **Prefer built-in C loops**: `sum()`, `any()`, `all()`, `min()`, `max()`, comprehensions, and `itertools` execute core iteration in C rather than Python bytecode.

---

## 5. Standard-Library Algorithmic Accelerators: `bisect`, `heapq`, and `lru_cache`

1. **`bisect`** — Binary search in $O(\log n)$ on already-sorted sequences:
   - `bisect_left` / `bisect_right`: Instant range bucketing (e.g., score → grade, timestamp lookup).
   - `insort`: Inserts while preserving sort order (note: search is $O(\log n)$, list shift is still $O(n)$).
2. **`heapq`** — Binary min-heap in $O(\log n)$ push/pop:
   - Ideal for priority queues, schedulers, Dijkstra's algorithm, and merging sorted streams (`heapq.merge`).
   - `heapq.nlargest(k, data)` / `nsmallest(k, data)`: Extracts Top-K elements in $O(n \log k)$ instead of full $O(n \log n)$ sorting.
   - **Tip:** Store tuples `(priority, tie_breaker_counter, payload)` so equal priorities never compare unorderable payload objects!
3. **`functools.lru_cache` & `functools.cache`** — Memoization for pure functions:
   - Turns exponential overlapping subproblems (like recursive dynamic programming) into $O(n)$.
   - Inspect effectiveness via `func.cache_info()` and flush with `func.cache_clear()`.
   - **Caution:** Never decorate instance methods blindly with `@lru_cache` unless you understand that caching `self` holds strong references to instances and can leak memory!

---

## 6. Runnable Examples

All examples use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_refcount_gc_and_weakref.py](./examples/001_refcount_gc_and_weakref.py)
- **Purpose:** Demonstrates `sys.getrefcount`, creating an unreachable reference cycle (`Node-A <-> Node-B`) that survives `del` until `gc.collect()` reclaims it, and automatic eviction in a `weakref.WeakValueDictionary` cache.
- **Run (Windows):** `cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/001_refcount_gc_and_weakref.py`
- **Run (Linux/macOS):** `python3 017_Python_Internals_Memory_and_Performance/examples/001_refcount_gc_and_weakref.py`
- **Input:** Self-contained objects and weak references.
- **Expected Output Summary:** Shows refcount stepping `2 → 4 → 2`, confirms `weak_a()` and `weak_b()` stay alive immediately after `del` and become `None` after `gc.collect()`, and confirms `doc-1` evicts automatically from `WeakValueDictionary`.
- **Limitations:** Reference-counting semantics are specific to CPython (PyPy uses tracing GC without refcounting).

### Example 002: [002_slots_memory_and_complexity.py](./examples/002_slots_memory_and_complexity.py)
- **Purpose:** Measures `sys.getsizeof` savings of `__slots__` vs a regular `__dict__` class, benchmarks $O(n)$ `list` vs $O(1)$ `set` membership, and benchmarks $O(n)$ `list.pop(0)` vs $O(1)$ `deque.popleft()`.
- **Run (Windows):** `cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/002_slots_memory_and_complexity.py`
- **Run (Linux/macOS):** `python3 017_Python_Internals_Memory_and_Performance/examples/002_slots_memory_and_complexity.py`
- **Input:** In-memory benchmarks (30,000-item lookup test; 20,000-item FIFO pop test).
- **Expected Output Summary:** Shows `SlottedPoint` (56 B) saving ~288 B per instance vs `RegularPoint` (object + `__dict__` = 344 B), `set` beating `list` lookup by >1,000x, and `deque.popleft()` beating `list.pop(0)` by >300x.
- **Limitations:** `sys.getsizeof` measures shallow memory of an object (not nested referenced values); absolute timings vary by CPU.

### Example 003: [003_bisect_heapq_and_caching.py](./examples/003_bisect_heapq_and_caching.py)
- **Purpose:** Demonstrates $O(\log k)$ grade bucketing and `insort` with `bisect`, priority-queue scheduling and Top-3 latency extraction with `heapq`, and memoizing `fib(30)` with `functools.lru_cache`.
- **Run (Windows):** `cmd /c py -3.12 017_Python_Internals_Memory_and_Performance/examples/003_bisect_heapq_and_caching.py`
- **Run (Linux/macOS):** `python3 017_Python_Internals_Memory_and_Performance/examples/003_bisect_heapq_and_caching.py`
- **Input:** Sample scores, priority tasks, latency numbers, and `fib(30)`.
- **Expected Output Summary:** Maps all test scores accurately, drains tasks strictly in `P1 -> P2 -> P3` order, extracts `[420, 310, 195]`, and speeds up `fib(30)` from ~350 ms to <0.1 ms with `CacheInfo(hits=28, misses=31)`.
- **Limitations:** `lru_cache` requires all arguments to be hashable (`tuple`, `str`, `int`, `frozenset` — not `list` or `dict`).

---

## 7. Common Mistakes & Pitfalls

1. **Premature micro-optimization before profiling**: Replacing clean code with cryptic hacks without checking `cProfile` rarely fixes the real bottleneck (which is usually I/O, SQL queries, or an $O(n^2)$ loop).
2. **Using `list.pop(0)` in BFS or task queues**: Turns an $O(n)$ algorithm into $O(n^2)$ silently! Always use `collections.deque`.
3. **Applying `@lru_cache` to instance methods on short-lived objects**: The cache keeps strong references to `self`, preventing instances from ever being garbage collected.
4. **Assuming `sys.getsizeof(my_list)` returns total deep memory**: It only reports the container's pointer array size, not the size of the objects stored inside it.
5. **Forgetting tie-breakers in `heapq`**: Pushing `(priority, custom_obj)` crashes with `TypeError` the moment two items share the same priority if `custom_obj` does not implement `<`.
6. **Passing unhashable arguments (`list`, `dict`) to `@lru_cache`**: Raises `TypeError: unhashable type`. Convert inputs to `tuple` or `frozenset` first.

---

## 8. Mini Practice Exercises

1. **Inspect Bytecode with `dis`:** Write two functions — one summing squares with a `for` loop and another with a generator expression — and inspect both with `dis.dis(...)`. Compare their timing on 200,000 integers using `time.perf_counter()`.
2. **Memory Benchmark with `@dataclass(slots=True)`:** Measure peak memory via `tracemalloc` when allocating 100,000 regular dataclass instances vs 100,000 `@dataclass(slots=True)` instances and compute the percentage reduction.
3. **Streaming Top-K with `heapq`:** Given a generator yielding 500,000 random floats, find the 5 largest numbers in $O(n \log 5)$ time and $O(5)$ memory without ever storing all 500,000 numbers in a list.
