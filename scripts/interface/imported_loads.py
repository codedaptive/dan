"""The loaded modules a Python file imports by name from another repo file: `from .load_v1 import v1`.

A split moves `v1 = load_v1()` into a module of its own and every user imports v1 from it; this maps such an
imported name to the file the other module loaded, so its attributes still count against that file.
"""
import ast

from interface.module_file import module_file
from interface.package_start import package_start


def imported_loads(rel: str, tree: ast.Module, tracked: set[str],
                   exported: dict[str, dict[str, str]]) -> dict[str, str]:
    """{local name: loaded file} for each `from M import name` whose M is a tracked file that binds name to a
    path-loaded file (exported: {file: {name: loaded file}})."""
    found = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        parts = node.module.split(".") if node.module else []
        start = package_start(rel, node.level) if node.level else None
        if start is None and not parts:
            continue
        hit = module_file(parts, tracked, start)
        if hit is None or hit[1] != len(parts):
            continue
        names = exported.get(hit[0], {})
        for alias in node.names:
            if alias.name in names:
                found[alias.asname or alias.name] = names[alias.name]
    return found
