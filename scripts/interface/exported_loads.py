"""Every Python file's path-loaded names, its own and those it imports from other files: {file: {name: file}}."""
import ast

from interface.imported_loads import imported_loads
from interface.loaded_modules import loaded_modules
from interface.package_helpers import package_helpers


def exported_loads(trees: dict[str, ast.Module], tracked: set[str]) -> dict[str, dict[str, str]]:
    """Repeats the import pass until nothing changes, so a name re-exported through a package __init__ (or a chain
    of such) still reaches the file that loaded it. Each pass can only add, so it ends. A file's own loads include
    those made through a helper another file of its package defines (package_helpers)."""
    foreign = package_helpers(trees, tracked)
    own = {rel: loaded_modules(rel, tree, tracked, foreign.get(rel)) for rel, tree in trees.items()}
    exported = {rel: dict(names) for rel, names in own.items() if names}
    while True:
        changed = False
        for rel, tree in trees.items():
            names = {**imported_loads(rel, tree, tracked, exported), **own[rel]}
            if names and names != exported.get(rel):
                exported[rel], changed = names, True
        if not changed:
            return exported
