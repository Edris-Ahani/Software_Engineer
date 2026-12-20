# Chapter 007: Modules, Packages, and Environments

> **Language:** English | [Persian](007_Modules_Packages_and_Environments_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 006: Functions, Scope, and Closures](../006_Functions_Scope_and_Closures/006_Functions_Scope_and_Closures_English.md) | [Chapter 008: Files, Serialization, and Paths →](../008_Files_Serialization_and_Paths/008_Files_Serialization_and_Paths_English.md)

---

## 1. Why Modularity and Environment Isolation Matter

As a Python program grows beyond a single script, dumping every function and class into one file quickly leads to name collisions, tangled dependencies, and untestable code. Python solves code organization with **modules** (single `.py` files) and **packages** (directories of modules), and solves dependency conflicts across projects with **virtual environments** and modern packaging standards (`pyproject.toml`, lockfiles, `pip`, and `uv`).

In real-world engineering, mastering Python's import system and environment tooling eliminates some of the most frustrating day-to-day bugs: `ModuleNotFoundError`, circular imports, shadow imports, and "works on my machine" dependency drift.

---

## 2. How Python's Import System Works Internally

When Python executes `import math` or `from mypkg.utils import parse`, the import machinery follows a deterministic pipeline:

1. **Check the module cache (`sys.modules`)**: Python looks up the fully qualified module name in the global dictionary `sys.modules`. If found, it immediately returns the cached module object without re-reading disk or re-executing top-level statements.
2. **Search finders (`sys.meta_path`)**: If not cached, Python consults meta-path finders in order (built-in modules, frozen modules, and `PathFinder` which scans `sys.path`).
3. **`sys.path` search order**:
   - The directory of the script being executed (or the current working directory in interactive mode; omitted when running `python -I` or `-P`).
   - Directories listed in the `PYTHONPATH` environment variable.
   - Standard library directories.
   - Installed third-party `site-packages` directories (active virtual environment first).
4. **Create, cache, and execute**: Python creates an empty module object, inserts it into `sys.modules` **before** executing the module body (this is crucial to prevent infinite recursion on circular imports), and then runs the module top-to-bottom.

### Key Module Attributes

Every loaded module is an ordinary Python object (instance of `types.ModuleType`) carrying metadata attributes:

| Attribute | Meaning |
| :--- | :--- |
| `__name__` | Fully qualified module name (e.g., `"mypkg.calculator"`), or `"__main__"` when executed directly as a script. |
| `__file__` | Path to the source `.py` (or compiled `.so`/`.pyd`) file on disk (absent for built-in C modules like `sys`). |
| `__package__` | Parent package name used to resolve relative imports (`""` or `None` for top-level scripts). |
| `__doc__` | First string literal at the top of the module (module docstring). |
| `__all__` | Optional list of strings defining the public API exported by `from module import *` and respected by linters/IDEs. |

### The `if __name__ == "__main__":` Guard

Top-level code runs both when a file is executed directly (`python app.py`) and when another file imports it (`import app`). Wrapping script entry logic inside `if __name__ == "__main__":` ensures importing a module for reuse or unit testing never triggers unintended side effects (like starting a server, writing files, or printing banners).

```python
def compute_tax(amount: float, rate: float = 0.08) -> float:
    return round(amount * rate, 2)


def main() -> None:
    print(f"Tax on $100: ${compute_tax(100.0):.2f}")


if __name__ == "__main__":
    main()
```

### Dynamic Imports with `importlib`

Avoid calling the low-level `__import__()` built-in directly. Use `importlib.import_module()` for plugin loading or optional backends, and `importlib.util.find_spec()` to check whether a package is installed without executing its top-level import code:

```python
import importlib
import importlib.util

if importlib.util.find_spec("json") is not None:
    json_mod = importlib.import_module("json")
    print(json_mod.dumps({"status": "ok"}))
```

---

## 3. Packages, `__init__.py`, `__all__`, and Relative vs. Absolute Imports

A **regular package** is a directory containing an `__init__.py` file (plus submodules and optional subpackages). Python 3.3+ also supports **implicit namespace packages** (PEP 420) without `__init__.py`, which allow splitting a single namespace across multiple installable distributions, though standard application and library packages almost always include `__init__.py` for clarity and predictable tooling behavior.

