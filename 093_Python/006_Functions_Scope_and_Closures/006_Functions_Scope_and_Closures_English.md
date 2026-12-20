# Chapter 006: Functions, Parameter Kinds, Scope (LEGB), and Closures

> **Language:** English | [Persian](006_Functions_Scope_and_Closures_Persian.md)  
> **Course Navigation:** [Previous: Chapter 005 — Strings, Unicode & Regex](../005_Strings_Unicode_and_Regex/005_Strings_Unicode_and_Regex_English.md) | [Course Index](../README_English.md) | [Next: Chapter 007 — Modules, Packages & Environments](../007_Modules_Packages_and_Environments/007_Modules_Packages_and_Environments_English.md)

---

## 1. Functions as First-Class Objects

In Python, functions are **first-class objects** (`types.FunctionType`). Every function can be:
- Assigned to variables and stored in lists or dictionaries (great for command dispatch tables).
- Passed as an argument to another function (higher-order functions like `sorted(..., key=...)`).
- Returned dynamically from another function (factories and decorators).
- Inspected at runtime (`fn.__name__`, `fn.__doc__`, `fn.__defaults__`, `fn.__annotations__`, `fn.__closure__`).

### Clean Function Design Principles
- **Single Responsibility:** Each function should perform one cohesive job cleanly.
- **Explicit Return Values & Type Hints:** Always annotate parameters and return types on public APIs (`def calculate_tax(amount: float, rate: float = 0.09) -> float:`). Remember that a function without an explicit `return` statement implicitly returns `None`.
- **Call by Object Reference (Call by Sharing):** Arguments pass object references into the function's local namespace. Rebinding a parameter inside the function never alters the caller's variable, whereas **mutating** a mutable argument (`list`, `dict`) *does* mutate the caller's object.

---

## 2. All Five Parameter Kinds & Signature Design

Python gives library and application authors fine-grained control over how callers invoke functions:

```python
def f(pos_only, /, standard, *args, kw_only, **kwargs):
    ...
```

1. **Positional-Only (`/` — PEP 570, Python 3.8+):** Parameters before `/` *cannot* be passed by keyword. Useful when parameter names are meaningless (e.g., `len(obj, /)`) or when you want freedom to rename internal parameters without breaking callers—and prevents name collisions with `**kwargs`.
2. **Positional-or-Keyword (standard):** Accepted either positionally or by name.
3. **Var-Positional (`*args`):** Collects extra positional arguments into a `tuple`.
4. **Keyword-Only (`*`):** Parameters after `*` (or `*args`) *must* be passed by name. Ideal for boolean flags and options (`verify_tls=True`, `retries=3`) so call sites stay self-documenting instead of cryptic `connect(url, True, False, 3)`.
5. **Var-Keyword (`**kwargs`):** Collects extra keyword arguments into a `dict`.

### The Mutable Default Argument Trap (Critical!)
In Python, default parameter values are evaluated **once when the `def` statement executes**—NOT on each call—and stored on `func.__defaults__`.

```python
# BUGGY: Every call shares the SAME list object!
def append_tag(tag: str, tags: list[str] = []) -> list[str]:
    tags.append(tag)
    return tags

# SAFE: Allocate a fresh list inside the function body
def append_tag(tag: str, tags: list[str] | None = None) -> list[str]:
    resolved = [] if tags is None else list(tags)
    resolved.append(tag)
    return resolved
```

Never use mutable objects (`[]`, `{}`, `set()`, or mutable class instances) as default parameter values. Always use `None` (or a dedicated sentinel) and initialize inside the function body.

---

## 3. Scope Resolution (LEGB), `global`, `nonlocal`, and Closures

Python resolves every unqualified variable name statically at compile time using the **LEGB rule**:
1. **L — Local:** Names assigned inside the current function (or comprehension).
2. **E — Enclosing:** Names in any lexically enclosing outer function(s).
3. **G — Global:** Top-level names defined in the current module.
4. **B — Built-in:** Preloaded names in the `builtins` module (`len`, `sum`, `Exception`, `True`).

