# Chapter 013: Type Hints and Static Typing

**Language:** English | [Persian](./013_Type_Hints_and_Static_Typing_Persian.md)  
**Navigation:** [Course Index](../README_English.md) | [← Previous: Chapter 012 — Iterators, Generators, and Decorators](../012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_English.md) | [Next: Chapter 014 — Concurrency, Parallelism, and Asyncio →](../014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_English.md)

---

## 1. Why Static Typing in a Dynamically Typed Language?

Python remains a **dynamically typed** language at runtime: variables do not have fixed types in memory, objects carry their own type metadata, and CPython does **not** automatically reject arguments that violate type annotations. Starting with **PEP 484** (Python 3.5) and refined through Python 3.9–3.12, Python adopted **gradual typing**: you can annotate as little or as much of a codebase as you want, and external static analysis tools (`mypy`, `pyright`, `pyre`) verify type consistency before your code ever runs.

### Real-World Benefits

- **Catch entire classes of bugs before execution**: Missing `None` checks (`AttributeError: 'NoneType' object has no attribute ...`), swapped arguments (`user_id` vs `order_id`), and wrong dictionary keys are caught immediately in CI and your editor.
- **Safer refactoring in large codebases**: Changing a return type or renaming a field immediately flags every affected call site.
- **Superior IDE tooling**: Autocompletion, inline documentation, and jump-to-definition rely directly on accurate type annotations.
- **Executable documentation**: Function signatures describe contracts unambiguously without drifting out of sync like prose comments.
- **Runtime framework integration**: Modern Python frameworks such as **FastAPI**, **Pydantic**, **SQLAlchemy 2.0**, and **Typer** introspect type hints at runtime to perform request parsing, data validation, and dependency injection.

> **Key Mental Model:** By default, type hints are metadata stored in `__annotations__`. They have **zero runtime enforcement** unless you run a static type checker (`mypy` / `pyright`) or explicitly inspect them at runtime (as shown in Example 003).

---

## 2. Basic Annotations, Built-in Generics, and Unions

Since Python 3.9 (**PEP 585**) and Python 3.10 (**PEP 604**), you rarely need legacy `typing.List`, `typing.Dict`, `typing.Union`, or `typing.Optional`. Use standard built-in containers and the pipe (`|`) union operator directly.

```python
from __future__ import annotations


def normalize_scores(
    scores: list[float],
    weights: dict[str, float],
    default_label: str | None = None,
) -> tuple[float, str]:
    """Compute an average score and attach a label."""
    average = sum(scores) / len(scores) if scores else 0.0
    label = default_label if default_label is not None else "standard"
    return average, label
```

### Common Collection Annotations

| Annotation | Meaning |
| --- | --- |
| `list[str]` | Mutable list of strings |
| `dict[str, int]` | Dictionary mapping string keys to integer values |
| `set[int]` | Set of unique integers |
| `tuple[int, str]` | Fixed-length 2-tuple: `(int, str)` |
| `tuple[float, ...]` | Variable-length homogeneous tuple of floats |
| `Sequence[str]` | Read-only ordered sequence (`list`, `tuple`, `str`, etc.) — prefer for function inputs |
| `Mapping[str, Any]` | Read-only key-value mapping (`dict`, `MappingProxyType`, etc.) — prefer for inputs |

### `Any` vs `object`

- **`Any`** disables static type checking for that value. Every attribute access and operation on `Any` is silently permitted. Use it sparingly (e.g., raw deserialized JSON before validation).
- **`object`** is the universal supertype of all Python types. You can pass *anything* to a parameter typed `object`, **but** the type checker will NOT let you call arbitrary methods on it until you narrow its type (e.g., via `isinstance`).

---

## 3. Expressive Domain Types: `Literal`, `Final`, `NewType`, and `TypedDict`

### `Literal` — Exact Allowed Values

When a parameter only accepts a small fixed set of constants (modes, statuses, currencies), `Literal` prevents typos statically without creating a full `Enum`:

