"""Whether a Python module still gives a name that another file imports from it.

A name counts when the module's own scope binds it: a def or class, an assignment, loop or with target, or an import
(a package's re-export), also inside a module-level if, try, for, while or with, or in a def's or class's
definition-time expressions (defaults, decorators, bases and keywords, annotations, a lambda's defaults), and a name a
function declares global. A name bound only inside a function or class body does not count. A module that can bind
names no reader sees (a star import, a module-level __getattr__, or a call to exec or globals anywhere in it, as a
host that loads its pieces into its own namespace does) gives every name, so only a name a closed module lost is
reported.
"""
import ast

from interface.callee import callee

_OPEN_CALLS = {"exec", "globals"}
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _definition_parts(scope: ast.AST) -> list[ast.AST]:
    """The parts of a def, class or lambda evaluated where it is defined, in the enclosing scope.

    Annotations count as such: under PEP 563 they are not evaluated, but a binding in one is a syntax error.
    """
    if isinstance(scope, ast.ClassDef):
        return [*scope.decorator_list, *scope.bases, *scope.keywords]
    args = scope.args
    defaults = [*args.defaults, *(default for default in args.kw_defaults if default)]
    if isinstance(scope, ast.Lambda):
        return defaults
    params = [*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg]
    annotations = [param.annotation for param in params if param and param.annotation]
    return [*scope.decorator_list, *defaults, *annotations, *([scope.returns] if scope.returns else [])]


def _module_nodes(node: ast.AST):
    """The nodes of the module's own scope: each def, class and lambda, and its definition-time parts, are yielded;
    only their bodies are skipped."""
    children = _definition_parts(node) if isinstance(node, _SCOPES) else ast.iter_child_nodes(node)
    for child in children:
        yield child
        yield from _module_nodes(child)


def _bound(tree: ast.Module) -> tuple[set[str], bool]:
    names, open_ = set(), False
    for node in _module_nodes(tree):
        if isinstance(node, _SCOPES) and not isinstance(node, ast.Lambda):
            names.add(node.name)
            open_ |= node.name == "__getattr__" and not isinstance(node, ast.ClassDef)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                open_ |= alias.name == "*"
                names.add(alias.asname or alias.name.split(".")[0])
    for node in ast.walk(tree):
        if isinstance(node, ast.Global):
            names.update(node.names)
        elif callee(node) in _OPEN_CALLS:
            open_ = True
    return names, open_


def provides(tree: ast.Module, name: str) -> bool:
    """True if the module whose tree this is binds name, or may bind it in a way no reader sees."""
    names, open_ = _bound(tree)
    return open_ or name in names
