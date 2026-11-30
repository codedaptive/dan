# Past 150 lines: loaded_test_files and the import, chain and name rules it follows are read as one pass.
from __future__ import annotations

import ast
import re
import sys
from collections.abc import Callable
from pathlib import PurePosixPath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs
_WILD = "\0"  # a formatted value's place in a chain's joined text; no path holds a NUL


def loaded_test_files(team: Team, commit: str, paths: list[str], files: list[str]) -> list[str]:
    """The repo-local .py files that the test files under paths load, transitively, in first-found order, without
    those paths already cover: a test in a sparse folder that imports or runs a file outside it (a tests/integration
    helper put on sys.path, a script run by path) fails there unless the folder holds that file too. files is the
    whole file list of commit's tree. The seeds are its .py files that paths cover and that have a "tests" path part.
    A load is an absolute `import m` or `from m import x` (m.py or m/__init__.py in the importing file's folder, else
    at the repo root, else the one file in files ending in /m.py; a dotted m as its path; a standard-library name
    loads nothing), each m.x of a `from m import x` found the same way (`from share import m` loads share/m.py), an
    importlib.import_module of a literal (as `import m`), a string constant ending in .py, or the string constants
    of a `/` chain joined with "/"
    (Path(__file__).parents[3] / "tests" / "x.py"): that path when files has it, else the one file ending in /<it>;
    a chain with an f-string (_here / f"m_{x}.py") is a pattern: it loads all the files it matches under the reading
    file's folder, else at the repo root, else those ending in /<it>, and none when its last component has no
    literal text besides the extension (_chain_files).
    Each file found is read and followed in turn. Sources are read only for the files followed, one
    `git cat-file --batch` per round in team.repo through the real subprocess module. Best effort: an empty commit,
    a failed read or a file that does not parse loads nothing; nothing here raises."""
    covered = _covered_by(paths)
    seeds = [f for f in files if f.endswith(".py") and "tests" in f.split("/") and covered(f)]
    if not commit or not seeds:
        return []
    known, names = set(files), {}
    for f in files:
        names.setdefault(f.rsplit("/", 1)[-1], []).append(f)
    found, wave = dict.fromkeys(seeds), seeds
    while wave:
        new = dict.fromkeys(f for path, source in _sources(team, commit, wave).items()
                            for f in _loads(path, source, known, names) if f not in found)
        found.update(new)
        wave = list(new)
    return [f for f in found if not covered(f)]


def _covered_by(paths: list[str]) -> Callable[[str], bool]:
    # "." or "" covers all; any other p covers itself, without a trailing "/", and the paths under it.
    if any(p in (".", "") for p in paths):
        return lambda path: True
    tops = {p.rstrip("/") for p in paths}
    return lambda path: path in tops or any(path[:i] in tops for i, ch in enumerate(path) if ch == "/")


def _sources(team: Team, commit: str, wave: list[str]) -> dict[str, str]:
    """wave's sources at commit, by path; a path git cannot read is left out, and a failed run reads none."""
    try:
        run = host.subprocess.run(["git", "cat-file", "--batch"], cwd=team.repo, capture_output=True, check=False,
                                  input="".join(f"{commit}:{path}\n" for path in wave).encode())
    except OSError:
        return {}
    if run.returncode:
        return {}
    out, pos, sources = run.stdout, 0, {}
    for path in wave:
        end = out.find(b"\n", pos)
        if end < 0:
            break
        header, pos = out[pos:end].split(), end + 1
        if len(header) == 3 and header[1] == b"blob":
            size = int(header[2])
            sources[path] = out[pos:pos + size].decode("utf-8", "replace")
            pos += size + 1
    return sources


def _loads(path: str, source: str, known: set[str], names: dict[str, list[str]]) -> list[str]:
    """The files of known that path's source loads, in the order ast.walk meets them; a source that does not parse,
    or whose tree is too deep to walk (_chain recurses down each `/` chain), loads nothing."""
    try:
        return _walk(path, ast.parse(source), known, names)
    except (SyntaxError, ValueError, RecursionError):
        return []


def _walk(path: str, tree: ast.AST, known: set[str], names: dict[str, list[str]]) -> list[str]:
    # A chain's inner `/` nodes are its own left operands: only the whole chain names a path. ast.walk meets a node
    # before its operands, so a chain's inner nodes are known by the time the walk reaches them.
    inner, loads = set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            loads += [_module(path, alias.name, known, names) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            loads.append(_module(path, node.module, known, names))
            loads += [_module(path, f"{node.module}.{alias.name}", known, names) for alias in node.names]
        elif _is_import_module(node):
            loads.append(_module(path, node.args[0].value, known, names))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            inner.add(id(node.left))
            loads += [] if id(node) in inner else _chain_files(path, node, known, names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            loads.append(_file(node.value, known, names))
    return [f for f in loads if f]


def _is_import_module(node: ast.AST) -> bool:
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "import_module"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "importlib" and len(node.args) == 1
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str))


def _chain_files(path: str, node: ast.BinOp, known: set[str], names: dict[str, list[str]]) -> list[str | None]:
    """The files a `/` chain names. Its str constants and f-strings are joined with "/", each formatted value as a
    _WILD that stands for any text inside one path component. A plain path is one file, as _file finds it. A pattern
    loads all its matches under path's folder, else at the repo root, else those ending in /<pattern>; none when its
    last component has no literal text besides the extension, so f"{x}.py" never pulls in a whole folder."""
    text = "/".join(p.value if isinstance(p, ast.Constant) else
                    "".join(v.value if isinstance(v, ast.Constant) else _WILD for v in p.values)
                    for p in _chain(node) if isinstance(p, ast.JoinedStr)
                    or isinstance(p, ast.Constant) and isinstance(p.value, str))
    if _WILD not in text:
        return [_file(text, known, names) if text else None]
    if not text.rsplit("/", 1)[-1].replace(_WILD, "").rsplit(".", 1)[0]:
        return []
    rx, folder = _wild_rx(text), str(PurePosixPath(path).parent)
    tries = ("" if folder == "." else re.escape(folder + "/")) + rx, rx, ".*/" + rx
    # Every try ends in the last component's pattern, which spans no "/": only files of a matching name can match.
    last = re.compile(_wild_rx(text.rsplit("/", 1)[-1]))
    candidates = {f for name, fs in names.items() if last.fullmatch(name) for f in fs}
    return next((m for t in tries if (m := sorted(f for f in candidates if re.fullmatch(t, f)))), [])


def _wild_rx(text: str) -> str:
    return "[^/]*".join(re.escape(piece) for piece in text.split(_WILD))


def _chain(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return [*_chain(node.left), node.right]
    return [node]


def _module(importer: str, module: str, known: set[str], names: dict[str, list[str]]) -> str | None:
    if module.split(".")[0] in sys.stdlib_module_names:
        return None
    rel = module.replace(".", "/")
    # The importer's folder first (a test's sibling helper), then the repo root (a package run from the root).
    folders = (PurePosixPath(importer).parent, PurePosixPath("."))
    local = next((str(f / c) for f in folders for c in (f"{rel}.py", f"{rel}/__init__.py") if str(f / c) in known),
                 None)
    return local or _ending(f"{rel}.py", names)


def _file(name: str, known: set[str], names: dict[str, list[str]]) -> str | None:
    return name if name in known else _ending(name, names)


def _ending(name: str, names: dict[str, list[str]]) -> str | None:
    """The one file ending in /<name>, or None when none or several do."""
    matches = [f for f in names.get(name.rsplit("/", 1)[-1], []) if f.endswith("/" + name)]
    return matches[0] if len(matches) == 1 else None
