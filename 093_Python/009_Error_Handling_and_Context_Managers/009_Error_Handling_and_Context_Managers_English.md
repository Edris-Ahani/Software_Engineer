# Chapter 009: Error Handling and Context Managers

> **Language:** English | [Persian](009_Error_Handling_and_Context_Managers_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 008: Files, Serialization, and Paths](../008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_English.md) | [Chapter 010: Object-Oriented Programming →](../010_Object_Oriented_Programming/010_Object_Oriented_Programming_English.md)

---

## 1. Python's Exception Hierarchy & Designing Custom Exceptions

Errors in Python are objects organized under `BaseException`:

```text
BaseException
├── SystemExit           (raised by sys.exit())
├── KeyboardInterrupt    (raised by Ctrl+C)
├── GeneratorExit        (raised when a generator closes)
└── Exception            <-- Inherit ALL application exceptions from here!
    ├── ValueError
    ├── TypeError
    ├── LookupError (KeyError, IndexError)
    ├── OSError (FileNotFoundError, PermissionError, TimeoutError)
    └── RuntimeError
```

**Golden Rule:** Never catch bare `except:` or `except BaseException:` in normal application code—doing so swallows `KeyboardInterrupt` (Ctrl+C) and `SystemExit`, making your program impossible to stop cleanly. Always inherit custom domain exceptions from `Exception`.

### Designing a Domain Exception Hierarchy

Create a single base exception for your package or subsystem (e.g., `BillingError(Exception)`) and derive specific subclasses (`InvalidAmountError`, `AccountNotFoundError`, `InsufficientFundsError`). This gives callers clean granularity: they can catch a specific subclass to recover, or catch `BillingError` at a boundary layer to translate errors into HTTP responses or logs.

---

## 2. Full `try / except / else / finally` Semantics

Every clause in Python's `try` statement has a distinct responsibility:

- **`try`**: Keep this block as **narrow** as possible—wrap only the statement(s) expected to raise the specific exception so unrelated bugs are not accidentally caught.
- **`except SpecificError as exc`**: Runs only when a matching exception is raised inside `try`.
- **`else`**: Runs **only if `try` succeeded without raising an exception**. Placing success-path logic in `else` prevents exceptions thrown by the success path from being wrongly caught by the preceding `except` clauses.
- **`finally`**: Runs **always** (on success, handled exception, unhandled exception, or even `return`/`break`), guaranteeing cleanup.

### Exception Chaining: `raise ... from exc` vs. `raise ... from None`

When translating a low-level exception into a domain exception (for example, turning `ValueError` into `InvalidAmountError`):

- **`raise InvalidAmountError("...") from exc`**: Sets `__cause__ = exc`. Python prints both tracebacks ("The above exception was the direct cause..."), preserving debugging root cause.
- **`raise AccountNotFoundError("...") from None`**: Sets `__suppress_context__ = True`, intentionally hiding noisy low-level implementation details (like an internal `KeyError`) from the traceback presented to end users.

### EAFP vs. LBYL

- **LBYL (Look Before You Leap):** Check preconditions up front (`if key in d and d[key].isdigit(): ...`). Vulnerable to TOCTOU (Time-of-Check to Time-of-Use) race conditions in file and network operations, and often misses subtle edge cases (like negative numbers failing `.isdigit()`).
- **EAFP (Easier to Ask for Forgiveness than Permission):** Attempt the operation directly inside a narrow `try/except` block (`try: return int(d[key]) except (KeyError, ValueError): ...`). Idiomatic in Python because `try` blocks have near-zero runtime overhead on Python 3.11+ when no exception occurs.

---

## 3. Context Managers and the `with` Protocol

A **context manager** guarantees deterministic setup and teardown around a code block—even if an exception occurs, a `return` executes, or a loop breaks early. Files, locks, database transactions, network sockets, and temporary directories all rely on this protocol.

### Class-Based Context Managers (`__enter__` / `__exit__`)

```python
class ManagedResource:
    def __enter__(self):
        # Acquire resource and return the bound object (`as target`)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        # Always runs when exiting the `with` block
        # Return True to suppress the exception; False/None to propagate it
        return False
```

When an exception occurs inside the `with` body, Python passes `(exc_type, exc_val, exc_tb)` to `__exit__`. Returning a falsy value (`False` or `None`) lets the exception propagate normally—which is almost always what you want. Returning `True` swallows the exception and should only be used for intentional suppression utilities like `contextlib.suppress`.

### Generator-Based Context Managers (`@contextlib.contextmanager`)

For simple setup/teardown workflows, `@contextlib.contextmanager` turns a single-`yield` generator function into a full context manager:

```python
from contextlib import contextmanager

@contextmanager
def temporary_flag(state: dict[str, bool], key: str):
    previous = state.get(key, False)
    state[key] = True
    try:
        yield state
    finally:
        state[key] = previous
```

**Critical detail:** Always wrap `yield` in `try ... finally` (or `try ... except ... else`)! If the body of the `with` block raises an exception, Python injects that exception directly at the `yield` line. Without `try/finally`, cleanup code after `yield` would be skipped.

---

## 4. Dynamic Resources with `contextlib.ExitStack` and `suppress`

