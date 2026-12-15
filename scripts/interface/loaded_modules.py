"""The names a Python file binds to repo files it loads by path (importlib): {name: loaded file}.

A load is a call to spec_from_file_location or SourceFileLoader, or to a function of the same file that calls one
of them. A name bound (at module or function level) to such a helper's result, to module_from_spec(...) or to
.load_module() is a loaded module. Its file is found from the string constants in the call, following names the
file assigns (any scope, all their assignments) and, for a helper, the loads inside it: the longest tracked path
whose parts appear in a row among those strings, either whole (bin/codeteam from "bin", "codeteam") or below the
loading file's folder (HERE / "codeteam" in bin/). Not seen: a path held in an attribute or built from computed
strings. A helper defined in another file of the same outermost package (foreign, from package_helpers) counts
too; its file is also looked for below each folder above the loading file, since the namespace it runs in may be
an entry's further up (bin/codeteam-land's HERE for bin/land_v55/core/). imported_loads follows a loaded name another
file imports.
"""
import ast
from collections import defaultdict
from pathlib import PurePosixPath

from interface.callee import callee as _callee
from interface.load_helpers import LOADS, load_helpers

MODULES = {"module_from_spec", "load_module"}


def _bind(target: ast.AST, value: ast.AST, values: dict) -> None:
    if isinstance(target, ast.Name):
        values[target.id].append(value)
    elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts):
        for one, other in zip(target.elts, value.elts):
            _bind(one, other, values)


def _strings(node: ast.AST, values: dict, helpers: dict, seen: set, out: list) -> None:
    """Append node's string constants, in source order, split at "/", following names and helpers."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        out.extend(part for part in node.value.split("/") if part)
    elif isinstance(node, ast.Name) and node.id not in seen:
        seen.add(node.id)
        for value in values.get(node.id, []):
            _strings(value, values, helpers, seen, out)
    if _callee(node) in helpers and _callee(node) not in seen:
        seen.add(_callee(node))
        for inner in ast.walk(helpers[_callee(node)]):
            if _callee(inner) in LOADS:
                _strings(inner, values, helpers, seen, out)
    for child in ast.iter_child_nodes(node):
        _strings(child, values, helpers, seen, out)


def _in_row(strings: list[str], parts: list[str]) -> bool:
    return bool(parts) and any(strings[i:i + len(parts)] == parts for i in range(len(strings) - len(parts) + 1))


def _loaded(rel: str, strings: list[str], tracked: set[str]) -> str | None:
    folder = list(PurePosixPath(rel).parent.parts)
    names = set(strings)
    hits = []
    for file in tracked:
        parts = file.split("/")
        if parts[-1] not in names:
            continue
        below = parts[len(folder):] if parts[:len(folder)] == folder else []
        if (len(parts) > 1 and _in_row(strings, parts)) or _in_row(strings, below):
            hits.append((-len(parts), file))
    return min(hits)[1] if hits else None


def _foreign_loaded(rel: str, strings: list[str], tracked: set[str]) -> str | None:
    for folder in PurePosixPath(rel).parents:
        if (file := _loaded(f"{folder}/x" if str(folder) != "." else "x", strings, tracked)) is not None:
            return file
    return None


def loaded_modules(rel: str, tree: ast.Module, tracked: set[str],
                   foreign: dict[str, ast.AST] | None = None) -> dict[str, str]:
    """{name: loaded file} for the file at repo path rel; foreign: helpers other files define for it."""
    values: dict[str, list[ast.AST]] = defaultdict(list)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                _bind(target, node.value, values)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            _bind(node.target, node.value, values)
    own = load_helpers(tree)
    helpers = {**{name: node for name, node in (foreign or {}).items() if name not in values}, **own}
    modules = {}
    for name, bound in values.items():
        for value in bound:
            # Planning gets the remaining land executable through RuntimePorts.
            if (rel.startswith("lib/dan/runtime/") and _callee(value) == "land_module"
                    and "bin/codeteam-land" in tracked):
                modules[name] = "bin/codeteam-land"
            elif _callee(value) in MODULES or _callee(value) in helpers:
                strings: list[str] = []
                _strings(value, values, helpers, set(), strings)
                outside = _callee(value) in helpers and _callee(value) not in own
                file = (_foreign_loaded if outside else _loaded)(rel, strings, tracked)
                if file is not None:
                    modules[name] = file
    return modules
