"""Chapter 003 - Example 003: Structural Pattern Matching (`match` / `case`).

Purpose:
    Demonstrate Python 3.10+ structural pattern matching (PEP 634) across
    literals, OR patterns, sequence unpacking (`*rest`), mapping patterns,
    dataclass class patterns, AS bindings, and conditional `if` guards.

Concepts demonstrated:
    - Matching CLI-style command sequences (`["move", x, y]`, `["tag", *tags]`)
    - Matching structured JSON-like dictionaries (mapping patterns)
    - Matching typed `dataclass` events with keyword attributes and `if` guards
    - Combining OR patterns (`"quit" | "exit"`) and `as` captures
    - Catch-all wildcard `_` pattern

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 003_Control_Flow_and_Loops/examples/003_structural_pattern_matching.py
    Linux / macOS (from 093_Python/):
        python3 003_Control_Flow_and_Loops/examples/003_structural_pattern_matching.py
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricEvent:
    """Typed telemetry event for class-pattern matching."""

    name: str
    value: float
    unit: str


def handle_command(tokens: list[str]) -> str:
    """Dispatch a tokenized command using sequence, OR, AS, and star patterns."""
    match tokens:
        case ["quit" | "exit" as cmd]:
            return f"Shutting down on command: {cmd!r}"
        case ["move", ("north" | "south" | "east" | "west") as direction, steps] if steps.isdigit():
            return f"Moving {direction} by {int(steps)} steps"
        case ["tag", target, *tags] if tags:
            return f"Adding tags {tags} to target {target!r}"
        case ["tag", target]:
            return f"No tags provided for {target!r}"
        case _:
            return f"Unrecognized command: {tokens!r}"


def handle_payload(payload: object) -> str:
    """Route heterogeneous API payloads using mapping and class patterns."""
    match payload:
        case {"type": "user_created", "id": int(user_id), "role": "admin" | "owner" as role}:
            return f"Audit log: privileged {role} user #{user_id} created"
        case {"type": "user_created", "id": int(user_id), **extra}:
            return f"Standard user #{user_id} created (extra keys={sorted(extra)})"
        case MetricEvent(name=metric_name, value=val, unit="%") if val >= 90.0:
            return f"CRITICAL ALERT: {metric_name} reached {val:.1f}%"
        case MetricEvent(name=metric_name, value=val, unit=unit):
            return f"Metric recorded: {metric_name}={val} {unit}"
        case _:
            return f"Unhandled payload type: {payload!r}"


def main() -> None:
    """Run sequence, mapping, and dataclass pattern matching examples."""
    print("=== 1. Sequence & OR / AS / Guard Patterns ===")
    commands = [
        ["move", "north", "15"],
        ["move", "north", "-5"],
        ["tag", "release-v2", "stable", "lts"],
        ["tag", "release-v2"],
        ["exit"],
        ["unknown", "arg"],
    ]
    for cmd in commands:
        print(f"  {str(cmd):42s} -> {handle_command(cmd)}")

    print("\n=== 2. Mapping & Dataclass Patterns ===")
    payloads: list[object] = [
        {"type": "user_created", "id": 42, "role": "admin", "region": "eu-west"},
        {"type": "user_created", "id": 99, "plan": "pro", "region": "us-east"},
        MetricEvent(name="cpu_usage", value=94.5, unit="%"),
        MetricEvent(name="latency_p99", value=32.0, unit="ms"),
        ("unexpected", 123),
    ]
    for item in payloads:
        print(f"  -> {handle_payload(item)}")


if __name__ == "__main__":
    main()
