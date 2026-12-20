"""Chapter 006 - Example 001: Parameter Kinds and the Mutable Default Trap.

Purpose:
    Demonstrate all five Python parameter kinds (positional-only `/`,
    positional-or-keyword, `*args`, keyword-only `*`, and `**kwargs`)
    alongside Python's most infamous function bug—mutable default arguments—
    and its clean `None` sentinel fix.

Concepts demonstrated:
    - Positional-only parameters (`/`, PEP 570, Python 3.8+)
    - Keyword-only parameters (`*`) enforcing clear call sites for flags
    - Variable positional (`*args`) and keyword (`**kwargs`) forwarding
    - Why default values are evaluated ONCE at `def` time (`__defaults__`)
    - Fixing mutable default arguments cleanly with `None` sentinel

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 006_Functions_Scope_and_Closures/examples/001_parameter_kinds_and_mutable_default_trap.py
    Linux / macOS (from 093_Python/):
        python3 006_Functions_Scope_and_Closures/examples/001_parameter_kinds_and_mutable_default_trap.py
"""

from __future__ import annotations


def build_request(
    method: str,
    url: str,
    /,
    timeout: float = 5.0,
    *headers: str,
    retries: int = 3,
    verify_tls: bool = True,
    **query_params: object,
) -> dict[str, object]:
    """Combine all five Python parameter kinds in a single clear API."""
    return {
        "method": method.upper(),
        "url": url,
        "timeout": timeout,
        "headers": list(headers),
        "retries": retries,
        "verify_tls": verify_tls,
        "query_params": query_params,
    }


def append_tag_buggy(tag: str, tags: list[str] = []) -> list[str]:  # noqa: B006
    """ANTI-PATTERN: Default list is created ONCE at function definition time."""
    tags.append(tag)
    return tags


def append_tag_safe(tag: str, tags: list[str] | None = None) -> list[str]:
    """IDIOMATIC FIX: Use `None` sentinel and allocate a fresh list per call."""
    resolved = [] if tags is None else list(tags)
    resolved.append(tag)
    return resolved


def demo_parameter_kinds() -> None:
    """Call `build_request` showing valid invocations and enforced constraints."""
    print("=== 1. Five Parameter Kinds (`/`, standard, `*args`, `*`, `**kwargs`) ===")
    req = build_request(
        "get",
        "https://api.example.com/orders",
        2.5,
        "Accept: application/json",
        "X-Trace-Id: abc123",
        retries=5,
        verify_tls=True,
        page=2,
        limit=50,
    )
    for key, val in req.items():
        print(f"  {key:<13s}: {val}")

    # Passing positional-only `method` by keyword raises TypeError
    try:
        build_request(method="get", url="https://api.example.com")  # type: ignore[misc]
    except TypeError as exc:
        print(f"  Positional-only check caught TypeError: {exc}")


def demo_mutable_default_trap() -> None:
    """Contrast buggy shared mutable default with the safe `None` sentinel fix."""
    print("\n=== 2. Mutable Default Argument Trap vs. Safe `None` Sentinel ===")
    buggy_first = append_tag_buggy("python")
    buggy_second = append_tag_buggy("backend")
    print(f"  Buggy call 1 result : {buggy_first}")
    print(f"  Buggy call 2 result : {buggy_second} (SHARED! same_id={buggy_first is buggy_second})")
    print(f"  __defaults__ state  : {append_tag_buggy.__defaults__}")

    safe_first = append_tag_safe("python")
    safe_second = append_tag_safe("backend")
    print(f"  Safe call 1 result  : {safe_first}")
    print(f"  Safe call 2 result  : {safe_second} (ISOLATED! same_id={safe_first is safe_second})")


def main() -> None:
    """Run all parameter-kind and mutable-default demonstrations."""
    demo_parameter_kinds()
    demo_mutable_default_trap()


if __name__ == "__main__":
    main()
