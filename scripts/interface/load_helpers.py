"""A Python file's path-load helpers: the functions it defines that call spec_from_file_location or SourceFileLoader."""
import ast

from interface.callee import callee

LOADS = {"spec_from_file_location", "SourceFileLoader"}


def load_helpers(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """{function name: its definition} for each function in tree, at any depth, that makes a load."""
    return {node.name: node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(callee(inner) in LOADS for inner in ast.walk(node))}
