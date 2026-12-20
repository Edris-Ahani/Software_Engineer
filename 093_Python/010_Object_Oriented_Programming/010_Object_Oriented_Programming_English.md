# Chapter 010: Object-Oriented Programming

> **Language:** English | [Persian](010_Object_Oriented_Programming_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 009: Error Handling and Context Managers](../009_Error_Handling_and_Context_Managers/009_Error_Handling_and_Context_Managers_English.md) | [Chapter 011: Python Data Model and Dunder Methods →](../011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_English.md)

---

## 1. Idiomatic Classes, Encapsulation, and `@property`

Python's object model follows a pragmatic philosophy ("we are all consenting adults here"): rather than writing verbose Java-style `get_x()` / `set_x()` boilerplate from day one, start with plain attributes and upgrade seamlessly to **`@property`** whenever validation, normalization, or computed values are needed—without breaking any caller syntax (`obj.celsius = 100`).

### Visibility Conventions

- **`name`** (public): Part of the stable API.
- **`_name`** (protected by convention): Internal implementation detail; external callers should avoid touching it directly.
- **`__name`** (name-mangled): Python rewrites `__audit_tag` inside `Temperature` to `_Temperature__audit_tag`. Its purpose is preventing accidental attribute collisions in subclass hierarchies, **not** cryptographic security.

### Instance Methods, `@classmethod`, and `@staticmethod`

| Decorator | First Argument | Primary Use Case |
| :--- | :--- | :--- |
| *(none)* | `self` (instance) | Operates on instance state. |
| `@classmethod` | `cls` (class) | Alternative constructors (`Temperature.from_celsius(100)`) that remain subclass-friendly (`cls(...)`). |
| `@staticmethod` | *(none)* | Pure helper function logically grouped inside the class namespace (`is_freezing_celsius(-5)`). |

### Memory & Safety Optimization with `__slots__`

By default, every Python instance carries a dynamic hash table (`__dict__`) storing its attributes. For classes instantiated thousands or millions of times (points, nodes, tokens, events), declaring `__slots__ = ("x", "y")` replaces per-instance `__dict__` storage with a compact fixed-offset C struct—cutting memory footprint significantly (often 40–60%), speeding up attribute access, and catching typos like `point.z = 3` immediately with `AttributeError`.

---

## 2. Inheritance, Diamond Hierarchies, C3 MRO, and Composition

When a class inherits from multiple bases—especially in a **diamond hierarchy** where `CombinedHandler` inherits from both `StripMixin` and `UppercaseMixin`, which both inherit from `BaseHandler`—Python computes a deterministic **Method Resolution Order (MRO)** using the **C3 linearization algorithm**.

You can inspect the MRO of any class at runtime via `ClassName.mro()` or `ClassName.__mro__`:

```text
CombinedHandler -> StripMixin -> UppercaseMixin -> BaseHandler -> object
```

### Cooperative `super()`

`super()` does **not** mean "call my direct parent"—it means **"call the next class in `type(self).__mro__`"**. When every class in a diamond hierarchy delegates cleanly via `super().handle(...)`, `BaseHandler.handle` executes **exactly once** instead of twice. If a subclass instead hardcodes `BaseHandler.handle(self, ...)`, it breaks cooperative sibling mixins.

### Prefer Composition Over Deep Inheritance

Deep inheritance trees tightly couple subclasses to base-class internals (the fragile base class problem) and make reusing combinations of behaviors rigid. In contrast, **composition** ("has-a" instead of "is-a") builds objects by injecting small, focused collaborator objects or callables (e.g., passing a list of transformation steps into `TextPipeline`). Use inheritance primarily for clear "is-a" taxonomies, small stateless mixins, or abstract interfaces.

---

## 3. Modern Python OOP: `dataclasses`, `Enum`, `abc.ABC`, and `typing.Protocol`

### `@dataclass` (Python 3.7+; `slots=True` in 3.10+)

For data-centric classes, `@dataclass` automatically generates `__init__`, `__repr__`, and `__eq__`:

```python
from dataclasses import dataclass, field

@dataclass(frozen=True, slots=True)
class JobSpec:
    job_id: str
    tags: tuple[str, ...] = field(default_factory=tuple)
```

- **`frozen=True`**: Makes instances immutable (raising `FrozenInstanceError` on assignment) and hashable (usable as `dict` keys or in `set`s, provided all fields are hashable).
- **`slots=True`** (Python 3.10+): Generates `__slots__` automatically for lower memory usage.
- **`field(default_factory=list)`**: Mandatory for mutable defaults! Never write `items: list[str] = []` on a dataclass—Python even raises `ValueError` to save you from shared mutable class state.

### `Enum` and `IntEnum`

Replace magic strings and numeric status codes with `enum.Enum` (strict symbolic constants like `JobStatus.PENDING`) or `enum.IntEnum` (when integer ordering/comparison such as `Priority.HIGH > Priority.LOW` is genuinely desired).

### Nominal Interfaces (`abc.ABC`) vs. Structural Interfaces (`typing.Protocol`)

Python supports two complementary forms of polymorphism:

