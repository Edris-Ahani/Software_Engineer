"""Demonstrate contextlib.ExitStack, suppress, and LIFO cleanup guarantees.

Purpose:
    Show how `contextlib.ExitStack` manages a dynamic number of resources
    known only at runtime, guarantees LIFO (Last-In, First-Out) cleanup even
    when an intermediate setup fails, and pairs cleanly with `contextlib.suppress`.

Concepts demonstrated:
    - Managing a dynamic list of files with `ExitStack.enter_context()`
    - Registering arbitrary cleanup callbacks via `ExitStack.callback()`
    - LIFO teardown order even when an exception interrupts execution
    - Narrowly ignoring expected exceptions with `contextlib.suppress()`

How to run:
    Windows: cmd /c py -3.12 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py
    Linux/macOS: python3 009_Error_Handling_and_Context_Managers/examples/003_exit_stack_and_cleanup.py
"""

from __future__ import annotations

import tempfile
from contextlib import ExitStack, suppress
from pathlib import Path


def merge_dynamic_files(input_paths: list[Path], output_path: Path) -> int:
    """Open an arbitrary number of input files together and merge them line-by-line."""
    written_lines = 0
    with ExitStack() as stack:
        readers = [
            stack.enter_context(path.open("r", encoding="utf-8"))
            for path in input_paths
        ]
        writer = stack.enter_context(output_path.open("w", encoding="utf-8"))
        stack.callback(lambda: print("  [Callback] Finished closing merge handles."))

        for index, reader in enumerate(readers, start=1):
            for line in reader:
                writer.write(f"[src-{index}] {line}")
                written_lines += 1
    return written_lines


def demonstrate_lifo_cleanup_on_error() -> None:
    """Show that ExitStack unwinds registered callbacks in strict LIFO order."""
    print("=== 2. LIFO Cleanup Order on Error ===")
    teardown_order: list[str] = []
    try:
        with ExitStack() as stack:
            stack.callback(teardown_order.append, "resource-1")
            stack.callback(teardown_order.append, "resource-2")
            stack.callback(teardown_order.append, "resource-3")
            raise RuntimeError("Simulated mid-pipeline error")
    except RuntimeError as exc:
        print(f"Caught error    : {exc}")
    print(f"Teardown order  : {teardown_order}")
    print()


def demonstrate_suppress(workspace: Path) -> None:
    """Show safe, explicit ignoring of a specific expected exception."""
    print("=== 3. contextlib.suppress for Expected Missing Files ===")
    missing_file = workspace / "does_not_exist.tmp"
    with suppress(FileNotFoundError):
        missing_file.unlink()
    print(f"Safely ignored missing file deletion: {missing_file.name}")


def main() -> None:
    """Run ExitStack and suppress demonstrations inside a temporary directory."""
    with tempfile.TemporaryDirectory(prefix="py_exitstack_demo_") as tmp_str:
        workspace = Path(tmp_str)
        inputs: list[Path] = []
        for idx in range(1, 4):
            src = workspace / f"part_{idx}.txt"
            src.write_text(f"alpha-{idx}\nbeta-{idx}\n", encoding="utf-8")
            inputs.append(src)

        merged = workspace / "merged.txt"
        print("=== 1. Dynamic Resource Management with ExitStack ===")
        line_count = merge_dynamic_files(inputs, merged)
        print(f"Merged {len(inputs)} files into {merged.name} ({line_count} lines):")
        print(merged.read_text(encoding="utf-8").strip())
        print()

        demonstrate_lifo_cleanup_on_error()
        demonstrate_suppress(workspace)


if __name__ == "__main__":
    main()
