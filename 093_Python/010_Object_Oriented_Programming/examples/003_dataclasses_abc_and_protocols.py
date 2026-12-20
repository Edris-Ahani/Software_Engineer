"""Demonstrate dataclasses, ABCs, typing.Protocol duck typing, and Enums.

Purpose:
    Show modern Python OOP building blocks: immutable slotted dataclasses with
    `default_factory`, nominal interfaces via `abc.ABC`, structural interfaces
    via `typing.Protocol`, and domain constants with `Enum`/`IntEnum`.

Concepts demonstrated:
    - `@dataclass(frozen=True, slots=True)` and `field(default_factory=...)`
    - `Enum` and `IntEnum` for type-safe states and priority levels
    - Abstract Base Classes (`abc.ABC` + `@abstractmethod`)
    - Structural subtyping (duck typing) with `typing.Protocol`

How to run:
    Windows: cmd /c py -3.12 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py
    Linux/macOS: python3 010_Object_Oriented_Programming/examples/003_dataclasses_abc_and_protocols.py
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import FrozenInstanceError, dataclass, field
from enum import Enum, IntEnum
from typing import Protocol, runtime_checkable


class Priority(IntEnum):
    """Numeric priority levels supporting natural integer comparison."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3


class JobStatus(Enum):
    """Distinct lifecycle states for a background job."""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class JobSpec:
    """Immutable, memory-efficient job specification."""

    job_id: str
    priority: Priority = Priority.MEDIUM
    tags: tuple[str, ...] = field(default_factory=tuple)
    status: JobStatus = JobStatus.PENDING


class Notifier(ABC):
    """Nominal abstract base class requiring explicit inheritance."""

    @abstractmethod
    def send(self, message: str) -> str:
        """Deliver a notification and return a delivery receipt."""


class EmailNotifier(Notifier):
    """Concrete Notifier subclass."""

    def __init__(self, recipient: str) -> None:
        self.recipient = recipient

    def send(self, message: str) -> str:
        return f"EMAIL to {self.recipient}: {message}"


@runtime_checkable
class SupportsSend(Protocol):
    """Structural protocol satisfied by any object with a matching send() method."""

    def send(self, message: str) -> str:
        ...


class ConsoleAlert:
    """Does NOT inherit from Notifier, yet satisfies SupportsSend structurally."""

    def send(self, message: str) -> str:
        return f"CONSOLE: {message}"


def dispatch_alert(channel: SupportsSend, job: JobSpec) -> str:
    """Accept any channel matching SupportsSend regardless of inheritance."""
    return channel.send(f"Job {job.job_id} [{job.priority.name}] -> {job.status.value}")


def main() -> None:
    """Run dataclasses, Enum, ABC, and Protocol demonstrations."""
    print("=== 1. Frozen Slotted Dataclass & Enums ===")
    job_a = JobSpec(job_id="J-100", priority=Priority.HIGH, tags=("billing", "urgent"))
    job_b = JobSpec(job_id="J-101", priority=Priority.LOW)
    print(f"job_a                 : {job_a}")
    print(f"job_a.priority > low? : {job_a.priority > job_b.priority}")

    try:
        job_a.job_id = "J-999"  # type: ignore[misc]
    except FrozenInstanceError as exc:
        print(f"Frozen dataclass prevented mutation: {exc}")
    print()

    print("=== 2. ABC (Nominal) vs Protocol (Structural) ===")
    email = EmailNotifier("ops@example.com")
    console = ConsoleAlert()

    print(f"isinstance(email, Notifier)       : {isinstance(email, Notifier)}")
    print(f"isinstance(console, Notifier)     : {isinstance(console, Notifier)}")
    print(f"isinstance(console, SupportsSend) : {isinstance(console, SupportsSend)}")
    print()

    print("=== 3. Dispatching via Structural Protocol ===")
    print(" ", dispatch_alert(email, job_a))
    print(" ", dispatch_alert(console, job_b))


if __name__ == "__main__":
    main()
