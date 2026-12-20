# Chapter 004: Core Data Structures, Complexity, and `collections`

> **Language:** English | [Persian](004_Core_Data_Structures_Persian.md)  
> **Course Navigation:** [Previous: Chapter 003 — Control Flow & Loops](../003_Control_Flow_and_Loops/003_Control_Flow_and_Loops_English.md) | [Course Index](../README_English.md) | [Next: Chapter 005 — Strings, Unicode & Regex](../005_Strings_Unicode_and_Regex/005_Strings_Unicode_and_Regex_English.md)

---

## 1. Choosing the Right Data Structure (Big-O Cheat Sheet)

Selecting the right container is one of the highest-leverage performance decisions in Python engineering. Below are CPython's average time complexities:

| Operation | `list` (Dynamic Array) | `tuple` (Fixed Array) | `deque` (Doubly Linked Blocks) | `dict` / `set` (Hash Table) |
| :--- | :--- | :--- | :--- | :--- |
| Index access `c[i]` | $O(1)$ | $O(1)$ | $O(n)$ (ends $O(1)$) | $O(1)$ average by key |
| Membership `x in c` | $O(n)$ | $O(n)$ | $O(n)$ | **$O(1)$ average** |
| Append right | $O(1)$ amortized | N/A | $O(1)$ | $O(1)$ average |
| Pop right | $O(1)$ | N/A | $O(1)$ | $O(1)$ average |
| Insert/Pop left (`0`) | **$O(n)$** (shifts all!) | N/A | **$O(1)$** | N/A |
| Sort (`Timsort`) | $O(n \log n)$ | `sorted()` -> $O(n \log n)$ | N/A | N/A |

**Engineering Rule of Thumb:**
- Need **fast membership tests (`x in pool`) or deduplication**? Use a `set`, never a `list` inside a loop (which turns an $O(n)$ algorithm into $O(n^2)$).
- Need a **FIFO queue or bounded sliding window**? Use `collections.deque`, never `list.pop(0)`.
- Need **key-value mapping**? Use `dict` (guaranteed to preserve **insertion order** since Python 3.7).
- Need **fixed heterogeneous records**? Use `tuple`, `namedtuple`, or `dataclass(frozen=True)`.

---

## 2. Lists, Tuples, Slicing, and Sorting

### Lists vs. Tuples
- **`list` (`[1, 2, 3]`):** Mutable dynamic array of object pointers (CPython over-allocates capacity geometrically so `.append()` is amortized $O(1)$). Best for homogeneous collections whose length changes.
- **`tuple` (`(1, 2, 3)`):** Immutable fixed-size array with slightly lower memory overhead. Often used as structured records (e.g., `(host, port)`) and as composite dictionary keys (provided all elements inside the tuple are hashable).
  - **Single-element tuple trap:** `(42)` is just the integer `42`; a 1-tuple requires a trailing comma: `(42,)`.

### Slicing (`seq[start:stop:step]`)
- `start` is inclusive, `stop` is exclusive, `step` defaults to `1`.
- Negative indices count from the end (`-1` is the last element).
- Slicing a `list` creates a **new shallow copy** of the selected sub-range (`items[:]` copies the outer list).
- `seq[::-1]` creates a reversed copy; for iteration without copying, prefer `reversed(seq)`.

### Sorting (`list.sort()` vs. `sorted()`)
Python uses **Timsort**, an adaptive, **stable** hybrid merge/insertion sort ($O(n \log n)$ worst case, $O(n)$ on already-sorted data):
- `items.sort(key=..., reverse=...)` mutates `items` in place and returns `None`.
- `sorted(iterable, key=..., reverse=...)` accepts *any* iterable and returns a brand-new `list`.
- Pass a tuple-returning `key` function (e.g., `key=lambda t: (t.priority, t.name)`) for clean multi-criteria sorting.

### Extended Unpacking & `namedtuple`
Starred unpacking (`first, *middle, last = record`) cleanly captures variable-length segments without manual index slicing. `collections.namedtuple` gives tuples readable field names while retaining tuple immutability, indexing, and unpacking.