### Assignment Creates a Local Variable (and `UnboundLocalError`)
If a variable is assigned *anywhere* inside a function body (`x = ...` or `x += 1`), Python's compiler marks `x` as **local** for the entire function—even on lines *before* the assignment! Reading `x` before assigning it raises `UnboundLocalError`.
- **`nonlocal x`:** Tells Python that `x` refers to a variable in the nearest enclosing function scope so you can rebind it.
- **`global x`:** Tells Python that `x` refers to the module-level global variable. Avoid `global` mutable state in production systems—prefer passing state explicitly, returning values, or encapsulating state in a class/closure.

### Closures and the Late-Binding Loop Pitfall
A **closure** is a nested function that remembers variables from its enclosing lexical scope even after the outer function has returned. CPython stores captured variables in `cell` objects accessible via `fn.__closure__`.

**Classic Pitfall — Late Binding in Loops:**
Closures look up captured variables **when the inner function is called**, not when it is created:

```python
# BUG: All 4 lambdas reference the SAME loop variable `i` (final value = 3)
funcs = [lambda x: x * i for i in range(4)]
# [fn(10) for fn in funcs] -> [30, 30, 30, 30] !

# FIX: Capture `i` eagerly via a default argument (or functools.partial)
funcs = [lambda x, i=i: x * i for i in range(4)]
# [fn(10) for fn in funcs] -> [0, 10, 20, 30]
```

---

## 4. Higher-Order Functions & `functools` Power Tools

Python's `functools` module turns first-class functions into clean, production-ready building blocks:

1. **`functools.partial(func, *args, **kwargs)`:** Freezes a subset of arguments to produce a specialized callable with a cleaner signature (often clearer and picklable compared to `lambda`).
2. **`@functools.lru_cache(maxsize=128)` (and `@cache` in 3.9+):** Memoizes pure functions whose arguments are hashable, turning exponential recursion (like naive Fibonacci $O(2^n)$) into $O(n)$. Inspect hit/miss metrics via `fn.cache_info()` and reset with `fn.cache_clear()`.
3. **`@functools.singledispatch`:** Implements clean type-based function overloading on the first argument, eliminating sprawling `if isinstance(x, ...): elif isinstance(...):` chains and following the Open/Closed Principle.
4. **`functools.reduce(fn, iterable, initial)`:** Cumulatively folds a sequence (ideal for composing a sequence of transformation functions; prefer built-in `sum()`, `any()`, `all()`, `math.prod()` for simple numeric reductions).

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on Python 3.10+.

### Example 001: [001_parameter_kinds_and_mutable_default_trap.py](examples/001_parameter_kinds_and_mutable_default_trap.py)
- **Purpose:** Exercises all five parameter kinds (`/`, standard, `*args`, `*`, `**kwargs`) in `build_request`, verifies `TypeError` on keyword misuse of positional-only arguments, and contrasts the mutable default argument bug (`__defaults__` inspection) against the `None` sentinel fix.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/001_parameter_kinds_and_mutable_default_trap.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 006_Functions_Scope_and_Closures/examples/001_parameter_kinds_and_mutable_default_trap.py
  ```
- **Expected Output Summary:** Prints structured request dictionary, caught positional-only `TypeError`, buggy shared list `['python', 'backend']` (`same_id=True`) stored in `__defaults__`, and isolated safe lists (`same_id=False`).
- **Limitations:** Positional-only `/` requires Python 3.8+.

### Example 002: [002_legb_scope_and_closures.py](examples/002_legb_scope_and_closures.py)
- **Purpose:** Traces LEGB resolution, builds two independent rate-tracker closures with `nonlocal` and inspects `__closure__` cells, and demonstrates the late-binding loop closure pitfall alongside its default-argument fix.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/002_legb_scope_and_closures.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 006_Functions_Scope_and_Closures/examples/002_legb_scope_and_closures.py
  ```