```python
from typing import Literal

OrderStatus = Literal["pending", "paid", "shipped", "cancelled"]


def set_status(order_id: int, status: OrderStatus) -> None:
    print(f"Order {order_id} -> {status}")
```

### `Final` — Preventing Reassignment

`Final` tells type checkers that a module constant or class attribute must never be reassigned or overridden in subclasses:

```python
from typing import Final

MAX_RETRIES: Final[int] = 5
```

### `NewType` — Nominal Safety at Zero Runtime Cost

Suppose both `user_id` and `order_id` are integers. A plain `type UserId = int` alias still allows accidentally passing an `order_id` where a `user_id` is expected. `NewType` creates a distinct **static** type while compiling down to a no-op identity function at runtime:

```python
from typing import NewType

UserId = NewType("UserId", int)
OrderId = NewType("OrderId", int)

uid = UserId(42)  # At runtime, uid is simply the int 42!
```

### `TypedDict` — Typing Structured Dictionaries

When working with JSON payloads or API responses represented as plain `dict` objects, `TypedDict` specifies exact key names and value types. To combine required and optional keys in a way compatible with both **Python 3.10 and Python 3.12**, use two-level inheritance (`total=True` base + `total=False` subclass):

```python
from typing import TypedDict


class OrderBase(TypedDict):
    order_id: int
    total: float


class OrderPayload(OrderBase, total=False):
    coupon_code: str | None
```

*(Note: Python 3.11+ also introduced `typing.Required` and `typing.NotRequired` so required/optional keys can be mixed inside a single `TypedDict` class.)*

---

## 4. Generics, Variance, and Reusable Containers

Generics let you write classes and functions that preserve exact type relationships across inputs and outputs without falling back to `Any`.

### Python 3.10+ Compatible Syntax (`TypeVar` + `Generic[T]`)

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        return self._items.pop()
```

You can restrict `TypeVar` using `bound=...` (e.g., `T = TypeVar("T", bound=Identifiable)`), guaranteeing that `T` supports specific attributes or methods.

### Modern Python 3.12+ Syntax (PEP 695)

Python 3.12 introduced compact syntax that removes boilerplate `TypeVar` declarations:

```python
# Python 3.12+ only (PEP 695)
class Stack[T]:
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        return self._items.pop()


type Point = tuple[float, float]
```

> **Compatibility Tip:** If your library or project supports Python 3.10 or 3.11, keep using `TypeVar` and `Generic[T]` (which works identically on 3.10, 3.11, and 3.12).

### Variance in 30 Seconds

Why does a type checker reject passing `list[Dog]` into a function expecting `list[Animal]`?
Because `list` is **mutable** (therefore **invariant**): if the function executed `animals.append(Cat())`, it would corrupt your `list[Dog]`!
- **Covariant** (read-only containers like `Sequence[T]`, `tuple[T, ...]`): `Sequence[Dog]` *is* accepted where `Sequence[Animal]` is expected.
- **Invariant** (mutable containers like `list[T]`, `dict[K, V]`): exact type match required.
- **Contravariant** (callback parameter positions like `Callable[[Animal], None]`): a handler that accepts any `Animal` can safely handle a `Dog`.

---

## 5. Structural Typing (`Protocol`) and Callables

Traditional OOP relies on **nominal subtyping** (inheriting from an `ABC` base class). Python's idiomatic duck typing ("if it has `.read()`, treat it as readable") is expressed statically via **`typing.Protocol`**.

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class Identifiable(Protocol):
    @property
    def id(self) -> int:
        ...
```

Any class exposing an `.id -> int` property or attribute automatically satisfies `Identifiable` **without inheriting from it**. This eliminates tight coupling between domain modules and third-party classes. Adding `@runtime_checkable` allows `isinstance(obj, Identifiable)` checks at runtime (note: runtime `isinstance` checks attribute presence, not full parameter/return signatures).

### Typing Higher-Order Functions with `Callable`

`Callable[[Arg1Type, Arg2Type], ReturnType]` types functions, lambdas, and callable objects:

