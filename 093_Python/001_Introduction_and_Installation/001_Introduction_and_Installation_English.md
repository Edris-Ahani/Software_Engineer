# Chapter 001: Introduction to Python, Execution Model, and Installation

> **Language:** English | [Persian](001_Introduction_and_Installation_Persian.md)  
> **Course Navigation:** [Course Index](../README_English.md) | **Next Chapter:** [Chapter 002 — Variables, Data Types, and Operators](../002_Variables_Data_Types_and_Operators/002_Variables_Data_Types_and_Operators_English.md)

---

## 1. What Is Python and Why Engineers Use It?

Python is a high-level, general-purpose, dynamically typed, garbage-collected programming language created by Guido van Rossum and first released in 1991. Its design philosophy—codified in **PEP 20 (The Zen of Python)**—prioritizes human readability, explicitness, and simplicity over syntactic cleverness.

From a software engineering perspective, Python's core strengths are:

1. **High Developer Velocity:** Clean indentation-based syntax and expressive built-in data structures let engineers write maintainable production code quickly.
2. **"Batteries Included" Standard Library:** Python ships with rich built-in modules for networking, JSON/CSV/SQLite, concurrency, cryptography hashes, regular expressions, testing (`unittest`), and OS automation.
3. **Interoperability (Glue Language):** CPython exposes a mature C API (`PyObject`), enabling compute-heavy libraries such as NumPy, PyTorch, Polars, and Cryptography to run compiled C, C++, or Rust kernels while presenting an ergonomic Python API.
4. **Gradual Static Typing:** Optional type annotations (PEP 484+) combined with static type checkers (`mypy`, `pyright`, `ty`) allow large engineering teams to enforce strong interfaces without giving up dynamic prototyping.

### Real-World Production Domains
- **Backend Web & APIs:** FastAPI, Django, Flask, Litestar.
- **Data Engineering & Analytics:** Apache Airflow, Dagster, Polars, DuckDB, PySpark.
- **AI & Machine Learning:** PyTorch, JAX, scikit-learn, Hugging Face Transformers.
- **DevOps, SRE & Automation:** Infrastructure scripting, CLI tools, Ansible, test automation (`pytest`).
- **Scientific & Financial Computing:** SciPy, SymPy, quantitative analysis pipelines.

---

## 2. How CPython Executes Your Code (Internals)

People often call Python an "interpreted language," which is an oversimplification. The reference implementation, **CPython**, actually **compiles** your `.py` source files into platform-independent **bytecode** and then executes that bytecode inside a stack-based virtual machine.

```text
  .py Source File
        |
        v
  [1. Tokenizer & PEG Parser]  ---> SyntaxError if grammar is invalid
        |
        v
  [2. Abstract Syntax Tree (AST)]   (Inspectable via `ast.parse`)
        |
        v
  [3. Bytecode Compiler]       ---> Produces `CodeType` + `.pyc` cache in `__pycache__/`
        |
        v
  [4. Python Virtual Machine (PVM)] (Executes opcodes in the evaluation loop)
```

