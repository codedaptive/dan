"""Whether a Python module still gives a name that another file imports from it.

A name counts when the module binds it anywhere: a def or class, an assignment, loop or with target, or an import
(a package's re-export). A module that can bind names no reader sees (a star import, a module __getattr__, or a
call to exec or globals, as a host that loads its pieces into its own namespace does) gives every name, so only a
name a closed module lost is reported.
"""
import ast

from interface.callee import callee

_OPEN_CALLS = {"exec", "globals"}


def _bound(tree: ast.Module) -> tuple[set[str], bool]:
    names, open_ = set(), False
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            open_ |= node.name == "__getattr__"
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                open_ |= alias.name == "*"
                names.add(alias.asname or alias.name.split(".")[0])
        elif callee(node) in _OPEN_CALLS:
            open_ = True
    return names, open_


def provides(tree: ast.Module, name: str) -> bool:
    """True if the module whose tree this is binds name, or may bind it in a way no reader sees."""
    names, open_ = _bound(tree)
    return open_ or name in names
