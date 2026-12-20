"""Demonstrate crash-safe atomic file writes and safe temporary workspaces.

Purpose:
    Show how to update an existing file atomically using a temporary file in
    the same directory followed by `os.replace()`, preventing half-written or
    corrupted files if an error occurs mid-write.

Concepts demonstrated:
    - Why direct `open(..., "w")` can leave corrupted files on mid-write failure
    - Writing to `tempfile.NamedTemporaryFile(dir=target.parent, delete=False)`
    - Flushing buffers and calling `os.fsync()` before `os.replace()`
    - Cleaning up orphan temp files if an exception occurs before replacement

How to run:
    Windows: cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/003_atomic_writes_and_tempfiles.py
    Linux/macOS: python3 008_Files_Serialization_and_Paths/examples/003_atomic_writes_and_tempfiles.py
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_text(target: Path, content: str, encoding: str = "utf-8") -> None:
    """Atomically write text to target using a same-directory temp file + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        os.replace(temp_path, target)
    except Exception:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise


def simulated_failing_atomic_write(target: Path) -> None:
    """Simulate a crash midway through writing to prove target stays intact."""
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write('{"version": 2, "partial": ')
            temp_file.flush()
            raise RuntimeError("Simulated power loss or serialization failure")
    except RuntimeError as exc:
        print(f"Caught simulated write failure: {exc}")
        if temp_path is not None and temp_path.exists():
            temp_path.unlink(missing_ok=True)
            print("Orphan temporary file removed safely.")


def main() -> None:
    """Run atomic write success and failure-recovery demonstrations."""
    with tempfile.TemporaryDirectory(prefix="py_atomic_demo_") as tmp_str:
        workspace = Path(tmp_str)
        state_file = workspace / "app_state.json"

        print("=== 1. Initial Atomic Write (Version 1) ===")
        v1_data: dict[str, Any] = {"version": 1, "status": "healthy", "items": [1, 2, 3]}
        atomic_write_text(state_file, json.dumps(v1_data, indent=2))
        print(f"State on disk: {json.loads(state_file.read_text(encoding='utf-8'))}")
        print()

        print("=== 2. Simulated Crash During Version 2 Write ===")
        simulated_failing_atomic_write(state_file)
        preserved = json.loads(state_file.read_text(encoding="utf-8"))
        print(f"State still intact on disk: {preserved}")
        print(f"Leftover .tmp files count : {len(list(workspace.glob('*.tmp')))}")
        print()

        print("=== 3. Successful Atomic Replacement (Version 2) ===")
        v2_data: dict[str, Any] = {"version": 2, "status": "upgraded", "items": [1, 2, 3, 4]}
        atomic_write_text(state_file, json.dumps(v2_data, indent=2))
        print(f"Updated state on disk: {json.loads(state_file.read_text(encoding='utf-8'))}")


if __name__ == "__main__":
    main()
