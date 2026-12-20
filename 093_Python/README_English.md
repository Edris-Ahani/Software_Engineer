# Comprehensive Python Programming Handbook

[Persian](README_Persian.md) · [Language Selector](README.md) · [Installation & Running Guide](RUNNING_English.md) · [Validation Report](VALIDATION_English.md) · [Next Topic: FastAPI Handbook](../094_FastAPI/README_English.md)

This self-contained, 18-chapter handbook teaches **modern Python from absolute fundamentals to senior production engineering**. Every chapter lives in its own zero-padded, three-digit directory (`001_` through `018_`) with paired English and Persian documentation and a dedicated `examples/` directory containing multiple numbered, zero-dependency runnable Python scripts (`001_...py`, `002_...py`, `003_...py`).

---

## Prerequisites & How to Study

- **Prerequisites:** No prior Python experience is required. Basic familiarity with using a terminal (Command Prompt / PowerShell on Windows, or Bash/Zsh on Linux/macOS) and a code editor (such as VS Code) is helpful.
- **Runtime Requirement:** All runnable examples use **only the Python standard library** (zero third-party installs required) and are compatible with **Python 3.10+** (verified on Python 3.12). Official latest stable Python releases are published at [python.org/downloads](https://www.python.org/downloads/).
- **Recommended Study Path:**
  1. **Foundations (Chapters 001–006):** Installation, bytecode execution model, types, mutability, control flow, `match/case`, core collections, Unicode/regex, functions, and closures.
  2. **Engineering Essentials (Chapters 007–011):** Modules, packages, virtual environments (`venv`/`uv`), `pathlib`, files/JSON/CSV, exception hierarchies, context managers, OOP, dataclasses, protocols, and dunder methods.
  3. **Advanced & Production Python (Chapters 012–017):** Generators, `itertools`, decorators, static type hints, `threading`/`multiprocessing`/`asyncio`, testing, structured logging, profiling, SQLite, memory internals, and algorithmic performance.
  4. **Capstone & Mastery (Chapter 018):** Clean-Architecture Expense Tracker capstone, 12 progressive exercises with full model solutions, and a troubleshooting reference.

---

## Ordered Learning Path (18 Chapters)

| # | Chapter | Key Topics | Runnable Examples (`examples/`) |
| :---: | :--- | :--- | :--- |
| 001 | [Introduction and Installation](001_Introduction_and_Installation/001_Introduction_and_Installation_English.md) | CPython pipeline, AST/bytecode, OS setup (`python.org`, `py`, `uv`, `venv`), PEP 8 | `001_hello_and_environment_info.py`, `002_bytecode_and_execution_model.py` |
| 002 | [Variables, Data Types, and Operators](002_Variables_Data_Types_and_Operators/002_Variables_Data_Types_and_Operators_English.md) | Dynamic strong typing, `int`/`float`/`Decimal`, `is` vs `==`, aliasing vs copies, walrus `:=` | `001_numeric_types_and_precision.py`, `002_identity_mutability_and_references.py`, `003_operators_and_walrus.py` |
| 003 | [Control Flow and Loops](003_Control_Flow_and_Loops/003_Control_Flow_and_Loops_English.md) | `if/elif/else`, truthiness, `enumerate`, `zip(strict=True)`, `for...else`, `match/case` | `001_conditionals_and_truthiness.py`, `002_loops_enumerate_zip_and_else.py`, `003_structural_pattern_matching.py` |
| 004 | [Core Data Structures](004_Core_Data_Structures/004_Core_Data_Structures_English.md) | `list`, `tuple`, `dict`, `set`, `frozenset`, hashing, comprehensions, `collections` | `001_lists_tuples_and_slicing.py`, `002_dicts_sets_and_hashing.py`, `003_comprehensions_and_collections.py` |
| 005 | [Strings, Unicode, and Regex](005_Strings_Unicode_and_Regex/005_Strings_Unicode_and_Regex_English.md) | UTF-8 vs code points, f-strings, `re` named groups, `join` vs `+=` Big-O performance | `001_string_formatting_and_unicode.py`, `002_regex_parsing_and_validation.py`, `003_text_cleaning_and_performance.py` |
| 006 | [Functions, Scope, and Closures](006_Functions_Scope_and_Closures/006_Functions_Scope_and_Closures_English.md) | `/`, `*`, `*args`, `**kwargs`, mutable default trap, LEGB, closures, `functools` | `001_parameter_kinds_and_mutable_default_trap.py`, `002_legb_scope_and_closures.py`, `003_higher_order_and_functools.py` |
| 007 | [Modules, Packages, and Environments](007_Modules_Packages_and_Environments/007_Modules_Packages_and_Environments_English.md) | Import system, `sys.path`, `__name__ == "__main__"`, packages, `pyproject.toml`, `uv` | `001_module_import_and_name_main.py`, `002_package_layout_and_sys_path.py` |
| 008 | [Files, Serialization, and Paths](008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_English.md) | `pathlib.Path`, UTF-8 streaming, `csv`, `json` custom codecs, atomic writes, `pickle` risks | `001_pathlib_and_file_streaming.py`, `002_csv_and_json_pipelines.py`, `003_atomic_writes_and_tempfiles.py` |
| 009 | [Error Handling and Context Managers](009_Error_Handling_and_Context_Managers/009_Error_Handling_and_Context_Managers_English.md) | Exception hierarchy, chaining (`from`), EAFP vs LBYL, `with`, `@contextmanager`, `ExitStack` | `001_custom_exceptions_and_chaining.py`, `002_context_managers_class_and_decorator.py`, `003_exit_stack_and_cleanup.py` |
| 010 | [Object-Oriented Programming](010_Object_Oriented_Programming/010_Object_Oriented_Programming_English.md) | Classes, `@property`, `__slots__`, C3 MRO, composition, `@dataclass`, `ABC`, `Protocol`, `Enum` | `001_classes_properties_and_slots.py`, `002_inheritance_mro_and_composition.py`, `003_dataclasses_abc_and_protocols.py` |
| 011 | [Python Data Model and Dunder Methods](011_Python_Data_Model_and_Dunder_Methods/011_Python_Data_Model_and_Dunder_Methods_English.md) | `__repr__`/`__str__`, `__eq__`/`__hash__`, rich operators, custom sequences, descriptors | `001_value_object_and_operators.py`, `002_custom_sequence_container.py`, `003_descriptors_for_validation.py` |
| 012 | [Iterators, Generators, and Decorators](012_Iterators_Generators_and_Decorators/012_Iterators_Generators_and_Decorators_English.md) | Iterator protocol, `yield`/`yield from`, O(1) pipelines, `itertools`, `@wraps`, retry decorators | `001_custom_iterator_and_generators.py`, `002_streaming_pipeline_and_itertools.py`, `003_decorators_retry_and_timing.py` |
| 013 | [Type Hints and Static Typing](013_Type_Hints_and_Static_Typing/013_Type_Hints_and_Static_Typing_English.md) | Modern generics, unions, `TypedDict`, `Generic[T]`, `Protocol`, `Annotated`, `mypy`/`pyright` | `001_basic_types_unions_and_typeddict.py`, `002_generics_protocols_and_callable.py`, `003_annotated_and_runtime_introspection.py` |
| 014 | [Concurrency, Parallelism, and Asyncio](014_Concurrency_Parallelism_and_Asyncio/014_Concurrency_Parallelism_and_Asyncio_English.md) | GIL, I/O vs CPU-bound, `threading` + `Lock`, `asyncio` + `Semaphore`, `ProcessPoolExecutor` | `001_threading_locks_and_pool.py`, `002_asyncio_gather_semaphore_and_timeouts.py`, `003_multiprocessing_cpu_bound.py` |
| 015 | [Testing, Logging, and Debugging](015_Testing_Logging_and_Debugging/015_Testing_Logging_and_Debugging_English.md) | `unittest`, `pytest`, mocking, structured JSON `logging`, `pdb`, `cProfile`, `tracemalloc` | `001_unittest_and_mocking.py`, `002_structured_logging_setup.py`, `003_profiling_time_and_memory.py` |
| 016 | [Standard Library and Database (SQLite)](016_Standard_Library_and_Database_SQLite/016_Standard_Library_and_Database_SQLite_English.md) | Timezone-aware `datetime`, `secrets`/`scrypt`, parameterized `sqlite3` transactions, `argparse` | `001_datetime_timezones_and_secrets.py`, `002_sqlite3_crud_and_transactions.py`, `003_argparse_cli_tool.py` |
| 017 | [Python Internals, Memory, and Performance](017_Python_Internals_Memory_and_Performance/017_Python_Internals_Memory_and_Performance_English.md) | Refcounting, cyclic GC, `weakref`, `__slots__`, Big-O complexity, `bisect`, `heapq`, caching | `001_refcount_gc_and_weakref.py`, `002_slots_memory_and_complexity.py`, `003_bisect_heapq_and_caching.py` |
| 018 | [Capstone Project, Exercises, and Solutions](018_Capstone_Project_Exercises_and_Solutions/018_Capstone_Project_Exercises_and_Solutions_English.md) | Clean-Architecture Expense Tracker, 12 progressive exercises, full solutions, troubleshooting | `001_capstone_expense_tracker.py`, `002_exercise_solutions_verified.py` |

---

## Quick Run & Verification Commands

Run all commands from inside `093_Python/`:

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_and_Installation\examples\001_hello_and_environment_info.py
cmd /c py -3.12 -m unittest discover -s tests -v
```

### Linux / macOS

```bash
python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
python3 -m unittest discover -s tests -v
```

See [RUNNING_English.md](RUNNING_English.md) for full OS installation instructions (`python.org`, `winget`, `apt`, `brew`, `uv`) and [VALIDATION_English.md](VALIDATION_English.md) for the exact verification log on this machine. Once you complete Python, continue directly to the [FastAPI Comprehensive Handbook](../094_FastAPI/README_English.md).
