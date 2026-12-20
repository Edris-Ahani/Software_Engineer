# Chapter 005: Strings, Unicode, UTF-8, and Regular Expressions

> **Language:** English | [Persian](005_Strings_Unicode_and_Regex_Persian.md)  
> **Course Navigation:** [Previous: Chapter 004 — Core Data Structures](../004_Core_Data_Structures/004_Core_Data_Structures_English.md) | [Course Index](../README_English.md) | [Next: Chapter 006 — Functions, Scope & Closures](../006_Functions_Scope_and_Closures/006_Functions_Scope_and_Closures_English.md)

---

## 1. Strings Are Immutable Sequences of Unicode Code Points

In Python 3, `str` represents **text** (an immutable sequence of **Unicode code points**), whereas `bytes` represents **raw binary data** (immutable sequence of 8-bit unsigned integers `0..255`). Python 3 strictly forbids implicitly mixing `str` and `bytes`.

### The "Unicode Sandwich" Engineering Principle
Every clean Python system follows three rules at I/O boundaries:
1. **Decode bytes to `str` as early as possible** upon reading from files, HTTP sockets, or subprocesses (`raw.decode("utf-8")`).
2. **Process text strictly as `str`** inside your application business logic.
3. **Encode `str` to `bytes` as late as possible** when writing to disk, network, or wire protocols (`text.encode("utf-8")`).

### UTF-8 and Normalization (`unicodedata`)
- **UTF-8** is a variable-width encoding: ASCII characters take **1 byte**, Latin accented/Persian/Arabic/Greek characters typically take **2 bytes**, CJK/symbols like `€` take **3 bytes**, and emoji like `🚀` take **4 bytes**. Consequently, `len(text)` (code points) often differs from `len(text.encode("utf-8"))` (bytes).
- **Unicode Normalization:** Two visually identical strings—such as precomposed `"caf\u00e9"` (4 code points) and decomposed `"cafe\u0301"` (5 code points: `'e'` + combining accent)—compare **unequal (`!=`)** under raw `==`! Before hashing, indexing, or comparing external text (filenames, user names, search queries), normalize with `unicodedata.normalize("NFC", text)`.

---

## 2. Modern String Formatting: f-Strings

Introduced in Python 3.6 (and further enhanced in 3.8 with `=` and in 3.12 with arbitrary nested quotes/expressions under PEP 701), **f-strings** are both the most readable and the fastest formatting mechanism in Python.

### Format Specification Mini-Language (`{value:spec}`)
- **Alignment & width:** `{name:<14}` (left), `{val:>10}` (right), `{title:^20}` (center), custom fill `{title:*^20}`.
- **Numbers:** `{n:,}` (thousands separator), `{price:.2f}` (fixed 2 decimals), `{ratio:.2%}` (percentage), `{num:08b}` (zero-padded binary), `{num:#x}` (hex with `0x`).
- **Conversions:** `{obj!r}` calls `repr(obj)` (great for logs/debugging), `{obj!s}` calls `str(obj)`.
- **Self-Documenting Debug Syntax (Python 3.8+):** `f"{retry_limit=}"` expands to `"retry_limit=5"`, and can be combined with format specs like `f"{total=:.2f}"`.

> **Security Warning:** Never pass untrusted user-supplied strings as format templates (e.g., `user_template.format(...)`) or construct SQL queries with f-strings (always use parameterized queries!).

---

## 3. Essential String Methods and Performance

Because `str` is **immutable**, concatenating strings in a loop (`result += chunk`) conceptually allocates a new string on every iteration—leading to $O(n^2)$ time complexity whenever references prevent CPython's narrow single-refcount resize optimization (or on non-CPython runtimes like PyPy).

