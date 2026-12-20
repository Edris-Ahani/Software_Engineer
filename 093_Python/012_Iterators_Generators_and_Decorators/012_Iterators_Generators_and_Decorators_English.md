# Chapter 012: Iterators, Generators, and Decorators

> **Language:** English | [Persian](012_Iterators_Generators_and_Decorators_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 011: Python Data Model and Dunder Methods](../011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_English.md) | [Chapter 013: Type Hints and Static Typing →](../013_Type_Hints_and_Static_Typing/013_Type_Hints_and_Static_Typing_English.md)

---

## 1. Iterables vs. Iterators & The Iterator Protocol

Every `for` loop, list comprehension, unpacking (`a, b = seq`), and built-in like `sum()` or `any()` runs on Python's **Iterator Protocol**:

- **Iterable:** Any object implementing `__iter__()` (returning a fresh iterator) — such as `list`, `tuple`, `dict`, `set`, `str`, `range`. You can loop over an iterable repeatedly.
- **Iterator:** Any object implementing **both** `__iter__()` (returning `self`) and `__next__()` (returning the next item or raising `StopIteration` when exhausted). **Iterators are single-pass**: once exhausted, iterating again yields nothing.

```python
items = [10, 20]
it = iter(items)       # Calls items.__iter__()
print(next(it))        # 10 (calls it.__next__())
print(next(it))        # 20
# next(it) now raises StopIteration
```

---

## 2. Generators (`yield`), `yield from`, and `send()` / `close()`

Writing a custom iterator class requires manually tracking state and raising `StopIteration`. A **generator function** (any `def` containing `yield`) lets Python compile that state machine automatically:

- Calling a generator function does **not** run its body immediately—it returns a lazy generator object (which is itself an iterator).
- Each `next()` runs until the next `yield`, pauses the function's entire stack frame (local variables and instruction pointer), and returns the yielded value.
- Memory stays **$O(1)$** even for infinite sequences (like `fibonacci_gen()`) or multi-gigabyte data streams!

### Delegating Sub-Iterators with `yield from`

Instead of manually looping `for item in sub_iterable: yield item`, write **`yield from sub_iterable`**. Beyond cleaner syntax, `yield from` transparently forwards `.send()`, `.throw()`, `.close()`, and sub-generator return values.

### Bidirectional Control: `send()` and `close()`

Generators can also receive values back into the paused `yield` expression (`value = yield current_avg`):
1. First **prime** the generator with `next(gen)` so execution advances to the first `yield`.
2. Push subsequent values with `gen.send(sample)`.
3. Terminate early with `gen.close()`, which injects `GeneratorExit` at the paused `yield` so cleanup (`try/finally` or `except GeneratorExit`) runs deterministically.

*(Note: For full asynchronous concurrency today, prefer `async def` / `await` covered in Chapter 015 rather than building manual coroutine schedulers with `send()`.)*

---

## 3. Streaming Pipelines & `itertools`

Chaining small generator functions together creates **lazy pull-based pipelines**:

```python
stream = raw_log_stream(100_000)
parsed = parse_records(stream)
errors = filter_server_errors(parsed)
first_five = list(itertools.islice(errors, 5))
```

No intermediate 100,000-element lists are ever allocated—each item flows through `stream -> parsed -> errors` one at a time, and `islice(..., 5)` stops the entire pipeline the instant 5 matches are produced!

### Essential `itertools` Building Blocks (C-Speed Lazy Combinators)

| Function | Purpose |
| :--- | :--- |
| `itertools.islice(it, stop)` | Lazily slices any iterator (since iterators do not support `it[:5]`). |
| `itertools.chain(a, b, ...)` | Iterates across multiple iterables sequentially without copying them into a new list. |
| `itertools.accumulate(it)` | Yields running totals (or running min/max/custom binary reductions). |
| `itertools.compress(data, selectors)` | Filters `data` using a parallel boolean mask. |
| `itertools.product(a, b)` | Lazily yields the Cartesian product, replacing deeply nested `for` loops. |
| `itertools.groupby(it, key=...)` | Groups **consecutive** equal keys—**always sort by the same `key` first** if identical keys are scattered! |

---

## 4. Decorators: Functions, Factories, Classes, and Stacking Order

A **decorator** is simply a callable that receives a function (or class) and returns a replacement (typically a wrapper closure). The `@decorator` syntax is syntactic sugar:

```python
@timed
def compute():
    ...

# Equivalent to:
compute = timed(compute)
```

### Always Use `@functools.wraps(func)`

Without `@functools.wraps(func)`, the returned `wrapper` replaces the original function's `__name__`, `__doc__`, `__annotations__`, and signature, breaking debugging, `help()`, logging, and frameworks like FastAPI or pytest. `@functools.wraps(func)` copies metadata cleanly and sets `__wrapped__` to the original function.

### Parameterized Decorators (3-Layer Pattern)

When a decorator accepts arguments (`@retry(max_attempts=3)`), it is a **decorator factory** returning the actual decorator:

1. **Outer factory** `retry(max_attempts=3)` -> receives configuration and returns `decorator`.
2. **Middle decorator** `decorator(func)` -> receives the target function and returns `wrapper`.
3. **Inner wrapper** `wrapper(*args, **kwargs)` -> executes on every call.