```text
my_project/
├── pyproject.toml
├── src/
│   └── analytics/
│       ├── __init__.py       # Re-exports public API + defines __all__
│       ├── formatting.py     # Internal helper module
│       └── calculator.py     # Uses relative import: from .formatting import ...
└── tests/
    └── test_calculator.py
```

### Controlling Public Exports with `__init__.py` and `__all__`

A clean `__init__.py` acts as a facade: callers can write `from analytics import average_report` without coupling to internal file names. Defining `__all__ = ["average_report", "format_metric"]` explicitly documents the public surface and restricts wildcard imports.

### Absolute vs. Relative Imports

- **Absolute imports** (`from analytics.formatting import format_metric`): Explicit, easy to grep, and recommended by PEP 8 across top-level boundaries.
- **Relative imports** (`from .formatting import format_metric` or `from ..core import Config`): Convenient inside a self-contained package so renaming the top-level package does not break internal references. Relative imports only work when the module is loaded as part of a package (`python -m analytics.calculator`), **not** when executing the submodule file directly (`python src/analytics/calculator.py`).

### Avoiding Circular Imports

Circular imports occur when `a.py` imports `b.py` at top level and `b.py` simultaneously imports a symbol from `a.py` that has not finished executing yet, causing `ImportError: cannot import name ... from partially initialized module`.

Proven architectural fixes:
1. **Extract shared primitives** into a third lower-level module `c.py` (dependency inversion) so both `a.py` and `b.py` depend only on `c.py`.
2. **Use `if TYPE_CHECKING:`** (from `typing`) together with `from __future__ import annotations` when an import is only needed for static type hints.
3. **Defer the import inside a function** only as a pragmatic last resort when refactoring is impractical.

---

## 4. Virtual Environments, `pip`, `pyproject.toml`, `uv`, and Lockfiles

Never install project dependencies into the global system Python. Every project should have an isolated virtual environment containing its own `site-packages` and interpreter shims.

### Standard `venv` + `pip`

Create and activate an isolated environment using Python's built-in `venv` module:

```bash
# Windows (Command Prompt)
cmd /c py -3.12 -m venv .venv
.venv\Scripts\activate
cmd /c python -m pip install --upgrade pip

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Always prefer `python -m pip install ...` over bare `pip install ...` to guarantee packages are installed into the exact interpreter you intend to run.

### Modern Project Metadata: `pyproject.toml`

Modern Python packaging (PEP 517, PEP 518, PEP 621) replaces legacy `setup.py` with declarative `pyproject.toml`. Authoritative reference: [Python Packaging User Guide](https://packaging.python.org/).

```toml
[build-system]
requires = ["hatchling>=1.25"]
build-backend = "hatchling.build"

[project]
name = "analytics-toolkit"
version = "0.1.0"
description = "Lightweight metric reporting toolkit"
requires-python = ">=3.10"
dependencies = [
    "httpx>=0.27,<1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "ruff>=0.6",
]
```

Using a `src/` layout (`src/analytics/...`) paired with an editable install (`python -m pip install -e ".[dev]"`) ensures your tests always import the installed package rather than accidentally importing an uninstalled working directory.

### Fast Modern Workflows with `uv` and Lockfiles

[`uv`](https://docs.astral.sh/uv/) (built by Astral in Rust) unifies Python version management, virtual environment creation, dependency resolution, and cross-platform lockfiles (`uv.lock`) at 10–100x the speed of traditional `pip`.

- **Loose constraints in `pyproject.toml`** (e.g., `httpx>=0.27,<1.0`) express compatibility ranges for libraries and development.
- **Lockfiles** (`uv.lock`, `poetry.lock`, or hash-pinned `requirements.lock` via `pip-compile`) pin the exact transitive dependency graph and cryptographic hashes so CI, staging, and production reproduce bit-for-bit identical environments.

```bash
# Common uv workflow (see https://docs.astral.sh/uv/)
uv init my-app
uv add httpx
uv add --dev pytest ruff
uv sync --frozen
uv run pytest
```

---

## 5. Runnable Examples

All examples below use only the Python standard library, run cleanly on Python 3.10 and 3.12, and leave no temporary files on disk.

### Example 1: [`001_module_import_and_name_main.py`](examples/001_module_import_and_name_main.py)
- **Purpose:** Inspects `__name__`, `__file__`, `__package__`, `__doc__`, demonstrates `sys.modules` caching identity, dynamically imports `statistics.mean` via `importlib.import_module()`, and safely checks optional dependencies with `importlib.util.find_spec()`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py`
  - Linux/macOS: `python3 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py`
