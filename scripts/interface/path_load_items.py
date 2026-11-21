"""What a Python file uses of repo files it loads by path (importlib), as `<file basename>.<attr>`.

The loaded names are the file's own loads (loaded_modules) and, given exported, the loaded names it imports from
another file (imported_loads); its own binding wins. Not seen: a module passed on before its attributes are used.
"""
import ast
from pathlib import PurePosixPath

from interface.imported_loads import imported_loads
from interface.loaded_modules import loaded_modules


def _basename(file: str) -> str:
    path = PurePosixPath(file)
    return path.parent.name if path.name == "__init__.py" else path.stem


def path_load_items(rel: str, tree: ast.Module, tracked: set[str],
                    exported: dict[str, dict[str, str]] | None = None) -> set[tuple[str, str]]:
    """{(loaded file, item)} for the file at repo path rel."""
    modules = {**imported_loads(rel, tree, tracked, exported or {}), **loaded_modules(rel, tree, tracked)}
    return {(modules[node.value.id], f"{_basename(modules[node.value.id])}.{node.attr}")
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules}