---

## 3. Dictionaries, Sets, and Hashability

### Hash Tables Under the Hood
Both `dict` and `set` are implemented as compact open-addressing hash tables in CPython (since 3.6). Keys must be **hashable**:
1. They implement `__hash__()` returning an integer that **never changes during the object's lifetime**.
2. They implement `__eq__()` such that `a == b` implies `hash(a) == hash(b)`.

Immutable built-ins (`int`, `float`, `str`, `bytes`, `frozenset`, and tuples containing only hashable items) are hashable. Mutable containers (`list`, `dict`, `set`) are **unhashable** because mutating them would corrupt their hash-table slot.

### Essential Dictionary Patterns
- `d.get(key, default)`: Safe read without raising `KeyError`.
- `d.setdefault(key, default)`: Returns `d[key]` if present; otherwise inserts `default` and returns it (handy for grouping, though `defaultdict` is even cleaner).
- `merged = defaults | overrides` (PEP 584, Python 3.9+): Returns a new merged dictionary where right-hand keys overwrite left-hand keys; `d |= overrides` merges in place.
- **Dynamic Views (`.keys()`, `.values()`, `.items()`):** Return lightweight view objects that update live as the dictionary mutates, rather than allocating full lists. `.keys()` and `.items()` (when values are hashable) also support set operations (`&`, `|`, `-`).

### Sets and `frozenset`
- `set` (`{1, 2, 3}`): Mutable collection of unique hashable items. **Note:** `{}` creates an empty **`dict`**, NOT a set; always write `set()` for an empty set.
- Supports concise mathematical algebra: union (`|`), intersection (`&`), difference (`-`), symmetric difference (`^`), and subset/superset tests (`<=`, `<`, `>=`, `>`).
- `frozenset`: Immutable and hashable—ideal for caching or mapping order-independent groups of permissions/tags as dictionary keys.

---

## 4. Comprehensions and the `collections` Module

### Comprehensions
Comprehensions replace verbose `for` + `.append()` loops with readable, C-speed expressions:
- **List comprehension:** `[expr for item in iterable if condition]`
- **Dict comprehension:** `{k: v for k, v in iterable if condition}`
- **Set comprehension:** `{expr for item in iterable if condition}`

*Readability Limit:* Keep comprehensions to 1–2 clauses. If a comprehension has nested loops plus multiple complex conditions, a normal `for` loop is easier to read and debug.

### High-Value `collections` Containers
1. **`collections.deque`:** Double-ended queue with $O(1)$ `append`, `appendleft`, `pop`, `popleft`. Passing `maxlen=N` turns it into an automatic fixed-size sliding window or ring buffer.
2. **`collections.Counter`:** Dictionary subclass specialized for counting hashable objects, offering `.most_common(n)`, arithmetic (`c1 + c2`, `c1 - c2`), and returning `0` for missing keys.
3. **`collections.defaultdict(factory)`:** Automatically invokes `factory()` (such as `list`, `set`, or `int`) when accessing a missing key.
4. **`collections.ChainMap(*maps)`:** Groups multiple dicts into a single logical layered view (e.g., `CLI args -> ENV vars -> defaults`) without copying data.

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on Python 3.10+.

### Example 001: [001_lists_tuples_and_slicing.py](examples/001_lists_tuples_and_slicing.py)
- **Purpose:** Demonstrates list mutations, slicing (`[:3]`, `[-2:]`, `[::2]`, `[::-1]`, slice assignment), multi-key `sorted()` over `namedtuple` tasks, `_replace()`, single-element tuple syntax, and starred unpacking.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 004_Core_Data_Structures/examples/001_lists_tuples_and_slicing.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 004_Core_Data_Structures/examples/001_lists_tuples_and_slicing.py
  ```
- **Expected Output Summary:** Prints mutated and sliced lists, tasks sorted by `(priority, name)`, an updated `namedtuple` copy, and unpacked record fields (`timestamp`, `level`, `details`, `final_note`).
- **Limitations:** `namedtuple` fields cannot be mutated in place and lack built-in runtime type validation (use `dataclass` when you need mutability or methods).

### Example 002: [002_dicts_sets_and_hashing.py](examples/002_dicts_sets_and_hashing.py)
- **Purpose:** Demonstrates dict merging (`|`), `.get()`, live `.keys()` views, `.setdefault()` grouping, set algebra (`|`, `&`, `-`, `^`, `<=`), using `frozenset` as a hashable dictionary key, and catching `TypeError` when hashing a `list`.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 004_Core_Data_Structures/examples/002_dicts_sets_and_hashing.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 004_Core_Data_Structures/examples/002_dicts_sets_and_hashing.py
  ```