**Best Practices for Text Performance:**
1. **Use `"".join(parts)`:** Allocates the final buffer in a single pass—guaranteed $O(n)$ time and memory.
2. **Use `str.maketrans` + `str.translate`:** Replaces or deletes entire character sets in a single C-level scan, vastly faster than chaining multiple `.replace()` calls.
3. **Use `partition(sep)` for `key=value` splitting:** Always returns a 3-tuple `(head, sep, tail)` cleanly even if `sep` is absent or appears multiple times in `tail`.
4. **Use `removeprefix()` / `removesuffix()` (Python 3.9+):** Unlike `strip()`, which strips **individual characters from a set**, `removeprefix("pre_")` removes an exact literal prefix safely.

---

## 4. Regular Expressions (`re` Module)

Regular expressions let you match, extract, validate, and transform complex text patterns.

### Core `re` Functions
| Function | Behavior | Typical Use |
| :--- | :--- | :--- |
| `re.compile(pattern, flags)` | Pre-compiles a regex object for reuse | Patterns used inside loops or modules |
| `pattern.search(text)` | Finds the **first** match anywhere in `text` | Checking if a pattern occurs anywhere |
| `pattern.match(text)` | Matches **only at the start** of `text` | Lexing / tokenizing from offset 0 |
| `pattern.fullmatch(text)` | Requires the **entire string** to match | Input validation (emails, slugs, IDs) |
| `pattern.findall(text)` | Returns list of all matches (or capture tuples) | Quick extraction of simple tokens |
| `pattern.finditer(text)` | Lazily yields `re.Match` objects | Structured multi-line parsing (preferred) |
| `pattern.sub(repl, text)` | Replaces matches (supports backreferences or callback fn) | Redaction, normalization, rewriting |

### Writing Maintainable Regexes
- **Always use raw strings (`r"..."`):** Prevents Python's string parser from interpreting `\d`, `\s`, or `\b` before the regex engine sees them.
- **Use Named Capture Groups `(?P<name>...)`:** Calling `match.groupdict()` returns a clean dictionary instead of fragile numeric group indices (`match.group(3)`).
- **Use `re.VERBOSE` (`re.X`):** Lets you format complex regexes across multiple lines with indentation and `#` comments.
- **Beware Catastrophic Backtracking (ReDoS):** Nested quantifiers such as `(a+)+$` can hang Python's backtracking regex engine exponentially on adversarial input. Keep quantifiers unambiguous and avoid overlapping nested repetitions.

---

## 5. Runnable Examples

All examples use only the Python standard library and run cleanly on Python 3.10+.

### Example 001: [001_string_formatting_and_unicode.py](examples/001_string_formatting_and_unicode.py)
- **Purpose:** Prints a formatted table using f-string alignment/precision/percentage specifiers, demonstrates `f"{var=}"`, compares Unicode code points vs. UTF-8 byte lengths across 1-to-4-byte characters, and proves why `unicodedata.normalize("NFC", ...)` matters.
- **Input:** None.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/001_string_formatting_and_unicode.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 005_Strings_Unicode_and_Regex/examples/001_string_formatting_and_unicode.py
  ```
- **Expected Output Summary:** Displays an aligned latency table, debug expressions, UTF-8 byte lengths (1, 2, 3, 4 bytes) with hex dumps and code points (`U+0041` through `U+1F680`), and `raw: False` vs. `NFC: True`.
- **Limitations:** Source uses ASCII Unicode escape literals (`\u00e9`, `\U0001f680`) and prints hex/code points so output never fails on legacy non-UTF-8 Windows console code pages.

### Example 002: [002_regex_parsing_and_validation.py](examples/002_regex_parsing_and_validation.py)
- **Purpose:** Compiles verbose and standard regexes to parse structured server logs with named capture groups (`finditer`), validate emails and URL slugs with `fullmatch`, extract hashtags with `findall`, and redact Bearer tokens using `sub` with `\g<prefix>`.
- **Input:** Embedded multi-line `SAMPLE_LOGS` and candidate strings.
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/002_regex_parsing_and_validation.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 005_Strings_Unicode_and_Regex/examples/002_regex_parsing_and_validation.py
  ```
