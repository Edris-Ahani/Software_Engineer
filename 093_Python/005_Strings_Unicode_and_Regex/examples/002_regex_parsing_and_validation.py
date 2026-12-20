"""Chapter 005 - Example 002: Regular Expressions (`re`) for Parsing & Validation.

Purpose:
    Demonstrate production-grade regular expressions with `re.compile`,
    raw string literals (`r"..."`), named capture groups (`(?P<name>...)`),
    `finditer` / `findall`, redaction via `re.sub`, structured log parsing,
    and email / URL slug validation.

Concepts demonstrated:
    - Compiling reusable regex patterns with `re.compile` and `re.VERBOSE`
    - Extracting structured fields using named groups (`match.groupdict()`)
    - Parsing multi-line server logs via `pattern.finditer(...)`
    - Sanitizing sensitive tokens with `re.sub` and backreferences
    - Using `re.fullmatch` for strict input validation (emails and URL slugs)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/002_regex_parsing_and_validation.py
    Linux / macOS (from 093_Python/):
        python3 005_Strings_Unicode_and_Regex/examples/002_regex_parsing_and_validation.py
"""

from __future__ import annotations

import re


LOG_PATTERN = re.compile(
    r"""
    ^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\s+
    \[(?P<level>INFO|WARN|ERROR)\]\s+
    service=(?P<service>[a-z0-9_-]+)\s+
    status=(?P<status>\d{3})\s+
    latency_ms=(?P<latency>\d+(?:\.\d+)?)$
    """,
    re.VERBOSE | re.MULTILINE,
)

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TOKEN_PATTERN = re.compile(r"(?P<prefix>Bearer\s+)[A-Za-z0-9._-]{8,}")


SAMPLE_LOGS = """\
2026-12-20T10:15:01Z [INFO] service=auth-api status=200 latency_ms=12.4
2026-12-20T10:15:02Z [WARN] service=billing_v2 status=429 latency_ms=85.0
2026-12-20T10:15:03Z [ERROR] service=search status=503 latency_ms=310.75
"""


def demo_log_parsing() -> None:
    """Parse structured log lines into dictionaries using named capture groups."""
    print("=== 1. Parsing Structured Logs with Named Groups (`finditer`) ===")
    for match in LOG_PATTERN.finditer(SAMPLE_LOGS):
        record = match.groupdict()
        print(
            f"  {record['timestamp']} | {record['level']:<5s} | "
            f"{record['service']:<10s} | HTTP {record['status']} | {record['latency']}ms"
        )


def demo_validation() -> None:
    """Validate emails and URL slugs strictly with `fullmatch`."""
    print("\n=== 2. Email & Slug Validation (`fullmatch`) ===")
    candidate_emails = [
        "engineer@example.com",
        "first.last+tag@sub.domain.org",
        "missing-at-sign.com",
        "bad@domain",
    ]
    for email in candidate_emails:
        valid = EMAIL_PATTERN.fullmatch(email) is not None
        print(f"  email {email:<32s} -> valid={valid}")

    candidate_slugs = [
        "python-regex-guide-2026",
        "UpperCase-Not-Allowed",
        "trailing-hyphen-",
        "clean-slug",
    ]
    for slug in candidate_slugs:
        valid = SLUG_PATTERN.fullmatch(slug) is not None
        print(f"  slug  {slug:<32s} -> valid={valid}")


def demo_findall_and_sub() -> None:
    """Extract tags with `findall` and mask bearer tokens with `sub`."""
    print("\n=== 3. Extraction (`findall`) & Redaction (`sub`) ===")
    text = "Assigned #python, #backend, and #regex_101 to release #v2."
    hashtags = re.findall(r"#([A-Za-z0-9_]+)", text)
    print(f"  Extracted hashtags: {hashtags}")

    header_log = "Request failed with Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.secretPayload"
    redacted = TOKEN_PATTERN.sub(r"\g<prefix>[REDACTED]", header_log)
    print(f"  Original : {header_log}")
    print(f"  Redacted : {redacted}")


def main() -> None:
    """Run all regex parsing, validation, and substitution demonstrations."""
    demo_log_parsing()
    demo_validation()
    demo_findall_and_sub()


if __name__ == "__main__":
    main()
