from __future__ import annotations

import ast
from collections.abc import Callable

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs
_WILD = "\0"  # a formatted value's place in a chain's joined text; no path holds a NUL
# Raw walk events by git blob id, kept for the life of the process: a blob's walk depends on its bytes alone.
_WALKS: dict[str, list[tuple[str, str]]] = {}


def raw_test_loads(team: Team, commit: str) -> Callable[[list[str]], dict[str, list[tuple[str, str]]]]:
    """A reader of commit's files' raw load events: given a wave of paths, {path: its events} in the order ast.walk
    meets them. An event is ("module", m) for each import, from-import module and its m.x, and
    importlib.import_module literal; ("chain", text) for a whole `/` chain, its str constants and f-strings joined
    with "/", each formatted value as _WILD; ("file", s) for a str constant ending in .py. Resolving them against a
    file list is the caller's. The blob ids come from one `git ls-tree -r commit`, made here; each wave reads, in
    one `git cat-file --batch`, only the blobs not walked before in this process, and a path with no blob id by
    commit:path, uncached. Best effort: a path git cannot read is left out, a failed ls-tree leaves every path
    without a blob id, a failed read reads none, and a source that does not parse, or whose tree is too deep to
    walk, has no events."""
    blobs = _blob_ids(team, commit)

    def walks(wave: list[str]) -> dict[str, list[tuple[str, str]]]:
        unread = list(dict.fromkeys(blobs[p] for p in wave if p in blobs and blobs[p] not in _WALKS))
        loose = [p for p in wave if p not in blobs]
        sources = _sources(team, [*unread, *(f"{commit}:{p}" for p in loose)])
        _WALKS.update((blob, _events(sources[blob])) for blob in unread if blob in sources)
        return {p: _WALKS[blobs[p]] if p in blobs else _events(sources[f"{commit}:{p}"]) for p in wave
                if blobs.get(p) in _WALKS or f"{commit}:{p}" in sources}
    return walks


def _blob_ids(team: Team, commit: str) -> dict[str, str]:
    """{path: blob id} of commit's tree; empty when git fails. A path git quotes (an unusual character) keeps its
    quotes here, so it matches no file and is read by commit:path."""
    try:
        run = host.subprocess.run(["git", "ls-tree", "-r", commit], cwd=team.repo, capture_output=True, check=False)
    except OSError:
        return {}
    if run.returncode:
        return {}
    ids = {}
    for line in run.stdout.decode("utf-8", "replace").splitlines():
        meta, _, path = line.partition("\t")
        fields = meta.split()
        if len(fields) == 3 and fields[1] == "blob":
            ids[path] = fields[2]
    return ids


def _sources(team: Team, objects: list[str]) -> dict[str, str]:
    """objects' sources (a blob id or commit:path each), by object; one git cannot read is left out, and a failed
    run reads none."""
    if not objects:
        return {}
    try:
        run = host.subprocess.run(["git", "cat-file", "--batch"], cwd=team.repo, capture_output=True, check=False,
                                  input="".join(f"{o}\n" for o in objects).encode())
    except OSError:
        return {}
    if run.returncode:
        return {}
    out, pos, sources = run.stdout, 0, {}
    for obj in objects:
        end = out.find(b"\n", pos)
        if end < 0:
            break
        header, pos = out[pos:end].split(), end + 1
        if len(header) == 3 and header[1] == b"blob":
            size = int(header[2])
            sources[obj] = out[pos:pos + size].decode("utf-8", "replace")
            pos += size + 1
    return sources


def _events(source: str) -> list[tuple[str, str]]:
    try:
        return _walk(ast.parse(source))
    except (SyntaxError, ValueError, RecursionError):
        return []


def _walk(tree: ast.AST) -> list[tuple[str, str]]:
    # A chain's inner `/` nodes are its own left operands: only the whole chain names a path. ast.walk meets a node
    # before its operands, so a chain's inner nodes are known by the time the walk reaches them.
    inner, events = set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            events += [("module", alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            events.append(("module", node.module))
            events += [("module", f"{node.module}.{alias.name}") for alias in node.names]
        elif _is_import_module(node):
            events.append(("module", node.args[0].value))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            inner.add(id(node.left))
            events += [] if id(node) in inner else [("chain", _chain_text(node))]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            events.append(("file", node.value))
    return events


def _is_import_module(node: ast.AST) -> bool:
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "import_module"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "importlib" and len(node.args) == 1
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str))


def _chain_text(node: ast.BinOp) -> str:
    return "/".join(p.value if isinstance(p, ast.Constant) else
                    "".join(v.value if isinstance(v, ast.Constant) else _WILD for v in p.values)
                    for p in _chain(node) if isinstance(p, ast.JoinedStr)
                    or isinstance(p, ast.Constant) and isinstance(p.value, str))


def _chain(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return [*_chain(node.left), node.right]
    return [node]