- **Input:** None (self-contained).
- **Expected output summary:** Prints `__name__ == '__main__'`, confirms `math is sys.modules['math'] == True`, prints public attribute count of `statistics`, evaluates `statistics.mean([10, 20, 30, 40]) -> 25`, and reports the nonexistent optional package as `not installed`.
- **Limitations:** `importlib.reload()` is not demonstrated on C built-in extensions because built-in modules cannot be cleanly unloaded without restarting the interpreter.

### Example 2: [`002_package_layout_and_sys_path.py`](examples/002_package_layout_and_sys_path.py)
- **Purpose:** Dynamically builds a multi-module package (`demo_metrics_pkg`) inside a `tempfile.TemporaryDirectory`, adds it to `sys.path`, imports it via `importlib`, demonstrates `__init__.py`, `__all__`, and relative imports (`from .formatting import format_metric`), and cleans up `sys.modules` and `sys.path` completely.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py`
  - Linux/macOS: `python3 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py`
- **Input:** None (creates and removes its own temporary package automatically).
- **Expected output summary:** Lists created package files, displays `pkg.__all__ == ['average_report', 'format_metric']`, prints `[LATENCY_MS] 13.00` and `[UPTIME_PCT] 99.95`, lists loaded entries in `sys.modules`, and confirms cleanup (`False`).
- **Limitations:** Mutating `sys.path` at runtime is shown for teaching mechanics; production code should install packages properly into a virtual environment (`pip install -e .` or `uv sync`) instead of hacking `sys.path`.

---

## 6. Common Mistakes & Pitfalls

1. **Shadowing standard library modules:** Naming your script `random.py`, `json.py`, `logging.py`, or `typing.py` places your local file ahead of the standard library on `sys.path`, causing cryptic `AttributeError` failures inside third-party packages.
2. **Running a package submodule directly as a script:** Executing `python pkg/sub.py` sets `__package__` to `""`, breaking `from .sibling import helper` with `ImportError: attempted relative import with no known parent package`. Run `python -m pkg.sub` instead.
3. **Wildcard imports (`from module import *`):** Pollutes the local namespace, hides where symbols came from, breaks static analysis tools, and silently overrides existing names.
4. **Committing `.venv/` to Git:** Virtual environments are large, OS-specific, and contain hardcoded interpreter paths. Always ignore `.venv/` in `.gitignore` and commit `pyproject.toml` + lockfile instead.
5. **Assuming `requirements.txt` without hashes is reproducible:** Transitive sub-dependencies can release breaking updates overnight unless pinned by a lockfile.

---

## 7. Practice Exercises

1. **Plugin Loader with `importlib`:** Write a small script that maps operation names (`"sqrt"`, `"mean"`, `"gcd"`) to `(module_name, function_name)` tuples, dynamically imports the requested module on demand using `importlib.import_module()`, and invokes the target function with sample inputs.
2. **Break a Circular Import:** Create two modules `users.py` and `orders.py` that initially depend on each other (e.g., `User` references `Order` and `Order` references `User`). Resolve the cycle using both approaches: (a) `from __future__ import annotations` + `if TYPE_CHECKING:`, and (b) extracting shared identifiers/types into a `models_base.py` module.
3. **Build a `src/`-Layout Package:** Initialize a tiny package with `pyproject.toml`, `src/textkit/__init__.py`, and `src/textkit/clean.py`. Install it in editable mode inside a fresh `.venv`, verify you can import `textkit` from a different working directory, and inspect `textkit.__file__`.
