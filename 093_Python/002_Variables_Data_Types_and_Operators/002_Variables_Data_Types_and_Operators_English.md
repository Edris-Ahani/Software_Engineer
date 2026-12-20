# Chapter 002: Variables, Data Types, Object Model, and Operators

> **Language:** English | [Persian](002_Variables_Data_Types_and_Operators_Persian.md)  
> **Course Navigation:** [Previous: Chapter 001 — Introduction & Installation](../001_Introduction_and_Installation/001_Introduction_and_Installation_English.md) | [Course Index](../README_English.md) | [Next: Chapter 003 — Control Flow & Loops](../003_Control_Flow_and_Loops/003_Control_Flow_and_Loops_English.md)

---

## 1. Python's Object Model: Names, Objects, and References

In languages like C, a variable is a typed memory slot whose value is overwritten on assignment. **In Python, variables are not boxes—they are labels (references) bound to objects on the heap.**

Every Python object has three fundamental properties:
1. **Identity (`id(obj)`):** A unique integer that never changes during the object's lifetime (in CPython, its memory address).
2. **Type (`type(obj)`):** Determines supported operations and methods (e.g., `int`, `str`, `list`). Types belong to **objects**, not to variable names (**dynamic typing**).
3. **Value:** The data stored inside the object. Whether the value can change in place defines **mutability**.

Python is also **strongly typed**: it refuses implicit nonsensical conversions such as `"42" + 1` (raising `TypeError`) rather than silently coercing strings to numbers.

### Naming Conventions (PEP 8)
- `snake_case` for variables and functions (`total_amount`, `retry_count`).
- `UPPER_SNAKE_CASE` for module-level constants (`MAX_RETRIES`, `DEFAULT_TIMEOUT`).
- Leading underscore (`_internal_helper`) signals internal/private convention.

---

## 2. Core Built-In Scalar Types

| Type | Mutability | Examples | Key Engineering Notes |
| :--- | :--- | :--- | :--- |
| `int` | Immutable | `0`, `-42`, `1_000_000`, `0xFF`, `0b1010` | Arbitrary precision; never overflows 64-bit bounds. |
| `float` | Immutable | `3.14`, `1e-6`, `float("inf")` | IEEE-754 binary64 (53 bits significand); approximate for base-10 decimals. |
| `complex` | Immutable | `3 + 4j` | Built-in support for signal processing and engineering math. |
| `bool` | Immutable | `True`, `False` | Subclass of `int` (`True == 1`, `False == 0`). |
| `NoneType` | Immutable | `None` | Singleton representing absence of a value. Check with `is None`. |
| `str` | Immutable | `"hello"`, `'world'` | Sequence of Unicode code points (covered deeply in Chapter 005). |
| `bytes` | Immutable | `b"\x89PNG"` | Immutable sequence of raw 8-bit unsigned integers (`0..255`). |

### Numeric Precision: `float` vs. `Decimal` vs. `Fraction`
Because `float` uses binary floating-point (IEEE-754), numbers like `0.1` and `0.2` are infinite repeating fractions in base 2. Consequently:

```python
0.1 + 0.2 == 0.3  # False! Actual value is 0.30000000000000004
```

- **Scientific / general numeric code:** Use `float`, and compare with `math.isclose(a, b, rel_tol=1e-9, abs_tol=0.0)`.
- **Financial / accounting / billing code:** Always use `decimal.Decimal` constructed from **strings** (e.g., `Decimal("19.99")`), never from floats (`Decimal(0.1)` preserves the binary float error!).
- **Exact symbolic ratios:** Use `fractions.Fraction(1, 3)` when exact rational arithmetic is required.

---

## 3. Identity (`is`) vs. Equality (`==`) and Copy Semantics

- `a == b` calls `a.__eq__(b)` to compare **values**.
- `a is b` compares **object identity** (`id(a) == id(b)`), i.e., whether both names refer to the exact same object in memory.

### Why `is` Tricks Beginners
CPython caches small integers (typically `-5` through `256`) and interns certain identifier-like strings as an internal optimization. That means `a = 100; b = 100; a is b` evaluates to `True`, while `int("100000") is int("100000")` is `False`. **Rule:** Use `is` and `is not` **only** for singletons (`None`, `True`, `False`, or custom sentinel objects); use `==` for all value comparisons.

