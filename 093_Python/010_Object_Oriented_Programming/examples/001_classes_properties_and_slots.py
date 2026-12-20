"""Demonstrate classes, @property validation, @classmethod, @staticmethod, and __slots__.

Purpose:
    Show idiomatic Python class design: encapsulating state with `@property`,
    offering alternative constructors with `@classmethod`, grouping pure helpers
    with `@staticmethod`, and reducing per-instance memory with `__slots__`.

Concepts demonstrated:
    - `@property` getter/setter with domain validation
    - `@classmethod` alternative constructors (`from_celsius`, `from_fahrenheit`)
    - `@staticmethod` utility validation helper
    - `__slots__` memory optimization and preventing dynamic attribute typos
    - Protected (`_attr`) vs name-mangled (`__attr`) attribute conventions

How to run:
    Windows: cmd /c py -3.12 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py
    Linux/macOS: python3 010_Object_Oriented_Programming/examples/001_classes_properties_and_slots.py
"""

from __future__ import annotations

import sys


class Temperature:
    """Represent a temperature with validated Kelvin storage using __slots__."""

    __slots__ = ("_kelvin", "__audit_tag")
    ABSOLUTE_ZERO_C = -273.15

    def __init__(self, kelvin: float) -> None:
        self.__audit_tag = "SI-K"
        self.kelvin = kelvin

    @property
    def kelvin(self) -> float:
        """Return temperature in Kelvin."""
        return self._kelvin

    @kelvin.setter
    def kelvin(self, value: float) -> None:
        """Validate that temperature never drops below absolute zero."""
        if value < 0.0:
            raise ValueError(f"Kelvin cannot be negative, got {value}")
        self._kelvin = float(value)

    @property
    def celsius(self) -> float:
        """Return temperature in degrees Celsius."""
        return self._kelvin + self.ABSOLUTE_ZERO_C

    @celsius.setter
    def celsius(self, value: float) -> None:
        self.kelvin = value - self.ABSOLUTE_ZERO_C

    @classmethod
    def from_celsius(cls, celsius: float) -> Temperature:
        """Construct a Temperature instance from degrees Celsius."""
        return cls(celsius - cls.ABSOLUTE_ZERO_C)

    @classmethod
    def from_fahrenheit(cls, fahrenheit: float) -> Temperature:
        """Construct a Temperature instance from degrees Fahrenheit."""
        celsius = (fahrenheit - 32.0) * 5.0 / 9.0
        return cls.from_celsius(celsius)

    @staticmethod
    def is_freezing_celsius(celsius: float) -> bool:
        """Pure helper checking whether a Celsius value is at or below freezing."""
        return celsius <= 0.0

    def audit_tag(self) -> str:
        """Expose the internal name-mangled tag safely."""
        return self.__audit_tag

    def __repr__(self) -> str:
        return f"Temperature(kelvin={self._kelvin:.2f})"


class RegularPoint:
    """Standard class using a per-instance __dict__."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y


class SlottedPoint:
    """Memory-compact class using __slots__ (no per-instance __dict__)."""

    __slots__ = ("x", "y")

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y


def main() -> None:
    """Run demonstrations of properties, classmethods, staticmethods, and slots."""
    print("=== 1. Properties & Alternative Constructors ===")
    boiling = Temperature.from_celsius(100.0)
    body_temp = Temperature.from_fahrenheit(98.6)
    print(f"Boiling   : {boiling} -> {boiling.celsius:.2f} C")
    print(f"Body temp : {body_temp} -> {body_temp.celsius:.2f} C")
    print(f"Is -5 C freezing? {Temperature.is_freezing_celsius(-5.0)}")
    print(f"Audit tag (via method) : {boiling.audit_tag()}")
    print(f"Name-mangled attribute : {boiling._Temperature__audit_tag}")
    print()

    print("=== 2. Property Setter Validation ===")
    try:
        boiling.celsius = -300.0
    except ValueError as exc:
        print(f"Validation blocked invalid assignment: {exc}")
    print()

    print("=== 3. __slots__ Memory & Attribute Protection ===")
    regular = RegularPoint(1.0, 2.0)
    slotted = SlottedPoint(1.0, 2.0)
    regular_size = sys.getsizeof(regular) + sys.getsizeof(regular.__dict__)
    slotted_size = sys.getsizeof(slotted)
    print(f"RegularPoint + __dict__ bytes : {regular_size}")
    print(f"SlottedPoint bytes            : {slotted_size}")

    try:
        slotted.z = 3.0  # type: ignore[attr-defined]
    except AttributeError as exc:
        print(f"SlottedPoint rejected unknown attribute: {exc}")


if __name__ == "__main__":
    main()
