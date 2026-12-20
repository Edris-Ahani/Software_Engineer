"""Build a temporary Python package on the fly to demonstrate package mechanics.

Purpose:
    Show how Python resolves packages via `sys.path`, how `__init__.py` controls
    the public API with `__all__`, and how intra-package relative imports work,
    without leaving any temporary files behind on disk.

Concepts demonstrated:
    - Package directory layout (`__init__.py` and submodules)
    - Controlling public exports with `__all__`
    - Relative imports (`from .formatting import ...`) inside a package
    - Temporarily extending `sys.path` and cleaning up `sys.modules`

How to run:
    Windows: cmd /c py -3.12 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py
    Linux/macOS: python3 007_Modules_Packages_and_Environments/examples/002_package_layout_and_sys_path.py
"""

from __future__ import annotations

import importlib
import sys
import tempfile
from pathlib import Path

PACKAGE_NAME = "demo_metrics_pkg"


def create_temporary_package(root_dir: Path) -> Path:
    """Write a small multi-module package inside root_dir."""
    pkg_dir = root_dir / PACKAGE_NAME
    pkg_dir.mkdir(parents=True, exist_ok=True)

    (pkg_dir / "formatting.py").write_text(
        '"""Internal formatting helpers."""\n\n'
        "def _internal_tag(label: str) -> str:\n"
        "    return f'[{label.upper()}]'\n\n"
        "def format_metric(name: str, value: float) -> str:\n"
        "    return f'{_internal_tag(name)} {value:.2f}'\n",
        encoding="utf-8",
    )

    (pkg_dir / "calculator.py").write_text(
        '"""Metric calculation using a relative import."""\n\n'
        "from .formatting import format_metric\n\n"
        "def average_report(name: str, numbers: list[float]) -> str:\n"
        "    if not numbers:\n"
        "        raise ValueError('numbers must not be empty')\n"
        "    avg = sum(numbers) / len(numbers)\n"
        "    return format_metric(name, avg)\n",
        encoding="utf-8",
    )

    (pkg_dir / "__init__.py").write_text(
        '"""Public package facade for demo_metrics_pkg."""\n\n'
        "from .calculator import average_report\n"
        "from .formatting import format_metric\n\n"
        '__all__ = ["average_report", "format_metric"]\n',
        encoding="utf-8",
    )
    return pkg_dir


def cleanup_imported_package(package_prefix: str, added_path: str) -> None:
    """Remove temporary package entries from sys.modules and sys.path."""
    to_remove = [
        name
        for name in list(sys.modules)
        if name == package_prefix or name.startswith(f"{package_prefix}.")
    ]
    for module_name in to_remove:
        sys.modules.pop(module_name, None)

    if added_path in sys.path:
        sys.path.remove(added_path)


def main() -> None:
    """Create, import, exercise, and cleanly tear down a temporary package."""
    with tempfile.TemporaryDirectory(prefix="py_pkg_demo_") as tmp_str:
        tmp_path = Path(tmp_str)
        pkg_dir = create_temporary_package(tmp_path)

        print("=== 1. Created Temporary Package Layout ===")
        for file_path in sorted(pkg_dir.iterdir()):
            print(f"  - {PACKAGE_NAME}/{file_path.name}")
        print()

        sys.path.insert(0, str(tmp_path))
        try:
            importlib.invalidate_caches()
            pkg = importlib.import_module(PACKAGE_NAME)
            calc_mod = importlib.import_module(f"{PACKAGE_NAME}.calculator")

            print("=== 2. Package Attributes & Public Exports ===")
            print(f"pkg.__name__    : {pkg.__name__!r}")
            print(f"pkg.__package__ : {pkg.__package__!r}")
            print(f"pkg.__all__     : {pkg.__all__}")
            print(f"calc.__package__: {calc_mod.__package__!r}")
            print()

            print("=== 3. Executing Package Functions (Using Relative Import) ===")
            report = pkg.average_report("latency_ms", [12.4, 15.6, 11.0, 13.0])
            formatted = pkg.format_metric("uptime_pct", 99.95)
            print(f"average_report -> {report}")
            print(f"format_metric  -> {formatted}")
            print()

            loaded_submodules = sorted(
                name
                for name in sys.modules
                if name == PACKAGE_NAME or name.startswith(f"{PACKAGE_NAME}.")
            )
            print("=== 4. Loaded Entries in sys.modules ===")
            for mod_name in loaded_submodules:
                print(f"  - {mod_name}")
        finally:
            cleanup_imported_package(PACKAGE_NAME, str(tmp_path))

    print()
    print(f"Cleanup verified (in sys.modules?): {PACKAGE_NAME in sys.modules}")


if __name__ == "__main__":
    main()
