"""Demonstrate Python module imports, __name__, sys.modules caching, and importlib.

Purpose:
    Illustrate how Python loads, caches, and inspects modules at runtime,
    why the `if __name__ == "__main__":` guard matters, and how dynamic
    imports work with `importlib`.

Concepts demonstrated:
    - Module metadata attributes (`__name__`, `__file__`, `__doc__`, `__package__`)
    - Module identity and caching inside `sys.modules`
    - Inspecting public vs. private module attributes with `dir()` and `getattr()`
    - Dynamic module loading via `importlib.import_module()` and `importlib.util.find_spec()`

How to run:
    Windows: cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py
    Linux/macOS: python3 007_Modules_Packages_and_Environments/examples/001_module_import_and_name_main.py
"""

from __future__ import annotations

import importlib
import importlib.util
import math
import sys
from pathlib import Path
from types import ModuleType


def inspect_current_module() -> None:
    """Print key dunder metadata attributes of the currently executing module."""
    print("=== 1. Current Module Metadata ===")
    current_path = Path(__file__).resolve()
    print(f"__name__    : {__name__!r}")
    print(f"__package__ : {__package__!r}")
    print(f"__file__    : {current_path.name}")
    first_doc_line = (__doc__ or "").splitlines()[0]
    print(f"__doc__[0]  : {first_doc_line!r}")
    print("Note: Because this script is executed directly, __name__ == '__main__'.")
    print()


def demonstrate_sys_modules_cache() -> None:
    """Show that repeated imports return the exact same cached module object."""
    print("=== 2. sys.modules Cache & Identity ===")
    import math as math_alias

    cached_math = sys.modules["math"]
    print(f"math is math_alias          : {math is math_alias}")
    print(f"math is sys.modules['math'] : {math is cached_math}")
    print(f"id(math)                    : {id(math)}")
    print(f"Total loaded modules count  : {len(sys.modules)}")
    print()


def demonstrate_dynamic_import(module_name: str, symbol_name: str) -> None:
    """Dynamically import a standard library module and inspect selected attributes."""
    print(f"=== 3. Dynamic Import with importlib ({module_name}) ===")
    spec = importlib.util.find_spec(module_name)
    if spec is None:
        print(f"Module {module_name!r} was not found.")
        return

    print(f"Module spec name   : {spec.name}")
    print(f"Module spec origin : {spec.origin}")

    loaded_module: ModuleType = importlib.import_module(module_name)
    public_names = [name for name in dir(loaded_module) if not name.startswith("_")]
    print(f"Public attributes  : {len(public_names)} (sample: {public_names[:6]})")

    symbol = getattr(loaded_module, symbol_name)
    sample_values = [10, 20, 30, 40]
    result = symbol(sample_values)
    print(f"Calling {module_name}.{symbol_name}({sample_values}) -> {result}")
    print()


def check_optional_module(module_name: str) -> None:
    """Safely check whether an optional module exists without importing it."""
    print("=== 4. Safe Availability Check via find_spec ===")
    spec = importlib.util.find_spec(module_name)
    status = "installed" if spec is not None else "not installed"
    print(f"Optional module {module_name!r}: {status}")


def main() -> None:
    """Run all module inspection demonstrations."""
    inspect_current_module()
    demonstrate_sys_modules_cache()
    demonstrate_dynamic_import("statistics", "mean")
    check_optional_module("nonexistent_third_party_pkg_xyz")


if __name__ == "__main__":
    main()
