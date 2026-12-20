# Chapter 003: Control Flow, Loops, and Structural Pattern Matching

> **Language:** English | [Persian](003_Control_Flow_and_Loops_Persian.md)  
> **Course Navigation:** [Previous: Chapter 002 — Variables, Data Types & Operators](../002_Variables_Data_Types_and_Operators/002_Variables_Data_Types_and_Operators_English.md) | [Course Index](../README_English.md) | [Next: Chapter 004 — Core Data Structures](../004_Core_Data_Structures/004_Core_Data_Structures_English.md)

---

## 1. Conditional Execution and Truthiness

Python's conditional branching uses `if`, `elif`, and `else` with clean indentation-delimited blocks. Unlike languages that require strictly boolean expressions inside `if (...)`, Python evaluates the **truthiness** of any object using `bool(obj)`.

### Built-In Falsy Values
Every object in Python is **truthy** *except*:
- Constants: `None`, `False`
- Zero of any numeric type: `0`, `0.0`, `0j`, `Decimal(0)`, `Fraction(0, 1)`
- Empty sequences and collections: `""`, `b""`, `()`, `[]`, `{}`, `set()`, `range(0)`
- Custom objects whose `__bool__()` returns `False`, or (if `__bool__` is undefined) whose `__len__()` returns `0`.

**Subtle Watch-Out:** Non-empty strings like `"False"` or `"0"`, and non-empty containers like `[False]` or `[None]`, are all **truthy**!

### Conditional (Ternary) Expressions
For simple single-line selections, Python provides:

```python
label = "adult" if age >= 18 else "minor"
```

Avoid nesting ternary expressions—switch back to standard `if`/`elif`/`else` whenever readability drops.

### Guard Clauses (Early Returns)
In production software, deeply nested `if` pyramids ("arrow anti-pattern") obscure the happy path. Prefer **guard clauses** that validate preconditions and return (or raise) early, keeping the core logic flat at the main indentation level.

---

## 2. Iteration: `for`, `while`, `range`, `enumerate`, and `zip`

Python's `for` loop is a **for-each** loop driven by the **Iterator Protocol** (`__iter__` and `__next__`). It iterates directly over elements of any iterable—lists, tuples, strings, dictionaries, files, or lazy generators—without manual index counters.

### Key Built-In Iteration Tools
1. **`range(start, stop, step)`:** Lazy arithmetic sequence taking $O(1)$ memory regardless of length (`range(10_000_000)` does *not* allocate 10 million integers in memory).
2. **`enumerate(iterable, start=0)`:** Yields `(index, item)` pairs lazily. Always prefer `for idx, item in enumerate(items):` over `for idx in range(len(items)):`.
3. **`zip(*iterables, strict=False)`:** Pairs elements from multiple iterables in lockstep.
   - By default (`strict=False`), `zip` silently stops at the shortest iterable—a common source of silent data truncation bugs!
   - Since **Python 3.10**, passing **`strict=True`** raises `ValueError` immediately if the input iterables differ in length. Prefer `strict=True` whenever inputs are expected to align 1-to-1.

### Loop Control: `break`, `continue`, `pass`, and `for...else`
- `break`: Immediately exits the innermost enclosing loop.
- `continue`: Skips the remainder of the current iteration and jumps to the next item.
- `pass`: A syntactic no-op placeholder (used in empty stubs or abstract branches).
- **`for...else` / `while...else`:** The `else` clause executes **if and only if the loop terminated naturally without hitting `break`**. Think of it as a **"no-break"** clause—ideal for search loops (such as checking divisors for primality or scanning records for a match) without needing an awkward `found = False` boolean flag.

---

## 3. Structural Pattern Matching (`match` / `case`, Python 3.10+)

Introduced in **PEP 634** (Python 3.10), `match` / `case` is **far more than a C-style `switch` statement**. It inspects the **shape (structure)** of data and simultaneously destructures and binds variables inside a matched branch.

### Core Pattern Categories
1. **Literal & Wildcard Patterns:** Match exact constants (`200`, `"quit"`, `None`) or catch everything with `_` (which matches without binding).
2. **Capture & AS Patterns:** Bare names bind values (`case ["move", dx, dy]:`), while `pattern as name` captures a sub-pattern (`case ["quit" | "exit" as cmd]:`).
3. **OR Patterns (`|`):** Match any of several alternatives (`"north" | "south" | "east" | "west"`).
4. **Sequence Patterns:** Match lists/tuples by length and structure, supporting star unpacking (`case ["tag", target, *tags]:`). Note: `str` and `bytes` are intentionally **not** treated as sequence patterns.
5. **Mapping Patterns:** Match dictionaries by required keys (`case {"type": "user_created", "id": int(uid), **extra}:`). Extra keys in the input dictionary are ignored by default unless captured with `**extra`.
6. **Class Patterns:** Match instances by type and attributes—especially clean with `dataclass` types (`case MetricEvent(name=n, value=v, unit="%"):`).
7. **Guards (`if condition`):** Add an extra boolean predicate evaluated *after* the structural pattern matches (`if val >= 90.0`). If the guard fails, matching continues to the next `case`.

### Real-World Use Cases for `match`/`case`
- Routing typed domain events, webhook payloads, and JSON API messages.
- Building AST interpreters, expression evaluators, and protocol/CLI command parsers.
- Handling multi-variant state machine transitions cleanly.

