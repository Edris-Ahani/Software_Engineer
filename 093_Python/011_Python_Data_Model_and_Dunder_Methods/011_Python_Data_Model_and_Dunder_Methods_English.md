# Chapter 011: Python Data Model and Dunder Methods

> **Language:** English | [Persian](011_Python_Data_Model_and_Dunder_Methods_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 010: Object-Oriented Programming](../010_Object_Oriented_Programming/010_Object_Oriented_Programming_English.md) | [Chapter 012: Iterators, Generators, and Decorators →](../012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_English.md)

---

## 1. What Is the Python Data Model?

The **Python Data Model** is the unified API of special ("dunder" — double underscore) methods that lets user-defined classes integrate seamlessly with Python's core syntax and built-in functions. When you write `len(x)`, `x + y`, `item in container`, `for el in seq`, `sorted(items)`, or `fn(arg)`, Python dispatches directly to special methods on the object's type (`__len__`, `__add__`, `__contains__`, `__iter__`, `__lt__`, `__call__`).

Understanding the Data Model transforms your code from clunky custom method names (`money.add(other)`, `buf.get_length()`) into idiomatic, composable Python objects that work naturally with the entire standard library.

---

## 2. Value Objects, Representation, Equality, Hashing, and Operators

### `__repr__` vs. `__str__`

- **`__repr__(self)`** (for developers & debugging): Should be unambiguous and, whenever possible, look like valid Python code that could recreate the object (`Money('19.99', 'USD')`). Used in the REPL, debuggers, tracebacks, and inside containers (`print([price])`).
- **`__str__(self)`** (for end users): Human-friendly formatting (`"USD 19.99"`). If `__str__` is omitted, Python automatically falls back to `__repr__`—so **always implement `__repr__` first**.

### Equality (`__eq__`), Hashing (`__hash__`), and `NotImplemented`

In Python, hash tables (`dict` keys and `set` elements) enforce a strict mathematical invariant:

$$\text{If } a == b, \text{ then } \operatorname{hash}(a) == \operatorname{hash}(b) \text{ MUST hold.}$$

- Defining `__eq__` without defining `__hash__` automatically sets `__hash__ = None` (making the class unhashable) to protect you from corrupting sets and dicts.
- Only implement `__hash__` on **immutable** value objects (whose hash-relevant fields cannot change after construction), combining fields via `hash((self._currency, self._amount))`.
- When `__eq__`, `__lt__`, `__add__`, or `__mul__` receives an incompatible type, **return `NotImplemented`** (do **not** raise `TypeError` directly!). Returning `NotImplemented` tells Python to try the reflected operation on the right-hand operand (`other.__radd__(self)` or `other.__rmul__(self)`) before raising `TypeError` itself.

### Rich Comparisons & Reflected Operators

- Implementing `__eq__` and `__lt__` and decorating the class with `@functools.total_ordering` generates `__le__`, `__gt__`, and `__ge__` automatically so your objects support `sorted()`, `min()`, `max()`, and `heapq`.
- Implementing both `__mul__(self, factor)` and **`__rmul__(self, factor)`** makes multiplication commutative (`price * 3` and `3 * price` both work seamlessly).

---

## 3. Custom Containers & The Sequence Protocol

To make a custom data structure feel like a built-in Python sequence:

| Dunder Method | Triggered By | Purpose |
| :--- | :--- | :--- |
| `__len__(self)` | `len(c)`, `bool(c)` | Returns item count (also drives truthiness if `__bool__` is not defined). |
| `__getitem__(self, idx)` | `c[i]`, `c[a:b:s]` | Supports integer indexing (including negative indices) and `slice` objects. |
| `__contains__(self, val)` | `val in c` | Membership check (falls back to linear scan over `__iter__` if omitted). |
| `__iter__(self)` | `for x in c`, `list(c)` | Returns an iterator yielding items in order. |
| `__reversed__(self)` | `reversed(c)` | Returns a reverse iterator cleanly without copying everything unnecessarily. |

When implementing `__getitem__`, always check `isinstance(index, slice)` so slicing (`buffer[1:3]`) works cleanly alongside integer indexing (`buffer[0]`, `buffer[-1]`).

---

## 4. Descriptors & Callable Objects (`__call__`)

### How Descriptors Power Python Under the Hood

A **descriptor** is any object defining `__get__`, `__set__`, or `__delete__`. Descriptors are the hidden engine behind `@property`, bound methods, `@classmethod`, `@staticmethod`, and `__slots__`!

When you have five fields across three classes that all require range checks or non-empty string checks, repeating `@property` getters and setters creates boilerplate. A reusable **data descriptor** encapsulates the rule once:

```python
class NonEmptyString:
    def __set_name__(self, owner, name: str) -> None:
        self.public_name = name
        self.storage_name = f"_{name}"

    def __get__(self, instance, owner=None):
        if instance is None:
            return self  # Accessed on the class itself (e.g., ServiceConfig.name)
        return getattr(instance, self.storage_name)

    def __set__(self, instance, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{self.public_name} must be a non-empty string")
        setattr(instance, self.storage_name, value.strip())
```

