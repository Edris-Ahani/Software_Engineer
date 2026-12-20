"""
Purpose:
    Demonstrate timezone-aware UTC datetime handling, ISO-8601 parsing,
    duration arithmetic, cryptographically secure token generation, and
    password hashing with `hashlib.scrypt` + constant-time verification.

Concepts demonstrated:
    - Always constructing timezone-aware UTC timestamps (`datetime.timezone.utc`)
    - Parsing ISO-8601 strings safely across Python 3.10 and 3.12
    - Converting UTC timestamps to fixed offsets and computing `timedelta` expirations
    - Generating URL-safe tokens using `secrets.token_urlsafe` (never `random`)
    - Deriving salted password hashes via `hashlib.scrypt` and comparing with `hmac.compare_digest`

How to run:
    Windows: cmd /c py -3.12 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py
    Linux/macOS: python3 016_Standard_Library_and_Database_SQLite/examples/001_datetime_timezones_and_secrets.py
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone


def parse_iso_utc(timestamp_text: str) -> datetime:
    """Parse an ISO-8601 timestamp (including trailing 'Z') into a UTC-aware datetime."""
    normalized = timestamp_text.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError("Naive timestamps without timezone offset are rejected")
    return parsed.astimezone(timezone.utc)


def hash_password(password: str) -> str:
    """Hash a password with a random 16-byte salt using hashlib.scrypt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"scrypt${salt_b64}${hash_b64}"


def verify_password(password: str, stored_record: str) -> bool:
    """Verify a password against a stored scrypt record in constant time."""
    scheme, salt_b64, expected_b64 = stored_record.split("$", maxsplit=2)
    if scheme != "scrypt":
        raise ValueError(f"Unsupported password hash scheme: {scheme}")

    salt = base64.b64decode(salt_b64.encode("ascii"))
    expected = base64.b64decode(expected_b64.encode("ascii"))
    candidate = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=len(expected),
    )
    return hmac.compare_digest(candidate, expected)


def main() -> None:
    """Demonstrate aware datetimes, token generation, and scrypt password verification."""
    print("=== 1. Timezone-Aware UTC Datetime & Timedelta ===")
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(minutes=30)
    tehran_tz = timezone(timedelta(hours=3, minutes=30), name="IRST")
    print(f"Current UTC:    {now_utc.isoformat()}")
    print(f"Session expiry: {expires_at.isoformat()}")
    print(f"UTC+03:30 view: {now_utc.astimezone(tehran_tz).isoformat()}")

    print("\n=== 2. ISO-8601 Parsing Across Python 3.10 & 3.12 ===")
    parsed_event = parse_iso_utc("2026-05-15T14:30:00Z")
    print(f"Parsed ISO UTC: {parsed_event.isoformat()} (tz={parsed_event.tzinfo})")
    assert parsed_event.tzinfo == timezone.utc
    assert (expires_at - now_utc) == timedelta(minutes=30)

    print("\n=== 3. Cryptographically Secure Tokens (secrets) ===")
    session_token = secrets.token_urlsafe(32)
    api_key_hex = secrets.token_hex(16)
    print(f"URL-safe token ({len(session_token)} chars): {session_token[:16]}...")
    print(f"Hex API key    ({len(api_key_hex)} chars): {api_key_hex[:16]}...")

    print("\n=== 4. Password Hashing with scrypt + hmac.compare_digest ===")
    stored_hash = hash_password("Correct-Horse-Battery-Staple!")
    ok_check = verify_password("Correct-Horse-Battery-Staple!", stored_hash)
    bad_check = verify_password("wrong-password", stored_hash)
    print(f"Stored format prefix: {stored_hash[:28]}...")
    print(f"Valid password verified:   {ok_check}")
    print(f"Invalid password verified: {bad_check}")
    assert ok_check is True
    assert bad_check is False
    print("\nAll datetime and cryptography assertions passed successfully.")


if __name__ == "__main__":
    main()
