"""Chapter 001 - Example 001: Hello World and Python Environment Inspector.

Purpose:
    Demonstrate a clean Python entry point while inspecting the active Python
    interpreter, runtime environment, standard library search paths, default
    text encoding, and core design principles from the Zen of Python (PEP 20).

Concepts demonstrated:
    - Module docstrings, type hints, and the `if __name__ == "__main__":` guard
    - Inspecting `sys` and `platform` runtime metadata
    - Understanding `sys.path` module resolution order
    - Checking default UTF-8 and filesystem encodings
    - Summarizing key aphorisms from PEP 20 (The Zen of Python)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
    Linux / macOS (from 093_Python/):
        python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
"""

from __future__ import annotations

import os
import platform
import sys
from typing import Sequence


ZEN_HIGHLIGHTS: tuple[str, ...] = (
    "Beautiful is better than ugly.",
    "Explicit is better than implicit.",
    "Simple is better than complex.",
    "Readability counts.",
    "Errors should never pass silently.",
    "In the face of ambiguity, refuse the temptation to guess.",
    "There should be one-- and preferably only one --obvious way to do it.",
)


def collect_environment_info() -> dict[str, str]:
    """Gather core metadata describing the active Python runtime."""
    version_tuple = sys.version_info
    version_short = f"{version_tuple.major}.{version_tuple.minor}.{version_tuple.micro}"
    return {
        "python_version": version_short,
        "python_implementation": platform.python_implementation(),
        "python_compiler": platform.python_compiler(),
        "executable": sys.executable,
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "default_encoding": sys.getdefaultencoding(),
        "filesystem_encoding": sys.getfilesystemencoding(),
        "stdout_encoding": getattr(sys.stdout, "encoding", "unknown") or "unknown",
        "current_working_dir": os.getcwd(),
    }


def format_sys_path(paths: Sequence[str], limit: int = 5) -> list[str]:
    """Format the first `limit` entries of `sys.path` for readable display."""
    formatted: list[str] = []
    for index, entry in enumerate(paths[:limit], start=1):
        display_entry = entry if entry else "<current working directory>"
        formatted.append(f"  {index}. {display_entry}")
    remaining = len(paths) - limit
    if remaining > 0:
        formatted.append(f"  ... ({remaining} additional path entries omitted)")
    return formatted


def print_section(title: str) -> None:
    """Print a consistent section header."""
    print(f"\n=== {title} ===")


def main() -> None:
    """Run the environment inspection report."""
    print("Hello from Python! Runtime environment report:")

    print_section("1. Interpreter & Platform Metadata")
    env_info = collect_environment_info()
    for key, value in env_info.items():
        print(f"  {key:22s}: {value}")

    print_section("2. Module Search Path (sys.path preview)")
    for line in format_sys_path(sys.path, limit=5):
        print(line)

    print_section("3. Virtual Environment Check")
    in_venv = sys.prefix != sys.base_prefix
    print(f"  sys.prefix      : {sys.prefix}")
    print(f"  sys.base_prefix : {sys.base_prefix}")
    print(f"  inside_venv     : {in_venv}")

    print_section("4. Key Principles from PEP 20 (The Zen of Python)")
    for idx, principle in enumerate(ZEN_HIGHLIGHTS, start=1):
        print(f"  {idx}. {principle}")


if __name__ == "__main__":
    main()
