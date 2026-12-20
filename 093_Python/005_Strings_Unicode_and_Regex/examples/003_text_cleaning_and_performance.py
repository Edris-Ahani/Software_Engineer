"""Chapter 005 - Example 003: Text Cleaning, `str.translate`, and Join Performance.

Purpose:
    Compare string concatenation performance (`"".join(parts)` vs. repeated `+=`
    inside a loop), demonstrate fast C-level character cleaning with
    `str.maketrans` / `str.translate`, and normalize messy structured text lines.

Concepts demonstrated:
    - Benchmarking `"".join(...)` against repeated string concatenation (`+=`)
    - Fast punctuation stripping and character mapping with `str.maketrans`
    - Normalizing whitespace and splitting `key=value` records with `partition()`
    - Generating clean URL slugs from arbitrary titles

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/003_text_cleaning_and_performance.py
    Linux / macOS (from 093_Python/):
        python3 005_Strings_Unicode_and_Regex/examples/003_text_cleaning_and_performance.py
"""

from __future__ import annotations

import re
import string
import time


PUNCTUATION_REMOVER = str.maketrans("", "", string.punctuation)
VOWEL_MASKER = str.maketrans("aeiouAEIOU", "**********")
WHITESPACE_RUN = re.compile(r"\s+")


def benchmark_join_vs_plus(chunk_count: int = 25_000) -> None:
    """Measure building a large string using `+=` vs. `''.join()`."""
    print(f"=== 1. Performance: `+=` vs. `''.join()` ({chunk_count:,} chunks) ===")
    chunks = [f"item-{i};" for i in range(chunk_count)]

    # Note: Even though CPython has an optimization for simple unaliased `+=`,
    # keeping a reference or crossing boundaries defeats it; `''.join()` is
    # always O(n) and guaranteed optimal across all Python runtimes.
    start_plus = time.perf_counter()
    built_plus = ""
    snapshots: list[str] = []
    for idx, chunk in enumerate(chunks):
        built_plus += chunk
        if idx % 500 == 0:
            # Holding an extra reference disables CPython's in-place resize shortcut
            snapshots.append(built_plus)
    elapsed_plus_ms = (time.perf_counter() - start_plus) * 1000.0

    start_join = time.perf_counter()
    built_join = "".join(chunks)
    elapsed_join_ms = (time.perf_counter() - start_join) * 1000.0

    assert built_plus == built_join
    print(f"  Repeated `+=` (with alias refs) : {elapsed_plus_ms:8.2f} ms (snapshots={len(snapshots)})")
    print(f"  `''.join(chunks)`               : {elapsed_join_ms:8.2f} ms")
    print(f"  Output length verified          : {len(built_join):,} chars")


def demo_translate_and_normalization() -> None:
    """Clean punctuation and normalize messy records using `translate` & `partition`."""
    print("\n=== 2. `str.maketrans` / `str.translate` ===")
    noisy = "Hello, World!!! Python's `str.translate` is: fast, clean & simple."
    cleaned = noisy.translate(PUNCTUATION_REMOVER)
    masked = "Secret Password".translate(VOWEL_MASKER)
    print(f"  Original : {noisy}")
    print(f"  Cleaned  : {cleaned}")
    print(f"  Masked   : {masked}")

    print("\n=== 3. Normalizing Structured Key-Value Text ===")
    raw_config = """
      # Server configuration
      HOST =  api.internal.local
      PORT = 8443
      TIMEOUT = 30  # seconds
      MALFORMED_LINE_WITHOUT_EQUALS
    """
    parsed: dict[str, str] = {}
    for raw_line in raw_config.splitlines():
        # Strip inline comments and surrounding whitespace
        line = raw_line.split("#", maxsplit=1)[0].strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        parsed[key.strip().lower()] = WHITESPACE_RUN.sub(" ", value.strip())
    print(f"  Parsed config dict: {parsed}")


def slugify(title: str) -> str:
    """Convert an arbitrary ASCII title into a clean URL-safe slug."""
    lowered = title.strip().lower().translate(PUNCTUATION_REMOVER)
    return WHITESPACE_RUN.sub("-", lowered).strip("-")


def demo_slugify() -> None:
    """Convert sample article titles into normalized URL slugs."""
    print("\n=== 4. Practical Title-to-Slug Pipeline ===")
    titles = [
        "  Python 3.12: Strings, Unicode & Regex!  ",
        "Clean   Architecture   in   Production",
    ]
    for title in titles:
        print(f"  {title!r} -> {slugify(title)!r}")


def main() -> None:
    """Execute text performance and cleaning demonstrations."""
    benchmark_join_vs_plus()
    demo_translate_and_normalization()
    demo_slugify()


if __name__ == "__main__":
    main()