- **Expected Output Summary:** Prints 3 parsed log records, boolean validation verdicts for 4 emails and 4 slugs, extracted hashtag list, and a redacted Authorization header string.
- **Limitations:** Simple regex email validation is suitable for basic format checks, not full RFC 5322 compliance—real systems verify ownership by sending a confirmation email.

### Example 003: [003_text_cleaning_and_performance.py](examples/003_text_cleaning_and_performance.py)
- **Purpose:** Benchmarks repeated `+=` concatenation (when references block CPython's resize shortcut) against `"".join()`, strips punctuation and masks vowels via `str.maketrans`/`str.translate`, parses key-value config text with `partition()`, and builds a `slugify()` pipeline.
- **Input:** None (generates 25,000 chunks and uses embedded sample text).
- **Run Command (Windows, from `093_Python/`):**
  ```powershell
  cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/003_text_cleaning_and_performance.py
  ```
- **Run Command (Linux / macOS, from `093_Python/`):**
  ```bash
  python3 005_Strings_Unicode_and_Regex/examples/003_text_cleaning_and_performance.py
  ```
- **Expected Output Summary:** Shows `''.join(chunks)` completing in a few milliseconds vs. significantly slower repeated `+=`, cleaned/masked strings, parsed lowercase config dict, and two generated URL slugs.
- **Limitations:** Microbenchmark timings depend on CPU speed and background load; focus on relative order-of-magnitude behavior.

---

## 6. Common Mistakes & Pitfalls

1. **Misusing `.lstrip()` / `.rstrip()` to Remove a Prefix or Suffix:**
   - *Mistake:* `"tests_service.py".lstrip("tests_")` strips **any character in the set `{'t','e','s','_'}`**, yielding `"rvice.py"` instead of `"service.py"`!
   - *Fix:* Use `.removeprefix("tests_")` and `.removesuffix(".py")`.
2. **Forgetting Raw Strings (`r"..."`) in Regexes:**
   - *Mistake:* Writing `"\bword\b"` passes ASCII backspace (`\x08`) instead of regex word boundaries `\b`.
   - *Fix:* Always prefix regex literals with `r`: `r"\bword\b"`.
3. **Confusing `re.match()` with `re.search()` or `re.fullmatch()`:**
   - *Mistake:* Using `re.match(r"\d{4}", "2026abc")` returns a match because `match()` only anchors at the start, not the end!
   - *Fix:* Use `re.fullmatch()` for full-string validation.
4. **Using `.lower()` Instead of `.casefold()` for Unicode Case-Insensitive Matching:**
   - *Mistake:* `"Straße".lower() == "strasse"` is `False`.
   - *Fix:* Use `.casefold()` (`"Straße".casefold() == "strasse".casefold()` is `True`).
5. **Omitting `encoding="utf-8"` When Reading/Writing Files:**
   - *Mistake:* Relying on the OS default encoding breaks cross-platform portability (especially on Windows).
   - *Fix:* Always pass `encoding="utf-8"` explicitly.

---

## 7. Mini Practice Exercises

1. **Log Error Aggregator:** Extend Example 002's `LOG_PATTERN` to accept an extra list of log lines, parse them with `finditer`, and compute the average `latency_ms` per service for all requests with `status >= 400`.
2. **PII Redactor:** Write a function `redact_pii(text: str) -> str` using compiled regexes and `re.sub` that masks both email addresses (e.g., `alice@example.com` -> `***@example.com`) and 16-digit card numbers formatted as `XXXX-XXXX-XXXX-1234` (keeping only the last 4 digits).
3. **Safe CSV-Line Normalizer:** Given a multi-line string with inconsistent whitespace, mixed case, and stray punctuation around fields, use `splitlines()`, `str.translate`, and `"".join()` to produce clean normalized lines without using `+=` in a loop.