---

## 4. Runnable Examples

All examples use only the Python standard library and run cleanly on Python 3.10+.

### Example 001: [001_conditionals_and_truthiness.py](examples/001_conditionals_and_truthiness.py)
- **Purpose:** Evaluates built-in falsy/truthy values and a custom `JobQueue` class implementing `__bool__`, classifies HTTP status codes using `elif` and ternary expressions, and demonstrates guard clauses in `process_payment`.
- **Input:** None (built-in test vectors).
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 003_Control_Flow_and_Loops/examples/001_conditionals_and_truthiness.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 003_Control_Flow_and_Loops/examples/001_conditionals_and_truthiness.py
  ```
- **Expected Output Summary:** Prints truthiness verdicts for 12 values (highlighting `"0"` and `[False]` as `TRUTHY`, empty `JobQueue` as `FALSY`), HTTP status classifications, and 4 payment validation outcomes.
- **Limitations:** Custom `__bool__` must always return an actual `bool` (`True` or `False`); returning another type raises `TypeError`.

### Example 002: [002_loops_enumerate_zip_and_else.py](examples/002_loops_enumerate_zip_and_else.py)
- **Purpose:** Demonstrates `enumerate(..., start=1)`, `zip(..., strict=True)` catching mismatched lengths, `for...else` in a prime search helper, and a bounded `while` exponential-backoff retry loop.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 003_Control_Flow_and_Loops/examples/002_loops_enumerate_zip_and_else.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 003_Control_Flow_and_Loops/examples/002_loops_enumerate_zip_and_else.py
  ```
- **Expected Output Summary:** Prints ranked service latency rows, catches `ValueError` from mismatched `zip(strict=True)`, finds `None` then `17` via `for...else`, and simulates 3 retry attempts before succeeding.
- **Limitations:** `zip(..., strict=True)` requires Python 3.10 or newer.

### Example 003: [003_structural_pattern_matching.py](examples/003_structural_pattern_matching.py)
- **Purpose:** Uses `match`/`case` to dispatch CLI command token lists (with OR patterns, `as`, `*tags`, and guards) and heterogeneous API/telemetry payloads (mapping patterns with `**extra` and `MetricEvent` dataclass patterns).
- **Input:** None (predefined commands and payloads).
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 003_Control_Flow_and_Loops/examples/003_structural_pattern_matching.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 003_Control_Flow_and_Loops/examples/003_structural_pattern_matching.py
  ```
- **Expected Output Summary:** Prints dispatched command messages for 6 commands and routed audit/metric/alert strings for 5 heterogeneous payloads.
- **Limitations:** Structural pattern matching requires Python 3.10+. Dotted names (like `Status.OK`) match by value, whereas bare names (like `OK`) act as **capture variables**!

---

## 5. Common Mistakes & Pitfalls

1. **Mutating a List While Iterating Over It:**
   - *Mistake:* Calling `items.remove(x)` inside `for x in items:` shifts indices and skips elements silently.
   - *Fix:* Build a filtered list (`items = [x for x in items if keep(x)]`) or iterate over a copy (`for x in items.copy():`).
2. **Bare Variable Capture Trap in `match` / `case`:**
   - *Mistake:*
     ```python
     STATUS_OK = 200
     match code:
         case STATUS_OK:  # BUG! Captures ANY value into local variable STATUS_OK!
             ...
     ```
   - *Fix:* Use dotted attributes (e.g., an `Enum` such as `HTTPStatus.OK`) because PEP 634 treats dotted names as value patterns, not capture variables.
3. **Silent Truncation with `zip()`:**
   - *Mistake:* Zipping two lists of length 10 and 9 without `strict=True` silently drops the 10th element.
   - *Fix:* Use `zip(a, b, strict=True)` (or `itertools.zip_longest` when unequal lengths are intentional).
4. **Misreading `for...else` as "Else When Empty":**
   - *Mistake:* Assuming the `else` block runs when the iterable is empty. It runs whenever the loop completes **without executing `break`** (which *includes* empty iterables, as well as non-empty loops that never hit `break`).
5. **Forgetting a Loop Termination Update in `while`:**
   - *Mistake:* Using `continue` before incrementing the counter inside a `while` loop causes an infinite loop.
   - *Fix:* Update loop state before `continue`, or prefer `for` loops with `range` whenever iteration count is bounded.

---

## 6. Mini Practice Exercises

1. **Expression Evaluator with `match`/`case`:** Write a recursive function `eval_expr(node)` that evaluates nested tuple AST nodes such as `("add", ("mul", 2, 5), ("sub", 10, 3))` using `match`/`case` for `"add"`, `"sub"`, `"mul"`, `"div"` (guarding against division by zero), and numeric literals.
2. **Retry Loop with `while...else`:** Write a function `run_with_retries(attempts_outcomes: list[bool]) -> str` that iterates through simulated outcomes, breaks immediately on `True`, and uses `while...else` (or `for...else`) to return `"FAILED_AFTER_RETRIES"` only if every attempt was `False`.
3. **Parallel Data Validator:** Given three lists (`user_ids`, `emails`, `roles`), iterate over them using `enumerate` and `zip(..., strict=True)`. Skip rows where `email` does not contain `"@"` using `continue`, stop early with `break` if a `"suspended"` role is encountered, and report the index of every valid row.
