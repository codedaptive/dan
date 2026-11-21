"""A Python file's path-load helpers: the functions it defines that call spec_from_file_location or SourceFileLoader."""
import ast

LOADS = {"spec_from_file_location", "SourceFileLoader"}


def callee(node: ast.AST) -> str | None:
    """The called name of a call (`f(...)` or `x.f(...)`), else None."""
    if not isinstance(node, ast.Call):
        return None
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return node.func.id if isinstance(node.func, ast.Name) else None


def load_helpers(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """{function name: its definition} for each function in tree, at any depth, that makes a load."""
    return {node.name: node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(callee(inner) in LOADS for inner in ast.walk(node))}
