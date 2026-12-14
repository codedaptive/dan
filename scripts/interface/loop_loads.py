"""Literal codeteam2 imports made through land's loop_module helper."""
import ast
from collections.abc import Iterator

from interface.callee import callee


def _literal(call: ast.Call) -> str:
    match call:
        case ast.Call(args=[ast.Constant(value=str() as name)], keywords=[]):
            return name
        case ast.Call(args=[], keywords=[ast.keyword(arg="name", value=ast.Constant(value=str() as name))]):
            return name
    raise ValueError(f"line {call.lineno}: loop_module needs a literal module name for interface checks")


def loop_loads(tree: ast.Module) -> Iterator[tuple[str, str | None]]:
    """Yield direct and locally bound module reads, including loads without an attribute."""
    calls = {node: set() for node in ast.walk(tree) if callee(node) == "loop_module"}
    if not calls:
        return
    bound = {}
    for node in ast.walk(tree):
        match node:
            case ast.Assign(targets=[ast.Name(id=key)], value=value) | ast.AnnAssign(target=ast.Name(id=key), value=value):
                if value in calls:
                    bound[key] = value
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            source = bound.get(node.value.id) if isinstance(node.value, ast.Name) else node.value
            if source in calls:
                calls[source].add(node.attr)
    for call, attrs in calls.items():
        name = _literal(call)
        for attr in attrs or {None}:
            yield name, attr