- **Expected Output Summary:** Prints L/E/G/B values, shows `tracker_a` exhausting its quota of 3 while `tracker_b` retains independent state, inspects cell values, and contrasts buggy `[30, 30, 30, 30]` against fixed `[0, 10, 20, 30]`.
- **Limitations:** Stateful closures work best for 1–2 private variables; once behavior requires multiple methods or serialization, switch to a `class` or `dataclass`.

### Example 003: [003_higher_order_and_functools.py](examples/003_higher_order_and_functools.py)
- **Purpose:** Demonstrates returning predicates from factories, specializing functions with `functools.partial`, memoizing `fibonacci(35)` with `@lru_cache` and inspecting `cache_info()`, polymorphic dispatching with `@singledispatch`, and chaining string normalizers via `reduce`.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/003_higher_order_and_functools.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 006_Functions_Scope_and_Closures/examples/003_higher_order_and_functools.py
  ```
- **Expected Output Summary:** Prints filtered high-latency values, VIP discounted prices, `fibonacci(35) = 9,227,465` with cache hits/misses, type-specific `summarize()` strings, and `'senior_python_engineer'` from the `reduce` pipeline.
- **Limitations:** `@lru_cache` requires **hashable arguments** (passing a `list` or `dict` raises `TypeError`) and should never cache functions that mutate and return the same mutable object across calls.

---

## 6. Common Mistakes & Pitfalls

1. **Using Mutable Default Arguments (`def f(items=[]):`):**
   - *Mistake:* State silently leaks across completely unrelated calls.
   - *Fix:* Default to `None` and create a fresh container inside the function.
2. **Shadowing Built-In Names (`list`, `dict`, `id`, `str`, `sum`):**
   - *Mistake:* Naming a local parameter `list = [1, 2]` breaks subsequent calls to `list(...)` inside that scope.
   - *Fix:* Use descriptive names (`items`, `user_id`, `total`) or a trailing underscore (`id_`, `type_`) when unavoidable.
3. **Triggering `UnboundLocalError` by Rebinding a Global/Outer Variable:**
   - *Mistake:* Writing `count += 1` inside a function without declaring `nonlocal count` (or better, passing and returning `count`).
4. **Late-Binding Closures Inside Loops (`for` / comprehensions):**
   - *Mistake:* Creating callbacks in a loop that all reference the loop's final variable value.
   - *Fix:* Capture via default parameter (`lambda x, i=i: ...`) or `functools.partial`.
5. **Caching Unbounded or Non-Pure Functions with `@lru_cache(maxsize=None)`:**
   - *Mistake:* Caching functions with dynamic inputs (like user IDs or timestamps) with `maxsize=None` causes an unbounded memory leak; applying `@lru_cache` to an instance method also retains `self` in the cache, preventing garbage collection.
   - *Fix:* Always set a sensible `maxsize` for bounded memory and cache pure functions (or static helpers) rather than heavyweight instances.

---

## 7. Mini Practice Exercises

1. **Configurable Retry Decorator/Factory Preview:** Write a higher-order function `make_clamped_scaler(low: float, high: float)` that returns a function `scale(value: float) -> float` clamping any input cleanly into `[low, high]`. Test two independent scalers side by side.
2. **Thread-Safe-Style Running Statistics Closure:** Using `nonlocal`, write `make_running_average()` returning a function `add(sample: float) -> float` that keeps running `total` and `count` in closure cells and returns the updated average after each call (without storing the full list of samples).
3. **Polymorphic Serializer with `@singledispatch`:** Create a `to_log_string(value: object) -> str` generic function with `@singledispatch` and register specialized handlers for `int`, `float` (2 decimal places), `list` (comma-separated items), and `dict` (`k=v` sorted pairs).
