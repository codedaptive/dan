"""A local function that makes one subparser per call, as bin/codeteam's and codeteam2's main define `p(name)`."""
import ast
from typing import NamedTuple


class _Shape(NamedTuple):
    receiver: str           # the subparsers object it calls add_parser on, a name of the enclosing scope
    verb_at: int            # which positional argument of a call is the verb
    arguments: list[str]    # the add_argument names it gives every verb


def _first_name(call: ast.Call) -> str | None:
    words = [arg.value for arg in call.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
    return next((word for word in words if word.startswith("--")), words[0] if words else None)


def parser_helper(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> _Shape | None:
    """The helper's shape when fn binds a name to `<receiver>.add_parser(<one of its parameters>)` and returns
    that name, else None."""
    params = [arg.arg for arg in fn.args.args]
    returned = {node.value.id for node in ast.walk(fn) if isinstance(node, ast.Return) and isinstance(node.value, ast.Name)}
    for node in ast.walk(fn):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            continue
        call, bound = node.value, node.targets[0].id
        if (bound in returned and isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr == "add_parser" and isinstance(call.func.value, ast.Name) and call.args
                and isinstance(call.args[0], ast.Name) and call.args[0].id in params):
            arguments = [_first_name(inner) for inner in ast.walk(fn)
                         if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute)
                         and inner.func.attr == "add_argument" and isinstance(inner.func.value, ast.Name)
                         and inner.func.value.id == bound]
            return _Shape(call.func.value.id, params.index(call.args[0].id), [a for a in arguments if a])
    return None
