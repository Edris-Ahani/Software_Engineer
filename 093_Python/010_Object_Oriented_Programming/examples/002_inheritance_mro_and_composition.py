"""Demonstrate diamond inheritance, C3 MRO, cooperative super(), and composition.

Purpose:
    Explain how Python resolves multiple inheritance via the C3 linearization
    algorithm (MRO), how cooperative `super()` ensures each base class runs
    exactly once, and why composition is often cleaner than deep inheritance.

Concepts demonstrated:
    - Diamond inheritance hierarchy and `.mro()` inspection
    - Cooperative `super()` calls across sibling mixins
    - Refactoring rigid inheritance into modular composition (Strategy pattern)

How to run:
    Windows: cmd /c py -3.12 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py
    Linux/macOS: python3 010_Object_Oriented_Programming/examples/002_inheritance_mro_and_composition.py
"""

from __future__ import annotations

from typing import Callable


class BaseHandler:
    """Root of a cooperative diamond hierarchy."""

    def handle(self, payload: str, trace: list[str]) -> str:
        trace.append("BaseHandler")
        return payload


class StripMixin(BaseHandler):
    """Mixin stripping outer whitespace before delegating to super()."""

    def handle(self, payload: str, trace: list[str]) -> str:
        trace.append("StripMixin")
        return super().handle(payload.strip(), trace)


class UppercaseMixin(BaseHandler):
    """Mixin uppercasing text before delegating to super()."""

    def handle(self, payload: str, trace: list[str]) -> str:
        trace.append("UppercaseMixin")
        return super().handle(payload.upper(), trace)


class CombinedHandler(StripMixin, UppercaseMixin):
    """Diamond child combining both mixins cooperatively."""

    def handle(self, payload: str, trace: list[str]) -> str:
        trace.append("CombinedHandler")
        return super().handle(payload, trace)


class TextPipeline:
    """Composition-based alternative: assemble behavior from small callables."""

    def __init__(self, steps: list[Callable[[str], str]]) -> None:
        self._steps = list(steps)

    def run(self, text: str) -> str:
        result = text
        for step in self._steps:
            result = step(result)
        return result


def main() -> None:
    """Compare cooperative diamond inheritance with composition."""
    print("=== 1. Diamond Inheritance & C3 MRO ===")
    mro_names = [cls.__name__ for cls in CombinedHandler.mro()]
    print("MRO:", " -> ".join(mro_names))

    handler = CombinedHandler()
    trace: list[str] = []
    output = handler.handle("  hello mro  ", trace)
    print(f"Execution trace : {trace}")
    print(f"Output          : {output!r}")
    print("Notice: BaseHandler executed exactly once despite two inheritance paths.")
    print()

    print("=== 2. Composition Alternative (TextPipeline) ===")
    pipeline = TextPipeline(
        steps=[
            str.strip,
            str.upper,
            lambda s: f"[PROCESSED] {s}",
        ]
    )
    composed_output = pipeline.run("  hello composition  ")
    print(f"Pipeline output : {composed_output!r}")
    print("Advantage: Steps can be reordered, added, or tested independently at runtime.")


if __name__ == "__main__":
    main()