Key descriptor rules:
1. **`__set_name__(self, owner, name)`** (Python 3.6+): Called automatically at class creation time so the descriptor learns its attribute name without repeating strings.
2. **Never store per-instance values on `self`** (the descriptor instance is shared by *all* instances of `owner`!). Store values on `instance` (e.g., via `setattr(instance, self.storage_name, value)`).
3. **Check `if instance is None: return self`** inside `__get__` so inspecting `ServiceConfig.port` on the class returns the descriptor object cleanly instead of crashing.
4. **Data vs. Non-Data descriptors**: Descriptors defining `__set__` or `__delete__` take precedence over `instance.__dict__`; non-data descriptors (only `__get__`, like functions/methods) are shadowed by `instance.__dict__`.

### Callable Objects (`__call__`)

Implementing `__call__(self, *args, **kwargs)` lets an instance be invoked like a function (`scaler(100.0)`), making `callable(scaler) == True`. This is ideal for stateful strategies, configurable transformers, caches, and class-based decorators.

---

## 5. Runnable Examples

### Example 1: [`001_value_object_and_operators.py`](examples/001_value_object_and_operators.py)
- **Purpose:** Implements an immutable `Money` value object using `Decimal` with `__repr__`, `__str__`, `__eq__`, `__hash__`, `@total_ordering` + `__lt__`, `__add__`, `__mul__`, and `__rmul__`, plus strict currency mismatch protection.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py`
  - Linux/macOS: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/001_value_object_and_operators.py`
- **Input:** None.
- **Expected output summary:** Contrasts `repr(price)` vs `str(price)`, computes `price + tax` (`USD 21.59`), `price * 3` and `3 * price` (`USD 59.97`), deduplicates equal `Money` objects in a `set`, sorts them ascending, and blocks adding `USD` + `EUR` with `ValueError`.
- **Limitations:** Disallows `float` multiplication intentionally to prevent floating-point rounding drift; callers must pass `int` or `Decimal`.

### Example 2: [`002_custom_sequence_container.py`](examples/002_custom_sequence_container.py)
- **Purpose:** Implements a generic fixed-capacity `RingBuffer[T]` supporting `len()`, `bool()`, integer and negative indexing, slicing (`buffer[1:3]`), membership (`in`), forward iteration, and `reversed()`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py`
  - Linux/macOS: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py`
- **Input:** None.
- **Expected output summary:** Verifies empty truthiness (`bool(buffer)=False`), appends 6 events into a capacity-4 buffer retaining `['e3', 'e4', 'e5', 'e6']`, checks indexing/slicing/membership, and displays forward and reversed iteration.
- **Limitations:** Slicing converts the underlying `deque` to a temporary `list` in $O(n)$ time; for huge buffers, `itertools.islice` is more memory-efficient.

### Example 3: [`003_descriptors_for_validation.py`](examples/003_descriptors_for_validation.py)
- **Purpose:** Implements reusable `NonEmptyString` and `ValidatedRange` data descriptors applied to `ServiceConfig`, demonstrates class-level descriptor inspection and invalid-value rejections (including rejecting `bool` as an `int` subclass), and showcases a stateful `LinearScaler` callable (`__call__`).
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py`
  - Linux/macOS: `python3 011_Python_Data_Model_and_Dunder_Methods/examples/003_descriptors_for_validation.py`
- **Input:** None.
- **Expected output summary:** Constructs a trimmed `ServiceConfig('auth-api', 8443, 5.0)`, blocks blank strings, port `70000`, and `port=True`, then converts `(0.0, 20.0, 100.0)` Celsius to `[32.0, 68.0, 212.0]` Fahrenheit while counting 3 invocations.
- **Limitations:** `ServiceConfig` stores descriptor backing values in `instance.__dict__`; combining descriptors with `__slots__` requires declaring the private backing slot names (`_name`, `_port`, etc.) in `__slots__`.

---

## 6. Common Mistakes & Pitfalls

1. **Raising `TypeError` instead of returning `NotImplemented` in binary dunders:** Prevents Python from trying the other operand's reflected method (`__radd__`, `__rmul__`, `__eq__`) and breaks interoperability with subclasses or external numeric types.
2. **Storing instance data on `self` inside a descriptor:** Because a descriptor is a class attribute shared across all instances, `self.value = value` overwrites the value for *every* instance of the model!
3. **Making a mutable object hashable:** If an object's hash changes after inserting it into a `set` or `dict`, it becomes permanently unfindable (corrupting lookups).
4. **Forgetting `bool` is a subclass of `int`:** `isinstance(True, int)` is `True`! Numeric validators should explicitly exclude `bool` (`if isinstance(value, bool): raise TypeError(...)`).
5. **Forgetting `if instance is None: return self` in `__get__`:** Breaks introspection (`help()`, `inspect`, Sphinx docs) whenever someone accesses `MyClass.attr` on the class itself.

---

## 7. Practice Exercises

1. **Vector2D Value Object:** Implement an immutable `Vector2D(x, y)` supporting `__repr__`, `__eq__`, `__hash__`, `__add__`, `__sub__`, scalar `__mul__`/`__rmul__`, `__abs__` (Euclidean length), and `__bool__` (`False` only for the zero vector).
2. **Read-Only `PagedCollection`:** Implement a sequence container wrapping a list of items with a `page_size` that supports `len()` (total pages), `collection[page_idx]` returning the slice for that page, and iteration over pages.
3. **Type-Checked Descriptor:** Write a `TypedField(expected_type)` descriptor using `__set_name__` that enforces exact runtime type checking (and rejects `bool` when `expected_type is int`) across multiple fields of a `UserProfile` class.
