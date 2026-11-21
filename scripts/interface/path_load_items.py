"""What a Python file uses of repo files it loads by path (importlib), as `<file basename>.<attr>`.

The loaded names are the file's entry in exported_loads: its own loads (loaded_modules, through its package's
helpers too) and the loaded names it imports from another file (imported_loads). Not seen: a module passed on
before its attributes are used.
"""
import ast
from pathlib import PurePosixPath


def _basename(file: str) -> str:
    path = PurePosixPath(file)
    return path.parent.name if path.name == "__init__.py" else path.stem


def path_load_items(tree: ast.Module, modules: dict[str, str]) -> set[tuple[str, str]]:
    """{(loaded file, item)} for the file whose tree this is; modules: {name: loaded file} it binds."""
    return {(modules[node.value.id], f"{_basename(modules[node.value.id])}.{node.attr}")
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules}
