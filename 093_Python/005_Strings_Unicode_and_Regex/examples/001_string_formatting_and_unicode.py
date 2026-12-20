"""Chapter 005 - Example 001: String Formatting (f-strings) and Unicode / UTF-8.

Purpose:
    Demonstrate modern Python f-string formatting (alignment, numeric format
    specifiers, thousands separators, percentages, and self-documenting debug
    expressions `f"{var=}"`) alongside Unicode internals (`str` code points vs.
    `bytes` UTF-8 encoding, `unicodedata` normalization).

Concepts demonstrated:
    - f-string mini-language: alignment (`<`, `>`, `^`), width, precision, `,`
    - Debug specifier `f"{expr=}"` (Python 3.8+)
    - Distinction between Unicode `str` (code points) and raw `bytes`
    - UTF-8 variable-length byte representation (1, 2, 3, and 4 bytes per char)
    - Unicode NFC vs. NFD normalization (`unicodedata.normalize`)

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 005_Strings_Unicode_and_Regex/examples/001_string_formatting_and_unicode.py
    Linux / macOS (from 093_Python/):
        python3 005_Strings_Unicode_and_Regex/examples/001_string_formatting_and_unicode.py
"""

from __future__ import annotations

import unicodedata


def demo_fstrings() -> None:
    """Showcase f-string alignment, numeric formatting, and debug syntax."""
    print("=== 1. f-String Formatting & Debug Expressions ===")
    rows = [
        ("auth-api", 12450, 0.9984, 14.327),
        ("billing-api", 3890, 0.9912, 42.815),
        ("search-api", 98120, 0.9997, 8.104),
    ]
    print(f"  {'Service':<14} | {'Requests':>10} | {'Success':>8} | {'Latency (ms)':>12}")
    print(f"  {'-' * 14}-+-{'-' * 10}-+-{'-' * 8}-+-{'-' * 12}")
    for service, reqs, success_rate, latency_ms in rows:
        print(f"  {service:<14} | {reqs:>10,} | {success_rate:>8.2%} | {latency_ms:>12.2f}")

    # Self-documenting debug expressions (`=`)
    retry_limit = 5
    backoff_sec = 1.25
    print(f"\n  Debug output: {retry_limit=}, {backoff_sec=}, {retry_limit * backoff_sec=:.2f}")


def demo_unicode_vs_utf8_bytes() -> None:
    """Compare Unicode code point lengths against UTF-8 encoded byte lengths."""
    print("\n=== 2. Unicode Code Points (`str`) vs. UTF-8 `bytes` ===")
    # Use Unicode escapes so the source file remains pure ASCII while testing 1..4 byte UTF-8
    samples = [
        ("ASCII letter", "A"),
        ("Latin accented", "caf\u00e9"),          # e-acute: U+00E9 (2 bytes in UTF-8)
        ("Greek pi", "\u03c0"),                   # pi: U+03C0 (2 bytes in UTF-8)
        ("Euro sign", "\u20ac"),                  # Euro: U+20AC (3 bytes in UTF-8)
        ("Rocket emoji", "\U0001f680"),           # Rocket: U+1F680 (4 bytes in UTF-8)
    ]

    for label, text in samples:
        encoded = text.encode("utf-8")
        decoded = encoded.decode("utf-8")
        code_points = " ".join(f"U+{ord(ch):04X}" for ch in text)
        print(
            f"  {label:<15s} | chars={len(text)} | utf8_bytes={len(encoded)} | "
            f"hex={encoded.hex(' '):<14s} | {code_points} | roundtrip_ok={decoded == text}"
        )


def demo_unicode_normalization() -> None:
    """Show why visually identical Unicode strings can compare unequal without NFC."""
    print("\n=== 3. Unicode Normalization (NFC vs. NFD) ===")
    composed = "caf\u00e9"       # Single code point U+00E9
    decomposed = "cafe\u0301"    # 'e' (U+0065) + combining acute accent (U+0301)

    print(f"  len(composed)={len(composed)}, len(decomposed)={len(decomposed)}")
    print(f"  composed == decomposed (raw) : {composed == decomposed}")
    nfc_equal = unicodedata.normalize("NFC", composed) == unicodedata.normalize("NFC", decomposed)
    print(f"  NFC normalized equal         : {nfc_equal}")


def main() -> None:
    """Run formatting and Unicode demonstrations."""
    demo_fstrings()
    demo_unicode_vs_utf8_bytes()
    demo_unicode_normalization()


if __name__ == "__main__":
    main()