### Mutability, Aliasing, Shallow Copy, and Deep Copy
When you assign `b = a`, Python creates an **alias** pointing to the exact same object:
- For **immutable** objects (`int`, `str`, `tuple`, `frozenset`), operations like `x = x + 1` create a new object and rebind `x`, leaving aliases unaffected.
- For **mutable** objects (`list`, `dict`, `set`, `bytearray`), in-place mutations (`append`, `update`, `pop`) are immediately visible through every alias.

When copying nested mutable containers:
- **Shallow copy** (`copy.copy(obj)`, `obj.copy()`, or `list(obj)`): Allocates a new outer container, but still shares references to nested inner objects.
- **Deep copy** (`copy.deepcopy(obj)`): Recursively clones the outer container and all nested mutable objects, yielding a completely independent snapshot (at higher CPU and memory cost).

---

## 4. Operators, Precedence, and Special Semantics

### 4.1 Arithmetic Operators & Floor Division
Python provides `+`, `-`, `*`, `/` (true division—always returns `float`), `//` (floor division), `%` (modulo), and `**` (exponentiation, right-associative: `2 ** 3 ** 2 == 2 ** 9 == 512`).

**Crucial Difference from C/Java:** In Python, `//` floors toward **negative infinity** (not zero), and `%` always takes the sign of the divisor so the mathematical invariant `(a // b) * b + (a % b) == a` always holds:
- `-7 // 3 == -3` and `-7 % 3 == 2` (since `-3 * 3 + 2 == -7`).
- This makes `%` ideal for wrap-around indexing (such as circular buffers and clock arithmetic).

### 4.2 Bitwise Operators
`&` (AND), `|` (OR), `^` (XOR), `~` (bitwise NOT, where `~x == -(x + 1)`), `<<` (left shift), and `>>` (right shift). Widely used in permissions bitmasks, network protocols, and low-level binary formats.

### 4.3 Boolean Logic and Short-Circuiting
- `a and b`: Evaluates `a`; if falsy, returns `a` immediately without evaluating `b`; otherwise evaluates and returns `b`.
- `a or b`: Evaluates `a`; if truthy, returns `a` immediately without evaluating `b`; otherwise evaluates and returns `b`.
- `not a`: Always returns a `bool` (`True` or `False`).

Because `and` and `or` return the **actual deciding operand**, expressions like `host = env_host or "localhost"` are idiomatic—but beware when valid falsy values like `0`, `False`, or `""` are meaningful (use `if value is None:` instead).

### 4.4 Chained Comparisons
Python supports mathematical chaining: `0 <= x <= 100` is equivalent to `(0 <= x) and (x <= 100)`, except `x` is evaluated **only once**.

### 4.5 The Walrus Operator (`:=`, PEP 572)
Introduced in Python 3.8, the assignment expression `:=` assigns a value to a variable **inside** an expression and returns that value. It prevents redundant function calls inside `if`, `while`, and list comprehensions:

```python
if (n := len(items)) > 10:
    print(f"Batch too large: {n}")
```

Use `:=` judiciously to remove duplicated work, not to pack unreadable one-liners.

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on Python 3.10+.

### Example 001: [001_numeric_types_and_precision.py](examples/001_numeric_types_and_precision.py)
- **Purpose:** Demonstrates arbitrary-precision `int`, IEEE-754 `float` rounding (`0.1 + 0.2`), `math.isclose`, exact financial calculation using `Decimal` with `ROUND_HALF_EVEN`, and rational math using `Fraction`.
- **Input:** None (hardcoded demonstration values).
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/001_numeric_types_and_precision.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 002_Variables_Data_Types_and_Operators/examples/001_numeric_types_and_precision.py
  ```
- **Expected Output Summary:** Shows `2**128` (129 bits) and `30!`, proves `0.1 + 0.2 == 0.3` is `False` while `math.isclose` is `True`, computes exact subtotal `$59.97` + tax `$4.95` = `$64.92`, and confirms `Fraction(1, 3) + Fraction(1, 6) == 1/2`.
- **Limitations:** `Decimal` and `Fraction` are slower than hardware `float`; use them where exactness matters (finance, ratios) rather than massive matrix workloads.

### Example 002: [002_identity_mutability_and_references.py](examples/002_identity_mutability_and_references.py)
- **Purpose:** Contrasts `is` vs. `==`, demonstrates immutable string rebinding with `id()`, and compares direct aliasing, `copy.copy`, and `copy.deepcopy` on a nested dictionary/list structure.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/002_identity_mutability_and_references.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 002_Variables_Data_Types_and_Operators/examples/002_identity_mutability_and_references.py
  ```