1. **Nominal Subtyping (`abc.ABC` + `@abstractmethod`):** Requires explicit inheritance (`class EmailNotifier(Notifier):`). Attempting to instantiate a subclass that forgot to implement an abstract method fails immediately with `TypeError`. Ideal when you control the hierarchy and want shared template methods or runtime enforcement.
2. **Structural Subtyping / Static Duck Typing (`typing.Protocol`):** Any class implementing the required method signatures (`def send(self, message: str) -> str: ...`) satisfies `SupportsSend` **without inheriting from anything**. Ideal for decoupling modules, integrating third-party classes you cannot modify, and writing easily mockable code. Adding `@runtime_checkable` allows `isinstance(obj, SupportsSend)` checks at runtime (checking method existence, not full parameter type signatures).

---

## 4. Runnable Examples

### Example 1: [`001_classes_properties_and_slots.py`](examples/001_classes_properties_and_slots.py)
- **Purpose:** Implements a validated `Temperature` class using `@property` getters/setters, `@classmethod` alternative constructors (`from_celsius`, `from_fahrenheit`), `@staticmethod` helpers, name-mangled attributes, and compares memory usage of `RegularPoint` vs. `SlottedPoint` using `sys.getsizeof()`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py`
  - Linux/macOS: `python3 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py`
- **Input:** None.
- **Expected output summary:** Prints converted Celsius/Kelvin temperatures, blocks `-300.0 C` with `ValueError`, reports smaller byte footprint for `SlottedPoint` vs `RegularPoint + __dict__`, and raises `AttributeError` when attempting `slotted.z = 3.0`.
- **Limitations:** `sys.getsizeof()` measures direct shallow object size (not deep recursive object graphs), though comparing `RegularPoint + __dict__` vs `SlottedPoint` accurately captures the per-instance overhead difference.

### Example 2: [`002_inheritance_mro_and_composition.py`](examples/002_inheritance_mro_and_composition.py)
- **Purpose:** Inspects the C3 MRO of a diamond hierarchy (`CombinedHandler -> StripMixin -> UppercaseMixin -> BaseHandler -> object`), proves cooperative `super()` invokes `BaseHandler` exactly once, and contrasts it with a flexible composition-based `TextPipeline`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py`
  - Linux/macOS: `python3 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py`
- **Input:** None.
- **Expected output summary:** Prints the full C3 MRO chain, traces `['CombinedHandler', 'StripMixin', 'UppercaseMixin', 'BaseHandler']` returning `'HELLO MRO'`, and demonstrates `TextPipeline` returning `'[PROCESSED] HELLO COMPOSITION'`.
- **Limitations:** Cooperative multiple inheritance requires every participating class in the chain to share compatible method signatures (often using `**kwargs` in larger frameworks).

### Example 3: [`003_dataclasses_abc_and_protocols.py`](examples/003_dataclasses_abc_and_protocols.py)
- **Purpose:** Combines `@dataclass(frozen=True, slots=True)`, `Enum`/`IntEnum`, `abc.ABC`, and `@runtime_checkable` `typing.Protocol` to show immutability, priority ordering, and polymorphic dispatch across unrelated classes (`EmailNotifier` and `ConsoleAlert`).
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py`
  - Linux/macOS: `python3 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py`
- **Input:** None.
- **Expected output summary:** Demonstrates `Priority.HIGH > Priority.LOW`, catches `FrozenInstanceError` on mutation, contrasts `isinstance(console, Notifier) == False` against `isinstance(console, SupportsSend) == True`, and dispatches alerts through both channels.
- **Limitations:** `@runtime_checkable` only verifies that attribute/method names exist at runtime; static type checkers (`mypy`/`pyright`) are required to verify parameter and return types fully.

---

## 5. Common Mistakes & Pitfalls

1. **Mutable class attributes shared across instances:** Writing `tags = []` directly in a class body shares the *same* list across every instance. Always initialize per-instance mutable containers inside `__init__` or via `field(default_factory=list)`.
2. **Infinite recursion inside `@property`:** Writing `self.kelvin = value` inside `@kelvin.setter` calls the setter recursively until `RecursionError`. Store the backing value in a distinct attribute such as `self._kelvin`.
3. **Subclassing a `__slots__` class without declaring `__slots__`:** If a child class omits `__slots__`, Python silently creates a `__dict__` for the child anyway, undoing the memory optimization.
4. **Overusing inheritance for code reuse:** Inheriting `OrderService` from `DatabaseConnection` just to reuse `.query()` violates "is-a" semantics and ruins testability. Inject the connection via `__init__` instead.
5. **Assuming `frozen=True` deep-freezes mutable fields:** A frozen dataclass prevents reassigning `job.items = ...`, but if `items` is a `list`, `job.items.append(x)` still mutates it! Use immutable tuples (`tuple[str, ...]`) for true immutability.

---

## 6. Practice Exercises

1. **BankAccount with `@property` and `@classmethod`:** Build a `BankAccount` class using `__slots__` that validates non-negative balances, exposes `deposit()` / `withdraw()`, and provides a `@classmethod` `from_dict(data: dict)` constructor.
2. **Refactor Inheritance to Composition:** Take a hypothetical `EncryptedCompressedFileWriter` built via 3 levels of inheritance and redesign it using a `Writer` `Protocol` and composable wrapper classes (`CompressedWriter`, `EncryptedWriter`).
3. **Frozen Configuration Snapshot:** Define a `@dataclass(frozen=True, slots=True)` `RetryPolicy` with validation inside `__post_init__` (ensuring `max_attempts >= 1` and `backoff_seconds >= 0`), and verify that two identical `RetryPolicy` instances can be stored deduplicated inside a `set`.
