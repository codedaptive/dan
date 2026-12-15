"""The files a failing test calls into, from a CodeGraph index, asked with ccting (rule 13).

The culprit's call path is the failing test's stack plus its CodeGraph callees where an index exists, else the stack
alone. ccting is found on PATH or in ~/.local/bin; without it no query is made. Only `ccting callees` is run: an index
command would change a shared index from inside a landing. The tree tested is asked first, then the product's repo: a
root that answers "not initialized" (a nonzero exit) is dropped and the next one is asked the same symbol, and the
first root that answers otherwise is used for every later query. ccting answers from the nearest index at or above
the root it is given, names that index's folder as indexState[0]["folder"] and gives each "filePath" in "targets"
and "callees" relative to it (or absolute). A callee carries no line, so it matches an entry at file level. The
query asks for CODEGRAPH_LIMIT callees; an answer codegraph_complete rejects, or any other failure, is not used, that
test is matched on its stack alone, and it is named in the result. A parametrized pytest name loses its trailing
case id (`test_y[1.5]` asks `test_y`); several cases of one function cost one query. Only a symbol that is an
identifier is asked: a vitest name such as `<file> > describe > test` splits to a fragment that is no symbol.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.testsel.graph import CODEGRAPH_LIMIT, codegraph_complete
from dan.zone.storage import is_file


def _not_initialized(done) -> bool:
    """done is ccting's answer that the root it was given has no index."""
    return done is not None and done.returncode != 0 and "not initialized" in (done.stderr or "")


def _paths(done, root: Path) -> tuple[list[str], Path] | None:
    """(the filePath of every target and callee, the folder they are relative to: the index folder the answer names,
    else root); None when the answer is not complete (no process, nonzero exit, bad JSON, or codegraph_complete
    false)."""
    if done is None or done.returncode != 0:
        return None
    try:
        data = json.loads(done.stdout or "")
    except ValueError:
        return None
    if not codegraph_complete(data, "callees"):
        return None
    state = data.get("indexState")
    folder = state[0].get("folder") if isinstance(state, list) and state and isinstance(state[0], dict) else None
    paths = [node["filePath"] for node in data.get("targets", []) + data["callees"] if "filePath" in node]
    return paths, Path(folder) if folder else root


def _in_tree(tree: Path, root: Path, raw: str, ports) -> str | None:
    """raw (relative to root, or absolute) as a path relative to tree when that file exists, else None: a path
    inside tree is made relative to it, any other path inside root keeps its path relative to root."""
    path = ports.files.resolve(root / raw)
    base = ports.files.resolve(tree) if path.is_relative_to(ports.files.resolve(tree)) else ports.files.resolve(root)
    if not path.is_relative_to(base):
        return None
    relative = str(path.relative_to(base))
    return relative if is_file(tree / relative, ports=ports) else None


def _function_name(test: str) -> str:
    """test without "()" and without a trailing bracketed case id: a name ending in "]" is cut from the "[" that opens
    that trailing group, the first "[" after the first "::" (a path may hold "[", a function or class name never does),
    or the first "[" when there is no "::". The id may itself hold "::", "/", "." or "["."""
    name = test.removesuffix("()")
    if not name.endswith("]"):
        return name
    head, sep, tail = name.partition("::")
    return head + sep + tail.split("[", 1)[0] if sep else head.split("[", 1)[0]


def _ask(tool: str, symbol: str, roots: list[Path], run: Callable, chosen: bool):
    """(the root ccting answered for, its answer), or (None, None) when no root is indexed. Until a root has been
    chosen, a root that answers "not initialized" is removed from roots and the next is asked; the first root that
    answers otherwise is chosen, and roots then holds it alone, whatever it answers later."""
    while roots:
        try:
            done = run([tool, "callees", symbol, "-p", str(roots[0]), "-j", "-l", str(CODEGRAPH_LIMIT)])
        except (ProcessError, OSError):
            done = None
        if chosen or not _not_initialized(done):
            del roots[1:]
            return roots[0], done
        roots.pop(0)
    return None, None


def failing_test_callees(tree: Path, tests: list[str], run: Callable, *, find_tool, ports,
                         repo: Path | None = None) -> tuple[list[list], list[str]]:
    """([[relpath, None]] for the files of tree that the failing tests' symbols call, each once; the names of the
    tests whose answer was incomplete, in input order, each once). ([], []) when ccting is not found or neither tree
    nor repo is indexed. A test's symbol is the last part of its name after "::", "/" or "." ("()" and a trailing
    "[case id]" dropped first); only an identifier is asked, each symbol once per call, and a test whose symbol is not
    one gets no query and is not named. Paths resolve against the answer's index folder, else the root asked."""
    tool = find_tool("ccting")[0]
    if tool is None:
        return [], []
    roots = [tree] + ([repo] if repo is not None and ports.files.resolve(repo) != ports.files.resolve(tree) else [])
    frames, incomplete, asked = [], [], {}
    for test in tests:
        symbol = re.split(r"::|/|\.", _function_name(test))[-1]
        if not re.fullmatch(r"[A-Za-z_]\w*", symbol):
            continue
        if symbol not in asked:
            root, done = _ask(tool, symbol, roots, run, bool(asked))
            if root is None:
                return [], []
            asked[symbol] = _paths(done, root)
        if asked[symbol] is None:
            if test not in incomplete:
                incomplete.append(test)
            continue
        paths, base = asked[symbol]
        for relative in (_in_tree(tree, base, raw, ports) for raw in paths):
            if relative is not None and [relative, None] not in frames:
                frames.append([relative, None])
    return frames, incomplete