```python
from collections.abc import Callable


def apply_filter(items: list[int], predicate: Callable[[int], bool]) -> list[int]:
    return [x for x in items if predicate(x)]
```

*(Note: From Python 3.9+, `collections.abc.Callable` is preferred over `typing.Callable`, though both work identically.)*

---

## 6. Type Narrowing and `TypeGuard`

Static type checkers track control-flow checks like `if x is not None:` or `if isinstance(x, str):` to **narrow** union types automatically. When narrowing requires a custom helper function (such as validating every element of a `list[object]`), return **`TypeGuard[TargetType]`** (Python 3.10+):

```python
from typing import TypeGuard


def is_list_of_strings(values: list[object]) -> TypeGuard[list[str]]:
    return all(isinstance(item, str) for item in values)
```

Inside `if is_list_of_strings(payload):`, type checkers safely narrow `payload` from `list[object]` to `list[str]`. *(Python 3.13 added `typing.TypeIs` for bidirectional narrowing in both the `if` and `else` branches.)*

---

## 7. `Annotated` and Runtime Introspection

`typing.Annotated[BaseType, metadata_1, metadata_2, ...]` lets you attach arbitrary metadata to a type hint without changing how static type checkers treat `BaseType`.

```python
from dataclasses import dataclass
from typing import Annotated


@dataclass(frozen=True)
class Range:
    min_value: float
    max_value: float


Age = Annotated[int, Range(13, 120)]
```

At runtime, libraries inspect annotations using three functions from `typing`:
1. **`get_type_hints(cls_or_fn, include_extras=True)`**: Resolves stringified/forward annotations (essential when `from __future__ import annotations` is active) and preserves `Annotated` extras.
2. **`get_origin(tp)`**: Returns the unsubscripted container/wrapper (e.g., `list` for `list[str]`, `Annotated` for `Annotated[int, ...]`, `types.UnionType` for `int | None`).
3. **`get_args(tp)`**: Returns the type arguments tuple (e.g., `(str,)` for `list[str]`, `(int, Range(13, 120))` for `Age`).

This exact mechanism powers **FastAPI** (`Query(...)`, `Depends(...)`) and **Pydantic** (`Field(gt=0)`).

---

## 8. Running Static Type Checkers (`mypy` and `pyright`)

To enforce your type hints in development and CI:

```bash
# Using mypy (optional third-party tool)
mypy src/ --strict

# Using pyright (optional third-party tool, also powers Pylance in VS Code)
pyright src/
```

When you must silence a known false positive, always include the specific error code rather than a blanket `# type: ignore`:

```python
raw_value: int = external_untyped_call()  # type: ignore[assignment]
```

And place `from __future__ import annotations` at the top of files when referencing classes defined later in the same module (forward references) or using newer annotation syntax cleanly.

---

## 9. Runnable Examples

All examples below use only the Python standard library and run cleanly on both Python 3.10 and Python 3.12.

### Example 001: [001_basic_types_unions_and_typeddict.py](./examples/001_basic_types_unions_and_typeddict.py)
- **Purpose:** Demonstrates built-in generics (`list[str]`, `dict[UserId, str]`), `str | None` unions, `Literal`, `Final`, two-level `TypedDict`, and `NewType` runtime identity.
- **Run (Windows):** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py`
- **Run (Linux/macOS):** `python3 013_Type_Hints_and_Static_Typing/examples/001_basic_types_unions_and_typeddict.py`
- **Input:** Built-in sample catalog and user directory (no interactive input).
- **Expected Output Summary:** Prints `NewType` runtime identity (`UserId(101) == 101, runtime type: int`), `str | None` lookup results, order summary transitions (`pending` → `paid`, total `144.49 USD`), and confirmation that all assertions passed.
- **Limitations:** Demonstrates runtime behavior; to see static rejection of mismatched `UserId`/`OrderId`, run `mypy` or `pyright` against a deliberate swap.

### Example 002: [002_generics_protocols_and_callable.py](./examples/002_generics_protocols_and_callable.py)
- **Purpose:** Builds a reusable `InMemoryRepository[T]` bounded by an `@runtime_checkable` `Identifiable` `Protocol`, using `Callable` filter/map callbacks and a `TypeGuard[list[str]]` narrowing function.
- **Run (Windows):** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py`
- **Run (Linux/macOS):** `python3 013_Type_Hints_and_Static_Typing/examples/002_generics_protocols_and_callable.py`
- **Input:** Self-contained `Product` and `Customer` dataclasses.
- **Expected Output Summary:** Confirms `Product` satisfies `Identifiable` structurally while a plain `dict` does not, lists filtered in-stock products (`Laptop Stand`, `Webcam 4K`), maps labels, and demonstrates `TypeGuard` accepting strings while rejecting mixed payloads.
- **Limitations:** `@runtime_checkable` checks attribute presence at runtime, not full type signatures.