### Class Decorators & Stacking Order

- **Class decorators** (`@register_plugin("csv_exporter")`) receive a `class` object, optionally register or augment it, and return the class—often simpler and less invasive than metaclasses.
- **Stacking order:** Decorators are **applied bottom-up** at definition time, which means wrappers **execute top-down** at call time:

```python
@outer
@inner
def greet(name: str) -> str:
    ...
# Definition: greet = outer(inner(greet))
# Call trace: entering outer -> entering inner -> greet -> exiting inner -> exiting outer
```

---

## 5. Runnable Examples

### Example 1: [`001_custom_iterator_and_generators.py`](examples/001_custom_iterator_and_generators.py)
- **Purpose:** Contrasts a manual `CountdownIterator` class (showing single-pass exhaustion) against an unbounded `fibonacci_gen()`, flattens nested pages via `yield from`, and drives a stateful `running_average()` generator with `send()` and `close()`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py`
  - Linux/macOS: `python3 012_Iterators_Generators_and_Decorators/examples/001_custom_iterator_and_generators.py`
- **Input:** None.
- **Expected output summary:** Prints `[4, 3, 2, 1]` then `[]` on second pass, first 8 Fibonacci numbers `[0, 1, 1, 2, 3, 5, 8, 13]`, flattened items `['item-1'..'item-5']`, running averages `10.00 -> 15.00 -> 20.00`, and clean `GeneratorExit` closure message.
- **Limitations:** Calling `.send(non_none)` on an unprimed generator raises `TypeError`; always prime with `next(gen)` first.

### Example 2: [`002_streaming_pipeline_and_itertools.py`](examples/002_streaming_pipeline_and_itertools.py)
- **Purpose:** Chains three lazy generators (`raw_log_stream -> parse_records -> filter_server_errors`) over 100,000 synthetic rows using `itertools.islice(..., 5)` in $O(1)$ memory, then showcases `chain`, `accumulate`, `compress`, `product`, and pre-sorted `groupby`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py`
  - Linux/macOS: `python3 012_Iterators_Generators_and_Decorators/examples/002_streaming_pipeline_and_itertools.py`
- **Input:** None.
- **Expected output summary:** Prints the first 5 HTTP 5xx server errors without materializing the 100,000-line stream, followed by clean outputs for `chain`, `accumulate`, `compress`, `product`, and `groupby` (`{'auth': [503, 500], 'billing': [500, 502]}`).
- **Limitations:** `itertools.groupby` sub-iterators become invalid once the outer `groupby` loop advances; always materialize each group (e.g., `list(group)`) before moving to the next key.

### Example 3: [`003_decorators_retry_and_timing.py`](examples/003_decorators_retry_and_timing.py)
- **Purpose:** Demonstrates `@functools.wraps` metadata preservation, a `@timed` decorator, a parameterized `@retry(max_attempts=3, exceptions=(ConnectionError,))` factory, a `@register_plugin` class decorator, and explicit stacked execution order (`@outer` / `@inner`).
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py`
  - Linux/macOS: `python3 012_Iterators_Generators_and_Decorators/examples/003_decorators_retry_and_timing.py`
- **Input:** None.
- **Expected output summary:** Shows 2 failed attempts followed by success on attempt 3 with timing summary, confirms preserved `__name__` and `__doc__`, prints registered plugin `['csv_exporter']`, and prints the nested `outer -> inner -> greet -> inner -> outer` trace.
- **Limitations:** For simplicity and instant execution, `@retry` does not sleep between attempts; production network retries should add exponential backoff and jitter.

---

## 6. Common Mistakes & Pitfalls

1. **Exhausting a generator unexpectedly:** Calling `len(list(gen))` or iterating over `gen` twice silently produces empty results on the second pass. Materialize into a `tuple`/`list` only when multiple passes are needed.
2. **Calling `itertools.groupby` on unsorted data:** `groupby` only merges *adjacent* items with the same key (like Unix `uniq`), not all matching keys globally. Sort by the key first—or accumulate into a `collections.defaultdict(list)`.
3. **Forgetting `@functools.wraps(func)`:** Every decorated function appears named `"wrapper"` in tracebacks, profilers, and metrics.
4. **Confusing decorator stacking order:** Putting `@timed` above `@retry` times the *total* duration across all retry attempts; putting `@retry` above `@timed` times each *individual* attempt separately. Choose intentionally!
5. **Running expensive work at decoration time instead of call time:** Code placed directly in `decorator(func)` executes at `import` time, not when the function is called.

---

## 7. Practice Exercises

1. **Lazy Chunking Generator:** Write a generator `chunked(iterable, size: int)` using `itertools.islice` that lazily yields tuples of up to `size` items from any finite or infinite iterator without converting the input to a list.
2. **Memoizing Cache Decorator with Hit Counter:** Implement a `@counted_cache` decorator using `functools.wraps` that caches results for hashable positional arguments and exposes `func.hits` and `func.misses` attributes on the wrapper.
3. **Exponential Backoff `@retry` Extension:** Extend the `@retry` decorator from Example 3 to accept `base_delay: float = 0.0` and an optional `sleep_fn` callback (injected for fast deterministic unit testing without real sleeping).