- **Expected Output Summary:** Prints identity/equality booleans, shows string `id()` changing on concatenation, and clearly prints how `shallow` retains the original `"service"` string while unexpectedly reflecting the appended port `9090`, whereas `deep` remains completely isolated.
- **Limitations:** `copy.deepcopy` can be expensive on very large object graphs and cannot clone uncopyable OS resources such as open sockets or file handles.

### Example 003: [003_operators_and_walrus.py](examples/003_operators_and_walrus.py)
- **Purpose:** Shows `/` vs. `//` vs. `%` across positive/negative operands, models POSIX permission bits (`READ`, `WRITE`, `EXECUTE`), demonstrates short-circuit evaluation with call tracing, chained comparisons, and `:=` in comprehensions and conditionals.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 002_Variables_Data_Types_and_Operators/examples/003_operators_and_walrus.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 002_Variables_Data_Types_and_Operators/examples/003_operators_and_walrus.py
  ```
- **Expected Output Summary:** Prints a table confirming `(a // b) * b + (a % b) == a` for all sign combinations, binary bitmask transitions (`011` -> `101`), `evaluated=['A']` proving short-circuiting, and filtered stripped strings via `:=`.
- **Limitations:** Bitwise `~` operates on conceptually infinite two's-complement integers in Python, so masking with a fixed width (e.g., `& 0xFF`) is required when simulating fixed-width unsigned hardware registers.

---

## 6. Common Mistakes & Pitfalls

1. **Comparing Numbers or Strings with `is`:**
   - *Mistake:* `if count is 1000:` may fail unpredictably because CPython only interns small integers.
   - *Fix:* Always use `==` for value equality; reserve `is` for `None` and singletons.
2. **Using `float` for Currency or Passing a `float` into `Decimal()`:**
   - *Mistake:* `Decimal(0.1)` produces `Decimal('0.1000000000000000055511151231257827021181583404541015625')`.
   - *Fix:* Construct from strings: `Decimal("0.1")`.
3. **Mutating Shared Nested Lists Created via `[[0] * 3] * 3`:**
   - *Mistake:* `grid = [[0] * 3] * 3` puts three references to the **exact same inner list** into `grid`. Setting `grid[0][0] = 1` modifies all three rows!
   - *Fix:* Use a list comprehension: `grid = [[0] * 3 for _ in range(3)]`.
4. **Assuming `value or default` Works When `0` or `False` Is Valid:**
   - *Mistake:* `timeout = user_timeout or 30` turns an explicit `user_timeout = 0` into `30`.
   - *Fix:* Use `timeout = 30 if user_timeout is None else user_timeout`.
5. **Confusing Bitwise `&`/`|` with Logical `and`/`or`:**
   - *Mistake:* Writing `if a & b:` instead of `if a and b:` breaks short-circuiting and fails on non-integer types.

---

## 7. Mini Practice Exercises

1. **Invoice Calculator with `Decimal`:** Write a function `calculate_invoice(items: list[tuple[str, str, int]], tax_rate: str)` where each item is `(name, unit_price_str, qty)`. Compute subtotal, tax rounded to 2 decimal places (`ROUND_HALF_EVEN`), and grand total using `Decimal` only.
2. **2D Grid Aliasing Trap:** Create a 3x3 matrix once using `[[0] * 3] * 3` and once using `[[0] * 3 for _ in range(3)]`. Print the `id()` of each row in both matrices and show what happens when mutating cell `[0][1]`.
3. **Feature Flag Bitmask Manager:** Define 4 feature flags (`DARK_MODE`, `BETA_API`, `TELEMETRY`, `OFFLINE_SYNC`) as bit flags using `1 << n`. Write helper functions `enable_flag`, `disable_flag`, `toggle_flag`, and `has_flag` and verify all combinations.