### Example 003: [003_annotated_and_runtime_introspection.py](./examples/003_annotated_and_runtime_introspection.py)
- **Purpose:** Uses `Annotated`, `get_type_hints(..., include_extras=True)`, `get_origin`, and `get_args` to build a lightweight schema validator mirroring how FastAPI and Pydantic work.
- **Run (Windows):** `cmd /c py -3.12 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py`
- **Run (Linux/macOS):** `python3 013_Type_Hints_and_Static_Typing/examples/003_annotated_and_runtime_introspection.py`
- **Input:** One valid and one intentionally invalid `UserRegistration` instance.
- **Expected Output Summary:** Displays resolved `origin` and `args` for each field, returns `[]` errors for the valid user, and reports 4 distinct type/range/length validation errors for the invalid user.
- **Limitations:** Educational mini-validator supporting basic types, `list[T]`, unions, and two metadata rules; use Pydantic for full recursive production validation.

---

## 10. Common Mistakes & Pitfalls

1. **Assuming Python enforces type hints at runtime**: Passing an `int` to `def greet(name: str)` will NOT raise a `TypeError` by itself until an operation fails or a validator checks it.
2. **Overusing `Any` instead of `object` or `Generic[T]`**: Sprinkling `Any` silently turns off type checking throughout callers.
3. **Typing mutable inputs as `list[Animal]` instead of `Sequence[Animal]`**: Causes invariance errors when callers pass `list[Dog]` or tuples.
4. **Forgetting `include_extras=True` in `get_type_hints()`**: Without it, `Annotated[int, Range(1, 10)]` is stripped down to plain `int` and metadata disappears.
5. **Forgetting `types.UnionType` during runtime introspection**: In Python 3.10+, `get_origin(int | None)` returns `types.UnionType`, whereas `get_origin(Union[int, None])` returns `typing.Union`. Check `origin in (typing.Union, types.UnionType)`.
6. **Using bare `# type: ignore` everywhere**: Always include the exact error code (`# type: ignore[arg-type]`) so unrelated regressions aren't hidden.

---

## 11. Mini Practice Exercises

1. **Typed Configuration Loader:** Define a `DatabaseConfig(TypedDict)` with required keys `host: str`, `port: int`, and optional keys `ssl_mode: Literal["disable", "require"]` and `timeout_seconds: float`. Write a typed function `build_dsn(cfg: DatabaseConfig) -> str` and verify defaults when optional keys are omitted.
2. **Protocol-Based Storage Cache:** Define a `Serializer(Protocol)` requiring `dumps(self, obj: Any) -> str` and `loads(self, raw: str) -> Any`. Implement two independent classes (`JsonSerializer` and `CsvRowSerializer`) without inheriting from `Serializer`, and write a generic `CachedStore[T]` that accepts any `Serializer`.
3. **Extend the Runtime Validator:** Copy Example 003 and add a `Pattern(regex: str)` metadata class for `Annotated[str, Pattern(r"^[a-z0-9_]+$")]` plus support for validating `dict[str, int]` fields using `get_origin` and `get_args`.
