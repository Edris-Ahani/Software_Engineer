"""Chapter 001 - Example 002: CPython AST, Bytecode, and Execution Model.

Purpose:
    Illustrate how CPython transforms human-readable Python source code into
    an Abstract Syntax Tree (AST), compiles the AST into a code object carrying
    bytecode instructions, and executes those instructions inside the Python
    Virtual Machine (PVM).

Concepts demonstrated:
    - Parsing Python source text into an AST with `ast.parse` and `ast.dump`
    - Compiling source code into a `types.CodeType` object with `compile()`
    - Inspecting `co_varnames`, `co_consts`, and `co_names` on a code object
    - Disassembling bytecode instructions with `dis.Bytecode` and `dis.dis`
    - Executing a compiled code object in an isolated namespace with `exec()`

How to run:
    Windows (from 093_Python/):
        cmd /c py -3.12 001_Introduction_and_Installation/examples/002_bytecode_and_execution_model.py
    Linux / macOS (from 093_Python/):
        python3 001_Introduction_and_Installation/examples/002_bytecode_and_execution_model.py
"""

from __future__ import annotations

import ast
import dis
from types import CodeType


SAMPLE_SOURCE = """\
def compute_total(price: float, tax_rate: float = 0.09) -> float:
    subtotal = price * (1.0 + tax_rate)
    return round(subtotal, 2)

result = compute_total(120.0)
"""


def inspect_ast(source: str) -> ast.Module:
    """Parse source code into an AST and display its node hierarchy."""
    tree = ast.parse(source, filename="<sample>", mode="exec")
    print("AST Dump (first 18 lines):")
    dumped_lines = ast.dump(tree, indent=2).splitlines()
    for line in dumped_lines[:18]:
        print(f"  {line}")
    if len(dumped_lines) > 18:
        print(f"  ... ({len(dumped_lines) - 18} more AST lines omitted)")
    return tree


def inspect_code_object(code_obj: CodeType, label: str) -> None:
    """Print key metadata stored inside a compiled CPython code object."""
    print(f"Code Object Metadata [{label}]:")
    print(f"  co_name     : {code_obj.co_name}")
    print(f"  co_argcount : {code_obj.co_argcount}")
    print(f"  co_varnames : {code_obj.co_varnames}")
    print(f"  co_names    : {code_obj.co_names}")
    print(f"  co_consts   : {code_obj.co_consts}")
    print(f"  bytecode len: {len(code_obj.co_code)} bytes")


def inspect_bytecode(code_obj: CodeType, max_instructions: int = 15) -> None:
    """Disassemble bytecode instructions from a code object."""
    print(f"Bytecode Instructions for `{code_obj.co_name}`:")
    instructions = list(dis.get_instructions(code_obj))
    for instr in instructions[:max_instructions]:
        arg_repr = f" ({instr.argrepr})" if instr.argrepr else ""
        print(f"  offset {instr.offset:3d} | {instr.opname:<22s}{arg_repr}")
    if len(instructions) > max_instructions:
        print(f"  ... ({len(instructions) - max_instructions} additional instructions)")


def find_nested_function_code(module_code: CodeType, func_name: str) -> CodeType | None:
    """Locate a compiled function's nested code object inside module constants."""
    for const in module_code.co_consts:
        if isinstance(const, CodeType) and const.co_name == func_name:
            return const
    return None


def main() -> None:
    """Walk through the Source -> AST -> Bytecode -> Execution pipeline."""
    print("=== Stage 1: Source Code ===")
    print(SAMPLE_SOURCE.strip())

    print("\n=== Stage 2: Parsing Source to AST ===")
    tree = inspect_ast(SAMPLE_SOURCE)

    print("\n=== Stage 3: Compiling AST to Bytecode (Code Object) ===")
    module_code = compile(tree, filename="<sample>", mode="exec")
    inspect_code_object(module_code, label="module")

    func_code = find_nested_function_code(module_code, "compute_total")
    if func_code is not None:
        print()
        inspect_code_object(func_code, label="function compute_total")
        print()
        inspect_bytecode(func_code, max_instructions=20)

    print("\n=== Stage 4: Executing Compiled Bytecode in PVM ===")
    namespace: dict[str, object] = {}
    exec(module_code, namespace)
    print(f"  Evaluated result from namespace['result']: {namespace['result']}")


if __name__ == "__main__":
    main()
