"""Repo imports via `from M import a`, `import M` with each `M.attr` used, and land's `loop_module("M").a`.

Items are named by the imported file's module_name, so an absolute and a relative import of one name agree. Not
seen: names reached through a from-imported module (`from codeteam2 import store` then `store.x` gives only
codeteam2.store), getattr and importlib.import_module with computed names, and modules put on sys.path from
folders other than share/, v2/ (codeteam2) and bin/ (land_v55).
"""
import ast

from interface.loop_loads import loop_loads
from interface.module_file import module_file
from interface.module_name import module_name
from interface.package_start import package_start


def _found(hit: tuple[str, int] | None, parts: list[str], bare: bool) -> tuple[str, str] | None:
    """(file, item) for a resolved import; bare: whether naming the module itself (no attribute) counts."""
    if hit is None:
        return None
    file, used = hit
    if used == len(parts):
        return (file, module_name(file)) if bare else None
    return file, f"{module_name(file)}.{parts[used]}"


def _chain(node: ast.Attribute) -> tuple[str | None, list[str]]:
    attrs = []
    while isinstance(node, ast.Attribute):
        attrs.append(node.attr)
        node = node.value
    return (node.id if isinstance(node, ast.Name) else None), attrs[::-1]


def import_items(rel: str, tree: ast.Module, tracked: set[str]) -> set[tuple[str, str]]:
    """{(imported file, item)} for the file at repo path rel."""
    found, bound = set(), {}
    if rel.startswith("bin/land_v55/"):
        for name, attr in loop_loads(tree):
            parts = ["codeteam2", *name.split(".")]
            hit = module_file(parts, tracked)
            if hit and hit[1] == len(parts):
                found.add(_found(hit, [*parts, attr] if attr else parts, True))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            base = node.module.split(".") if node.module else []
            start = package_start(rel, node.level) if node.level else None
            for alias in node.names:
                parts = [*base, alias.name]
                if alias.name != "*" and (start is not None or base):
                    found.add(_found(module_file(parts, tracked, start), parts, True))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                # `import a.b` binds a; `import a.b as c` binds c to a.b.
                parts = alias.name.split(".")
                bound[alias.asname or parts[0]] = parts if alias.asname else parts[:1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            head, attrs = _chain(node)
            if head in bound:
                parts = [*bound[head], *attrs]
                found.add(_found(module_file(parts, tracked), parts, False))
    found.discard(None)
    return found