When you know the exact resources up front, you can write `with open(a) as fa, open(b) as fb:`. When the number of resources is **dynamic** (e.g., opening a runtime list of $N$ files or conditionally acquiring locks), use **`contextlib.ExitStack`**:

- `stack.enter_context(cm)`: Enters `cm` and registers its `__exit__` on the stack.
- `stack.callback(fn, *args)`: Registers an arbitrary cleanup function.
- **Strict LIFO teardown**: All registered exits and callbacks unwind in reverse (Last-In, First-Out) order—even if the 4th resource fails to open, resources 3, 2, and 1 are cleanly closed.
- **`contextlib.suppress(*exceptions)`**: Expressively replaces noisy `try: path.unlink() except FileNotFoundError: pass` blocks with `with suppress(FileNotFoundError): path.unlink()`.

---

## 5. Runnable Examples

### Example 1: [`001_custom_exceptions_and_chaining.py`](examples/001_custom_exceptions_and_chaining.py)
- **Purpose:** Demonstrates a domain exception hierarchy (`BillingError` and subclasses), full `try/except/else/finally` execution order, explicit chaining (`raise ... from exc`) vs. suppression (`from None`), and an EAFP vs. LBYL comparison on negative integer strings.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py`
  - Linux/macOS: `python3 009_Error_Handling_and_Context_Managers/examples/001_custom_exceptions_and_chaining.py`
- **Input:** None (runs four billing scenarios and two config parsing cases).
- **Expected output summary:** Shows one successful charge (`new balance=$74.50`), three handled domain exceptions displaying `__cause__` and `__suppress_context__`, audit log running in `finally` every time, and EAFP properly parsing `"-1"` where LBYL `.isdigit()` falls back to `3`.
- **Limitations:** Uses an in-memory dictionary for accounts rather than a transactional database.

### Example 2: [`002_context_managers_class_and_decorator.py`](examples/002_context_managers_class_and_decorator.py)
- **Purpose:** Implements a class-based `ExecutionTimer` (`__enter__`/`__exit__`) that logs success/failure status and elapsed milliseconds, alongside a `@contextmanager` `dict_transaction` providing commit/rollback guarantees.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py`
  - Linux/macOS: `python3 009_Error_Handling_and_Context_Managers/examples/002_context_managers_class_and_decorator.py`
- **Input:** None.
- **Expected output summary:** Prints elapsed time for `sum-of-squares`, commits dictionary changes (`{'apples': 7, 'oranges': 5, 'bananas': 12}`), then raises `ValueError` inside a nested transaction and proves `inventory` rolls back to its exact pre-failure state.
- **Limitations:** `store.copy()` performs a shallow copy; nested mutable objects inside the dict would require `copy.deepcopy()`.

### Example 3: [`003_exit_stack_and_cleanup.py`](examples/003_exit_stack_and_cleanup.py)
- **Purpose:** Opens a dynamic list of files simultaneously via `contextlib.ExitStack`, merges them into an output file, demonstrates LIFO teardown order (`['resource-3', 'resource-2', 'resource-1']`) when an error interrupts execution, and shows `contextlib.suppress(FileNotFoundError)`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py`
  - Linux/macOS: `python3 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py`
- **Input:** None (creates and cleans up temporary files automatically).
- **Expected output summary:** Merges 3 input files into 6 prefixed lines, triggers cleanup callback, prints LIFO teardown order `['resource-3', 'resource-2', 'resource-1']`, and cleanly ignores deleting a nonexistent file.
- **Limitations:** Opening thousands of simultaneous file handles can hit the OS open-file descriptor limit (`ulimit -n`); process sequentially unless concurrent access is required.

---

## 6. Common Mistakes & Pitfalls

1. **Swallowing exceptions silently (`except Exception: pass`):** Hides real bugs and makes failures impossible to diagnose. At minimum, catch specific exceptions and log or handle them explicitly.
2. **Putting `return` inside `finally`:** A `return` or `break` inside `finally` silently discards any active exception propagating out of `try`/`except`! Never `return` from `finally`.
3. **Forgetting `try/finally` around `yield` in `@contextmanager`:** Causes resource leaks whenever an exception happens inside the `with` block.
4. **Using `assert` for runtime input validation:** Assertions are stripped completely when Python runs with `-O` (optimized bytecode). Always raise `ValueError` or `TypeError` for input validation.
5. **Re-raising with `raise exc` instead of bare `raise`:** Inside an `except` block, bare `raise` preserves the original traceback cleanly without adding an extra frame.

---

## 7. Practice Exercises

1. **Temporary Working Directory Manager:** Write a `@contextmanager` named `working_directory(path: Path)` that saves `Path.cwd()`, calls `os.chdir(path)`, yields, and always restores the original working directory in `finally` even if an exception occurs.
2. **Domain Config Parser with Chaining:** Create `ConfigError(Exception)` and `MissingSettingError(ConfigError)`. Write a loader reading a JSON config file that converts `FileNotFoundError` and `json.JSONDecodeError` into `ConfigError` using `raise ... from exc`, while converting missing keys into `MissingSettingError` using `from None`.
3. **Multi-File Diff Scanner with `ExitStack`:** Given a list of $N$ file paths of equal line count, use `ExitStack` and `zip(*readers)` to iterate across the $k$-th line of all $N$ files simultaneously and report line numbers where files differ.
