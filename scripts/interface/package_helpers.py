"""Path-load helpers a file can call without importing them: those defined in other files of its outermost package.

The pattern, as bin/land_v55/core does when the land lane splits it (not files in this tree): the split execs every
file under that folder into one namespace, so in the example core/queue/queue.py calls zone_tool() from
core/shared/zone_tool.py with no import line. A package here is a folder with a tracked
__init__.py; the outermost one is the highest such folder above the file with no gap.
"""
import ast
from collections import defaultdict
from pathlib import PurePosixPath

from interface.load_helpers import load_helpers


def _outermost(rel: str, tracked: set[str]) -> str | None:
    top = None
    for folder in PurePosixPath(rel).parents:
        if folder == PurePosixPath(".") or f"{folder}/__init__.py" not in tracked:
            break
        top = str(folder)
    return top


def package_helpers(trees: dict[str, ast.Module], tracked: set[str]) -> dict[str, dict[str, ast.AST]]:
    """{file: {helper name: definition}} for the helpers other files of the same outermost package define."""
    packages = {rel: _outermost(rel, tracked) for rel in trees}
    by_package: dict[str, dict[str, dict[str, ast.AST]]] = defaultdict(dict)
    for rel, tree in trees.items():
        if packages[rel] is not None and (helpers := load_helpers(tree)):
            by_package[packages[rel]][rel] = helpers
    found = {}
    for rel, package in packages.items():
        foreign = {name: node for other, helpers in by_package.get(package, {}).items() if other != rel
                   for name, node in helpers.items()}
        if foreign:
            found[rel] = foreign
    return found
