# Installation and Execution Guide (`093_Python`)

[Persian](RUNNING_Persian.md) · [Handbook Index](README_English.md) · [Validation Report](VALIDATION_English.md)

This guide explains how to install Python on Windows, Linux, and macOS, create isolated virtual environments, and run every example and test in `093_Python`.

---

## 1. Official Python Installation

Always download Python from official sources:

- **Official Python Downloads:** [https://www.python.org/downloads/](https://www.python.org/downloads/)
- **Official Python Documentation:** [https://docs.python.org/3/](https://docs.python.org/3/)
- **Official `uv` Package & Python Manager:** [https://docs.astral.sh/uv/](https://docs.astral.sh/uv/)

> **Version Note:** As of December 2026, Python 3.15.x is the latest stable release series on python.org, while Python 3.10–3.14 remain widely deployed. Every runnable example in `093_Python` uses only the Python standard library and works cleanly on **Python 3.10 and newer** (verified locally on Python 3.12).

### Windows

1. **Official Installer:** Download the 64-bit installer from [python.org/downloads/windows](https://www.python.org/downloads/windows/), check **"Add python.exe to PATH"**, and keep the **`py` launcher** enabled.
2. **Or via `winget`:**
   ```bat
   cmd /c winget install Python.Python.3.12
   ```
3. **Verify installed versions:**
   ```bat
   cmd /c py --list
   cmd /c py -3.12 --version
   ```

### Linux (Ubuntu / Debian / Fedora)

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y python3 python3-venv python3-pip

# Fedora
sudo dnf install -y python3 python3-pip

python3 --version
```

### macOS

1. Download the universal2 installer from [python.org/downloads/macos](https://www.python.org/downloads/macos/), **or** install with Homebrew:
   ```bash
   brew install python
   python3 --version
   ```

### Optional Modern Workflow with `uv`

`uv` manages both Python versions and isolated project virtual environments rapidly:

```bash
# Windows PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## 2. Running Individual Chapter Examples

Every chapter has its own `examples/` folder with sequentially numbered scripts (`001_...py`, `002_...py`, `003_...py`). No third-party packages are required.

Run from `093_Python/`:

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 001_Introduction_and_Installation\examples\001_hello_and_environment_info.py
cmd /c py -3.12 004_Core_Data_Structures\examples\003_comprehensions_and_collections.py
cmd /c py -3.12 014_Concurrency_Parallelism_and_Asyncio\examples\002_asyncio_gather_semaphore_and_timeouts.py
cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions\examples\001_capstone_expense_tracker.py
```

### Linux / macOS

```bash
python3 001_Introduction_and_Installation/examples/001_hello_and_environment_info.py
python3 004_Core_Data_Structures/examples/003_comprehensions_and_collections.py
python3 014_Concurrency_Parallelism_and_Asyncio/examples/002_asyncio_gather_semaphore_and_timeouts.py
python3 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py
```

---

## 3. Running the Full Automated Verification Suite

The test suite in `tests/test_python_examples.py` discovers and executes **every** numbered example across all 18 chapters in isolated subprocesses, asserting exit code `0`, non-empty output, and zero unhandled tracebacks.

### Windows (`cmd /c`)

```bat
cmd /c py -3.12 -m unittest discover -s tests -v
```

### Linux / macOS

```bash
python3 -m unittest discover -s tests -v
```

---

## 4. Optional Developer Quality Tools (Separate from Core Examples)

When building real production Python repositories, install static analysis and formatting tools in a dedicated virtual environment:

```bat
cmd /c py -3.12 -m venv .venv
cmd /c .venv\Scripts\activate.bat
cmd /c pip install pytest ruff mypy pyright
```