- **Expected Output Summary:** Prints merged configuration, live keys view reflecting `"workers"`, grouped tools dictionary, sorted set operations, order-independent `frozenset` role lookup (`"editor"`), and the `unhashable type: 'list'` error message.
- **Limitations:** `dict | dict` requires Python 3.9+. Remember `d.setdefault(k, expensive_call())` eagerly evaluates `expensive_call()` even when `k` already exists.

### Example 003: [003_comprehensions_and_collections.py](examples/003_comprehensions_and_collections.py)
- **Purpose:** Shows list/dict/set comprehensions, `deque(maxlen=3)` as a sliding window, `Counter.most_common(2)`, `defaultdict(list)` for log grouping, and `ChainMap` for layered configuration resolution.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
  ```
- **Expected Output Summary:** Prints comprehension results, last 3 events in `deque`, top HTTP status codes `(200, 5)` and `(404, 2)`/`(500, 2)`, grouped service logs, and layered `ChainMap` config (`workers=8, log_level=WARNING, timeout=30`).
- **Limitations:** Accessing a non-existent key on a `defaultdict` silently **inserts** a new default entry—avoid accidental reads when checking membership (use `key in d` first).

---

## 6. Common Mistakes & Pitfalls

1. **Writing `{}` Thinking It Creates an Empty Set:**
   - *Mistake:* `seen = {}; seen.add("a")` raises `AttributeError: 'dict' object has no attribute 'add'`.
   - *Fix:* Always write `seen = set()`.
2. **Assigning the Return Value of `list.sort()` or `list.append()`:**
   - *Mistake:* `ordered = nums.sort()` assigns **`None`** to `ordered`!
   - *Fix:* Either call `nums.sort()` as a statement, or use `ordered = sorted(nums)`.
3. **Using `list` for Repeated Membership Checks Inside Loops:**
   - *Mistake:* Checking `if user_id in blocked_list:` inside a 100,000-row loop runs in $O(n \times m)$ time.
   - *Fix:* Convert once (`blocked_set = set(blocked_list)`) for $O(1)$ average lookups.
4. **Accidental Key Creation on `defaultdict`:**
   - *Mistake:* Checking `if dd[missing_key]:` mutates `dd` by inserting `missing_key`.
   - *Fix:* Check `if missing_key in dd:` or use `dd.get(missing_key)`.
5. **Mutating a Dictionary's Keys While Iterating Over It:**
   - *Mistake:* Adding or deleting keys inside `for k in my_dict:` raises `RuntimeError: dictionary changed size during iteration`.
   - *Fix:* Iterate over a snapshot (`for k in list(my_dict):`) or construct a new dict with a comprehension.

---

## 7. Mini Practice Exercises

1. **Inverted Index Builder:** Given a dictionary mapping document IDs to lists of lowercase words (e.g., `{"doc1": ["python", "fast"], "doc2": ["python", "clean"]}`), build an inverted index using `defaultdict(set)` that maps each word to the set of document IDs containing it.
2. **Top-K Most Frequent Words with `Counter`:** Write a function that takes a list of sentences, splits them into normalized lowercase words, excludes a `set` of stop words (`{"the", "is", "a", "and", "of"}`), and returns the top 3 most frequent words via `Counter.most_common(3)`.
3. **Moving Average Stream with `deque`:** Implement a function `moving_averages(values: list[float], window_size: int) -> list[float]` using `collections.deque(maxlen=window_size)` that returns the rolling average after each new value arrives.
