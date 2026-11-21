"""What a Python file uses of repo files it loads by path (importlib), as `<file basename>.<attr>`.

A load is a call to spec_from_file_location or SourceFileLoader, or to a function of the same file that calls one
of them. A name bound (at module or function level) to such a helper's result, to module_from_spec(...) or to
.load_module() is a loaded module. Its file is found from the string constants in the call, following names the
file assigns (any scope, all their assignments) and, for a helper, the loads inside it: the longest tracked path
whose parts appear in a row among those strings, either whole (bin/codeteam from "bin", "codeteam") or below the
loading file's folder (HERE / "codeteam" in bin/). Not seen: a path held in an attribute or built from computed
strings, a helper defined in another file, and a module passed on before its attributes are used.
"""
import ast
from collections import defaultdict
from pathlib import PurePosixPath

LOADS = {"spec_from_file_location", "SourceFileLoader"}
MODULES = {"module_from_spec", "load_module"}


def _callee(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call):
        return None
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return node.func.id if isinstance(node.func, ast.Name) else None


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


def _basename(file: str) -> str:
    path = PurePosixPath(file)
    return path.parent.name if path.name == "__init__.py" else path.stem


def path_load_items(rel: str, tree: ast.Module, tracked: set[str]) -> set[tuple[str, str]]:
    """{(loaded file, item)} for the file at repo path rel."""
    values: dict[str, list[ast.AST]] = defaultdict(list)
    helpers = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                _bind(target, node.value, values)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            _bind(node.target, node.value, values)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if any(_callee(inner) in LOADS for inner in ast.walk(node)):
                helpers[node.name] = node
    modules = {}
    for name, bound in values.items():
        for value in bound:
            if _callee(value) in MODULES or _callee(value) in helpers:
                strings: list[str] = []
                _strings(value, values, helpers, set(), strings)
                file = _loaded(rel, strings, tracked)
                if file is not None:
                    modules[name] = file
    return {(modules[node.value.id], f"{_basename(modules[node.value.id])}.{node.attr}")
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules}
