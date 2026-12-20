"""Implement a custom RingBuffer sequence container using Python's Sequence protocol.

Purpose:
    Demonstrate how implementing `__len__`, `__getitem__` (supporting negative
    indices and slices), `__contains__`, `__iter__`, and `__reversed__` makes
    a custom data structure behave like a native Python sequence.

Concepts demonstrated:
    - Fixed-capacity ring buffer preserving insertion order of recent items
    - Supporting integer indexing (including negative indices) and slicing
    - Supporting `len()`, `in`, `for x in buf`, `reversed(buf)`, and `bool(buf)`

How to run:
    Windows: cmd /c py -3.12 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py
    Linux/macOS: python3 011_Python_Data_Model_and_Dunder_Methods/examples/002_custom_sequence_container.py
"""

from __future__ import annotations

from collections import deque
from typing import Generic, Iterator, TypeVar, overload

T = TypeVar("T")


class RingBuffer(Generic[T]):
    """Fixed-capacity sequence container retaining the most recent N items."""

    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError(f"capacity must be positive, got {capacity}")
        self._capacity = capacity
        self._items: deque[T] = deque(maxlen=capacity)

    @property
    def capacity(self) -> int:
        return self._capacity

    def append(self, item: T) -> None:
        """Append an item, automatically evicting the oldest if at capacity."""
        self._items.append(item)

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator[T]:
        return iter(self._items)

    def __reversed__(self) -> Iterator[T]:
        return reversed(self._items)

    def __contains__(self, value: object) -> bool:
        return value in self._items

    @overload
    def __getitem__(self, index: int) -> T:
        ...

    @overload
    def __getitem__(self, index: slice) -> list[T]:
        ...

    def __getitem__(self, index: int | slice) -> T | list[T]:
        if isinstance(index, slice):
            return list(self._items)[index]
        return self._items[index]

    def __repr__(self) -> str:
        return f"RingBuffer(capacity={self._capacity}, items={list(self._items)!r})"


def main() -> None:
    """Exercise all container protocol operations on RingBuffer."""
    buffer: RingBuffer[str] = RingBuffer(capacity=4)
    print(f"Initially empty? bool(buffer)={bool(buffer)}, len={len(buffer)}")

    for event in ["e1", "e2", "e3", "e4", "e5", "e6"]:
        buffer.append(event)

    print(f"After 6 appends (cap=4) : {buffer}")
    print(f"len(buffer)             : {len(buffer)}")
    print(f"buffer[0] (oldest kept) : {buffer[0]!r}")
    print(f"buffer[-1] (newest)     : {buffer[-1]!r}")
    print(f"buffer[1:3] (slice)     : {buffer[1:3]}")
    print(f"'e4' in buffer          : {'e4' in buffer}")
    print(f"'e1' in buffer (evicted): {'e1' in buffer}")
    print(f"Forward iteration       : {[item for item in buffer]}")
    print(f"Reversed iteration      : {list(reversed(buffer))}")


if __name__ == "__main__":
    main()
