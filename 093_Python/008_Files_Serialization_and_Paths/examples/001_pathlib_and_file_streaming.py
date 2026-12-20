"""Demonstrate pathlib.Path operations, UTF-8 text I/O, binary I/O, and streaming.

Purpose:
    Show modern cross-platform path manipulation with `pathlib.Path`, safe
    explicit UTF-8 text reading/writing, binary file framing, and O(1)-memory
    line-by-line streaming over large log files.

Concepts demonstrated:
    - Composing and inspecting paths with `pathlib.Path` (`parent`, `stem`, `suffix`, `glob`)
    - Explicit `encoding="utf-8"` text I/O using context managers
    - Binary I/O with `bytes` and header verification
    - Streaming a multi-thousand-line file without loading it all into RAM

How to run:
    Windows: cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/001_pathlib_and_file_streaming.py
    Linux/macOS: python3 008_Files_Serialization_and_Paths/examples/001_pathlib_and_file_streaming.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path


def demonstrate_path_operations(base_dir: Path) -> Path:
    """Create nested directories and inspect pathlib.Path properties."""
    print("=== 1. pathlib.Path Composition & Inspection ===")
    logs_dir = base_dir / "data" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / "service_2026.log"
    print(f"Name      : {log_file.name}")
    print(f"Stem      : {log_file.stem}")
    print(f"Suffix    : {log_file.suffix}")
    print(f"Parent    : {log_file.parent.name}")
    print(f"With .bak : {log_file.with_suffix('.bak').name}")
    print()
    return log_file


def write_and_stream_log(log_file: Path, total_lines: int = 5000) -> None:
    """Write a synthetic log file and stream it line-by-line in O(1) memory."""
    print("=== 2. UTF-8 Writing & Line-by-Line Streaming ===")
    levels = ("INFO", "INFO", "INFO", "WARNING", "ERROR")
    with log_file.open("w", encoding="utf-8", newline="\n") as writer:
        for idx in range(1, total_lines + 1):
            level = levels[idx % len(levels)]
            writer.write(f"2026-01-15T10:{idx % 60:02d}:00Z [{level}] event_id={idx}\n")

    counts: dict[str, int] = {"INFO": 0, "WARNING": 0, "ERROR": 0}
    with log_file.open("r", encoding="utf-8") as reader:
        for line in reader:
            for level in counts:
                if f"[{level}]" in line:
                    counts[level] += 1
                    break

    print(f"File size (bytes) : {log_file.stat().st_size}")
    print(f"Lines processed   : {total_lines}")
    print(f"Level breakdown   : {counts}")
    print()


def demonstrate_binary_io(base_dir: Path) -> None:
    """Write and verify a compact binary file with a custom magic header."""
    print("=== 3. Binary I/O ===")
    bin_file = base_dir / "packet.bin"
    magic = b"PYDEMO\x01"
    payload = "UTF-8 payload -> 42".encode("utf-8")
    record = magic + len(payload).to_bytes(4, byteorder="big") + payload

    bin_file.write_bytes(record)

    with bin_file.open("rb") as stream:
        header = stream.read(len(magic))
        length_bytes = stream.read(4)
        payload_len = int.from_bytes(length_bytes, byteorder="big")
        decoded_payload = stream.read(payload_len).decode("utf-8")

    print(f"Header valid    : {header == magic}")
    print(f"Payload length  : {payload_len} bytes")
    print(f"Decoded payload : {decoded_payload!r}")
    print()


def list_workspace_files(base_dir: Path) -> None:
    """Recursively list all created files using Path.rglob."""
    print("=== 4. Recursive Glob Discovery ===")
    for path in sorted(base_dir.rglob("*")):
        if path.is_file():
            rel = path.relative_to(base_dir)
            print(f"  - {rel.as_posix()} ({path.stat().st_size} bytes)")


def main() -> None:
    """Run all pathlib and streaming demonstrations in a temporary directory."""
    with tempfile.TemporaryDirectory(prefix="py_path_demo_") as tmp_str:
        workspace = Path(tmp_str)
        log_file = demonstrate_path_operations(workspace)
        write_and_stream_log(log_file, total_lines=5000)
        demonstrate_binary_io(workspace)
        list_workspace_files(workspace)


if __name__ == "__main__":
    main()