### Key Architectural Details
- **PEG Parser (PEP 617):** Since Python 3.9, CPython uses a Parsing Expression Grammar (PEG) parser that supports cleaner grammar rules (such as structural pattern matching and parenthesized context managers).
- **`.pyc` Bytecode Caching:** When you import a module, CPython saves the compiled bytecode inside `__pycache__/module.cpython-312.pyc`. On subsequent runs, if the source timestamp and size (or hash) match, CPython skips parsing and compiling, speeding up startup—not loop runtime.
- **Memory Management:** CPython combines **reference counting** (immediate deallocation when an object's refcount hits zero) with a **cyclic garbage collector** (`gc` module) that detects and cleans reference cycles (e.g., `a -> b -> a`).
- **Alternative Runtimes:** Beyond CPython, the ecosystem includes **PyPy** (JIT compiler for pure Python), **MicroPython** (microcontrollers), and **CPython Free-Threaded builds** (PEP 703, experimental/optional no-GIL builds introduced starting in Python 3.13+ and maturing through Python 3.14–3.15).

---

## 3. Official Installation Guide (Windows, Linux, macOS)

> **Release Note (Late 2026):** As of late 2026, the latest stable release series is **Python 3.15.x**. All standard-library examples in this repository are designed to run cleanly on **Python 3.10+** (and are verified on Python 3.12+). Always verify exact installer checksums and version lifecycles on the official sources below.

**Official Documentation & Downloads:**
- Official Python Downloads: https://www.python.org/downloads/
- Official Python 3 Documentation: https://docs.python.org/3/
- Official `uv` Documentation (modern Python & environment manager): https://docs.astral.sh/uv/

### 3.1 Windows Installation

**Option A — Official Installer / Python Install Manager (Recommended for beginners):**
1. Download the official installer from https://www.python.org/downloads/.
2. During setup, enable **"Add python.exe to PATH"** and keep the **`py` launcher** enabled.
3. Verify installation in Command Prompt or PowerShell (using `cmd /c`):

```powershell
cmd /c py --list
cmd /c py --version
cmd /c python --version
```

The Windows `py` launcher allows you to target a specific installed minor version cleanly (for example, `cmd /c py -3.12 script.py` or `cmd /c py -3.15 script.py`).

**Option B — Installing via `winget`:**

```powershell
cmd /c winget install --id Python.Python.3.12 --exact
```

**Option C — Modern Toolchain with `uv`:**
`uv` (by Astral) manages Python versions, virtual environments, and fast reproducible package installs:

```powershell
cmd /c winget install --id astral-sh.uv --exact
cmd /c uv python install 3.12
cmd /c uv --version
```

### 3.2 Linux Installation (Ubuntu / Debian / Fedora)

> **Warning:** Never remove or overwrite your distribution's `/usr/bin/python3` system interpreter—OS package managers and system tools depend on it.

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
python3 --version
```

**Fedora / RHEL-based:**
```bash
sudo dnf install -y python3 python3-pip
python3 --version
```

**Installing Multiple/Latest Python Versions Safely with `uv` (Recommended on Linux):**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
uv run --python 3.12 python --version
```

### 3.3 macOS Installation

**Option A — Official macOS Universal Installer:**
1. Download the `.pkg` installer from https://www.python.org/downloads/.
2. Run the package and execute the bundled `Install Certificates.command` script inside `/Applications/Python 3.x/` so HTTPS requests verify TLS certificates cleanly.

**Option B — Homebrew or `uv`:**
```bash
brew install python
python3 --version

# Or install uv for side-by-side version management:
brew install uv
uv python install 3.12
```

---

## 4. Virtual Environments and Project Isolation

Never install third-party project dependencies into your global system Python. Always isolate each project with a **virtual environment** (`venv` or `uv venv`).

### Creating and Using a Standard `venv`

**Windows (`cmd /c`):**
```powershell
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\python.exe --version
cmd /c .venv\Scripts\python.exe -m pip list
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
deactivate
```

### How Virtual Environments Work Under the Hood
A virtual environment does **not** copy the entire Python installation. Instead, it creates a lightweight directory containing:
- A `pyvenv.cfg` file pointing to the base interpreter (`sys.base_prefix`).
- A thin Python executable/symlink that sets `sys.prefix` to `.venv`.
- Its own `site-packages/` directory prepended to `sys.path`.

You can confirm whether code is running inside a virtual environment by checking `sys.prefix != sys.base_prefix` (as demonstrated in Example 001).

---

## 5. Interactive REPL vs. Scripts vs. Modules

Python supports three primary execution styles:

1. **Interactive REPL (`python` / `py -3.12`):** Ideal for quick calculations, inspecting standard library objects with `dir()` and `help()`, and verifying small snippets.
2. **Script Execution (`python path/to/script.py`):** Sets `__name__ = "__main__"` inside that file and adds the script's directory to `sys.path[0]`.
3. **Module Execution (`python -m package.module`):** Resolves the module using `sys.path` (adding the current working directory to `sys.path[0]`), which makes relative package imports work reliably.

### Why `if __name__ == "__main__":` Matters
When a Python file is executed directly, its built-in `__name__` attribute equals `"__main__"`. When another file imports it, `__name__` equals the module's import name (for example, `"utils"`). Guarding top-level execution inside `if __name__ == "__main__":` prevents unintended side effects (like printing output or starting servers) during imports and unit tests.

---

## 6. Runnable Examples

All examples in this chapter use **only the Python standard library**, require no interactive input, and run on Python 3.10+.

### Example 001: [001_hello_and_environment_info.py](examples/001_hello_and_environment_info.py)
- **Purpose:** Prints interpreter version, implementation, compiler, platform, `sys.path` entries, encoding settings, virtual environment status, and key Zen of Python principles.
- **Input:** None (reads runtime metadata from `sys`, `platform`, and `os`).
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
  ```
- **Expected Output Summary:** Four structured sections displaying the active Python version (e.g., `3.12.x`), executable path, first five `sys.path` entries, `inside_venv` boolean, and seven numbered PEP 20 aphorisms.
- **Limitations:** Exact paths and platform strings vary by operating system and local Python installation.

### Example 002: [002_bytecode_and_execution_model.py](examples/002_bytecode_and_execution_model.py)
- **Purpose:** Walks through CPython's four-stage execution pipeline: parsing source text into an AST (`ast.parse`), compiling to a `CodeType` object (`compile`), inspecting bytecode instructions (`dis.get_instructions`), and executing the compiled code object in an isolated dictionary namespace (`exec`).
- **Input:** Embedded `SAMPLE_SOURCE` string defining a `compute_total` function.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 001_Introduction_and_Installation/examples/002_bytecode_and_execution_model.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 001_Introduction_and_Installation/examples/002_bytecode_and_execution_model.py
  ```
- **Expected Output Summary:** Prints the source snippet, an indented AST tree preview, code object metadata (`co_varnames`, `co_names`, `co_consts`), disassembled bytecode instructions for `compute_total`, and the final computed result `130.8`.
- **Limitations:** Exact bytecode opcodes and byte lengths differ across CPython minor releases (e.g., 3.10 vs. 3.12 vs. 3.15) because CPython's adaptive specializing interpreter evolves each release. Never depend on raw bytecode layout in production code.

---

## 7. Common Mistakes & Pitfalls

1. **Running `pip` for the Wrong Python Version:**
   - *Mistake:* Running bare `pip install pkg` when multiple Python installations exist on PATH.
   - *Fix:* Always invoke pip through the target interpreter: `py -3.12 -m pip install pkg` (Windows) or `python3 -m pip install pkg` (Linux/macOS).
2. **Naming Your Script After a Standard Library Module:**
   - *Mistake:* Naming a file `random.py`, `json.py`, or `ast.py` in your working directory. Because the script's directory is at `sys.path[0]`, `import random` imports your own file instead of the standard library, causing confusing `AttributeError` failures.
   - *Fix:* Use descriptive, non-colliding filenames (e.g., `dice_simulator.py`).
3. **Mixing Tabs and Spaces for Indentation:**
   - *Mistake:* Combining tab characters and spaces in the same block raises `TabError: inconsistent use of tabs and spaces in indentation`.
   - *Fix:* Follow **PEP 8**: configure your editor to insert **4 spaces** per indentation level.
4. **Assuming Python 3.x Windows Console Encoding Is Always UTF-8:**
   - *Mistake:* Older Windows consoles may default to legacy code pages (like `cp1252`), causing `UnicodeEncodeError` when printing non-ASCII text.
   - *Fix:* Set `PYTHONUTF8=1` or run with `-X utf8`, and always specify `encoding="utf-8"` when opening files.
5. **Omitting `if __name__ == "__main__":`:**
   - *Mistake:* Placing executable script statements at top level causes them to run immediately whenever another module imports a helper function from that file.

---

## 8. Mini Practice Exercises

1. **Environment Compatibility Guard:** Write a standalone script that inspects `sys.version_info`. If the interpreter is older than Python 3.10, print a clear upgrade message and exit with status code `1` (`sys.exit(1)`); otherwise print a success message with the full `major.minor.micro` version and platform name.
2. **AST Function Finder:** Using `ast.parse` and `ast.walk`, write a script that accepts a multi-function Python source string and lists every `ast.FunctionDef` name along with the number of arguments it accepts and its starting line number (`node.lineno`).
3. **Bytecode Comparison:** Use `dis.dis` to compare two functions: one that computes `x * 2` and one that computes `x + x`. Observe how CPython generates bytecode instructions and constants (`co_consts`) for both functions.
