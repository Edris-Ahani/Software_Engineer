# Chapter 008: Files, Serialization, and Paths

> **Language:** English | [Persian](008_Files_Serialization_and_Paths_Persian.md)  
> **Navigation:** [Course Index](../README_English.md) | [← Chapter 007: Modules, Packages, and Environments](../007_Modules_Packages_and_Environments/007_Modules_Packages_and_Environments_English.md) | [Chapter 009: Error Handling and Context Managers →](../009_Error_Handling_and_Context_Managers/009_Error_Handling_and_Context_Managers_English.md)

---

## 1. Modern Path Manipulation with `pathlib.Path`

Historically, Python code manipulated filesystem paths as raw strings via `os.path.join`, `os.path.dirname`, and `os.path.splitext`. Since Python 3.4, **`pathlib.Path`** provides an object-oriented, cross-platform abstraction that works cleanly across Windows backslashes (`\`) and POSIX forward slashes (`/`).

```python
from pathlib import Path

base = Path("data") / "reports" / "2026"
report = base / "summary.csv"

print(report.name)                  # "summary.csv"
print(report.stem)                  # "summary"
print(report.suffix)                # ".csv"
print(report.parent)                # Path("data/reports/2026")
print(report.with_suffix(".json"))  # Path("data/reports/2026/summary.json")
```

Key `pathlib` advantages:
- **Safe path joining with `/`**: Automatically normalizes OS separators.
- **Directory creation**: `path.mkdir(parents=True, exist_ok=True)` replaces verbose `if not os.path.exists(...)` checks.
- **Discovery**: `path.glob("*.log")` and `path.rglob("*.py")` lazily yield matching `Path` objects.
- **Direct convenience methods**: `read_text(encoding="utf-8")`, `write_text(..., encoding="utf-8")`, `read_bytes()`, and `write_bytes()` are concise for small files.

---

## 2. Text I/O, Encodings, Binary I/O, and Streaming

### Always Specify `encoding="utf-8"` Explicitly

Omitting `encoding=` in `open()` makes Python fall back to the operating system's locale encoding (historically `cp1252` or similar legacy codepages on Windows, vs `UTF-8` on Linux/macOS). That silent difference causes `UnicodeDecodeError` or garbled characters whenever code moves across machines. Always pass `encoding="utf-8"` explicitly for text files (see PEP 597 / PEP 686).

### Text Mode vs. Binary Mode

- **Text mode (`"r"`, `"w"`, `"a"`, `"x"`)**: Decodes raw bytes into `str` and normalizes universal line endings (`\r\n` vs `\n`).
- **Binary mode (`"rb"`, `"wb"`)**: Reads and writes raw `bytes` verbatim without encoding conversion or newline translation—mandatory for images, compressed archives, network packets, cryptographic hashes, and fixed-width binary formats.

### Streaming Large Files in $O(1)$ Memory

Calling `file.read()` or `file.readlines()` loads the entire file into RAM. For gigabyte-scale log files or datasets, iterate directly over the file object—Python reads buffered chunks under the hood and yields one line at a time in constant memory:

```python
from pathlib import Path

def count_errors(log_path: Path) -> int:
    error_count = 0
    with log_path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if "[ERROR]" in line:
                error_count += 1
    return error_count
```

---

## 3. Structured Serialization: CSV, JSON, and INI

### CSV (`csv.DictReader` and `csv.DictWriter`)

Never split CSV rows with `line.split(",")`—real CSV data contains quoted commas, escaped quotes, and embedded newlines. Use the standard `csv` module and **always pass `newline=""`** when opening CSV files so the `csv` module controls line-ending translation properly (otherwise Windows writes blank lines between every row).

```python
import csv
from pathlib import Path

with Path("orders.csv").open("r", encoding="utf-8", newline="") as handle:
    for row in csv.DictReader(handle):
        print(row["order_id"], row["amount"])
```

### JSON (`json`) and Custom Codecs

`json` maps Python `dict`, `list`, `str`, `int`, `float`, `bool`, and `None` to standard UTF-8 JSON. However, JSON does **not** natively support `Decimal`, `datetime`, `Path`, `set`, or `UUID`.

To preserve exact types (critical for financial `Decimal` values and timezone-aware `datetime` timestamps):
- Pass a `default=` callback to `json.dumps()` to convert custom types into tagged dictionaries or ISO-8601 strings.
- Pass an `object_hook=` callback to `json.loads()` to reconstruct the original Python types cleanly.

### INI Configuration (`configparser`)

For simple human-editable `.ini` configuration files, `configparser.ConfigParser` provides typed accessors (`getint`, `getfloat`, `getboolean`) that safely parse `"true"`, `"false"`, `"yes"`, `"no"`, `"1"`, and `"0"`. (For reading TOML files such as `pyproject.toml`, Python 3.11+ also includes `tomllib` in the standard library.)

### Security Warning: Why You Must Never Unpickle Untrusted Data

Python's `pickle` module can serialize arbitrary Python objects, **but `pickle.loads()` is NOT a safe data format—it is a stack-based virtual machine that executes arbitrary code during deserialization**. Loading a malicious pickle payload from a network request, uploaded file, cookie, or untrusted cache grants an attacker instant Remote Code Execution (RCE).

- **Use JSON, CSV, TOML, SQLite, MessagePack, or Protocol Buffers** for data exchange, APIs, and persistent storage.
- Reserve `pickle` strictly for internal, trusted, ephemeral IPC (such as `multiprocessing` queues between your own processes) where both producer and consumer share the same trust boundary.

---

## 4. Crash-Safe Atomic Writes and Temporary Files

Opening a critical state or config file directly with `open(path, "w")` truncates the file to 0 bytes immediately. If the process crashes, runs out of disk space, or raises an exception mid-serialization, the original data is permanently lost and a half-written corrupted file remains on disk.

### The Atomic Write Pattern

1. Create a temporary file in the **same directory** (`dir=target.parent`) using `tempfile.NamedTemporaryFile(delete=False)`. Same-directory placement guarantees both paths reside on the same filesystem mount.
2. Write the complete payload, call `flush()`, and call `os.fsync(f.fileno())` to push buffered pages to storage.
3. Close the temporary file (required on Windows before replacing).
4. Atomically swap it into place with `os.replace(temp_path, target)`—guaranteed atomic on POSIX and an atomic/overwrite rename on Windows.
5. In an `except` block, remove the orphan temp file if anything failed before `os.replace`.

For multi-file scratch work or unit tests, always wrap work in `tempfile.TemporaryDirectory()` so cleanup is guaranteed automatically when the `with` block exits.

---

## 5. Runnable Examples

### Example 1: [`001_pathlib_and_file_streaming.py`](examples/001_pathlib_and_file_streaming.py)
- **Purpose:** Demonstrates `pathlib.Path` composition (`name`, `stem`, `suffix`, `with_suffix`, `rglob`), UTF-8 text generation, $O(1)$-memory line-by-line streaming over 5,000 log lines, and framed binary I/O with header verification.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/001_pathlib_and_file_streaming.py`
  - Linux/macOS: `python3 008_Files_Serialization_and_Paths/examples/001_pathlib_and_file_streaming.py`
- **Input:** None (operates inside a self-cleaning `TemporaryDirectory`).
- **Expected output summary:** Prints path components, reports 5,000 lines streamed with breakdown `{'INFO': 3000, 'WARNING': 1000, 'ERROR': 1000}`, confirms valid binary magic header and decoded UTF-8 payload, and lists created files via `rglob`.
- **Limitations:** Synthetic log size is kept to 5,000 lines for instant execution; the exact same loop scales unchanged to multi-gigabyte logs.

### Example 2: [`002_csv_and_json_pipelines.py`](examples/002_csv_and_json_pipelines.py)
- **Purpose:** Builds an end-to-end serialization pipeline: writes and reads orders via `csv.DictWriter`/`DictReader`, filters paid orders into `Decimal` + `datetime` records, round-trips them through `json.dumps`/`json.loads` with custom codecs, and reads typed INI settings via `configparser`.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/002_csv_and_json_pipelines.py`
  - Linux/macOS: `python3 008_Files_Serialization_and_Paths/examples/002_csv_and_json_pipelines.py`
- **Input:** None (uses a self-cleaning `TemporaryDirectory`).
- **Expected output summary:** Reports 2 paid orders totaling `$170.45`, verifies restored JSON fields have exact types `Decimal` and `datetime`, and prints parsed `host`, `port` (`int`), `debug` (`bool`), and `timeout` (`float`).
- **Limitations:** Custom JSON tagging (`__type__`) assumes trusted schemas and no colliding user keys named `__type__`.

### Example 3: [`003_atomic_writes_and_tempfiles.py`](examples/003_atomic_writes_and_tempfiles.py)
- **Purpose:** Implements `atomic_write_text()` using `tempfile.NamedTemporaryFile` + `os.fsync()` + `os.replace()`, writes Version 1, simulates a mid-write crash during Version 2 to prove Version 1 stays intact with zero orphan `.tmp` files, and then performs a clean atomic upgrade to Version 2.
- **Working directory:** `093_Python/`
- **Run commands:**
  - Windows: `cmd /c py -3.12 008_Files_Serialization_and_Paths/examples/003_atomic_writes_and_tempfiles.py`
  - Linux/macOS: `python3 008_Files_Serialization_and_Paths/examples/003_atomic_writes_and_tempfiles.py`
- **Input:** None (operates in a temporary workspace).
- **Expected output summary:** Shows Version 1 written, simulated crash caught and orphan `.tmp` removed, Version 1 still intact on disk (`Leftover .tmp files count : 0`), and clean replacement with Version 2.
- **Limitations:** On Windows, `os.replace()` can fail with `PermissionError` if another process currently holds an open handle to `target` without share-delete permissions.

---

## 6. Common Mistakes & Pitfalls

1. **Omitting `encoding="utf-8"`:** Causes platform-dependent failures on Windows when files contain non-ASCII text (such as Persian, emojis, or accented letters).
2. **Forgetting `newline=""` with `csv`:** On Windows, opening a CSV file without `newline=""` produces doubled `\r\r\n` line endings and blank rows between every record.
3. **Writing temporary files to `/tmp` before `os.replace()`:** If `/tmp` is on a different filesystem mount than the destination directory, `os.replace()` raises `OSError: [Errno 18] Invalid cross-device link`. Always pass `dir=target.parent`.
4. **Using `float` for money in JSON/CSV:** Floating-point arithmetic turns `0.1 + 0.2` into `0.30000000000000004`. Store monetary values as strings or integer minor units (cents) and parse into `decimal.Decimal`.
5. **Using `pickle` for user-supplied files or API caches:** Exposes your application directly to Remote Code Execution.

---

## 7. Practice Exercises

1. **Log Error Extractor:** Write a streaming utility `extract_errors(src: Path, dst: Path) -> int` that reads a large log file line-by-line, writes only lines containing `[ERROR]` to `dst` using atomic replacement, and returns the number of extracted lines.
2. **CSV-to-JSONL Converter:** Convert a multi-row CSV file into JSON Lines (`.jsonl`, one compact JSON object per line) while converting numeric columns cleanly and skipping blank rows.
3. **Safe Config Updater:** Implement a helper that reads an INI file with `configparser`, updates a single key in a section, and writes the updated configuration back atomically without corrupting the file on error.
