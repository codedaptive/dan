"""The name a call calls."""
import ast


def callee(node: ast.AST) -> str | None:
    """The called name of a call (`f(...)` or `x.f(...)`), else None."""
    if not isinstance(node, ast.Call):
        return None
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return node.func.id if isinstance(node.func, ast.Name) else None
