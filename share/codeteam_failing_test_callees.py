"""The files a failing test calls into, from a CodeGraph index (rule 13; D554, creator #4663).

Bob, via the creator: the culprit's call path is the stack "plus CodeGraph callees" of the failing test, where the
product's repo has a CodeGraph index, "with no index, the stack alone". The tree tested is queried when it has its own
index, else the product's repo when it has one; the batch's tree is a checkout of the repo, so a path relative to the
repo's root names the same file in the tree when the tree has it. Only `codegraph callees` is run: an index command
(or `--fresh`, which syncs) would change a shared index from inside a landing. Its `-j` output is one object whose
"targets" (the symbol's definitions) and "callees" lists hold objects with a "filePath", relative to the indexed root
or absolute (codegraph's CLI, `callees --json`). A callee carries no line, so it matches an entry at file level. The
object also carries "total", "limit" and "truncated", and a "definitions" list whose every entry carries its own
"callees", "total", "limit" and "truncated". An answer is complete when the top level and every definition have
"truncated" false, an integer "total" and a "callees" list at least that long; an incomplete answer is not used, that
test is matched on its stack alone, and it is named in the result.
"""

import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

CALLEES_TIMEOUT_S = 60      # one query on a built index answers in seconds; a hung server must not hold the lock
CALLEES_LIMIT = 10000       # codeteam-jj's bound, far above any real function's callee count, so the answer is whole


def _run(cmd: list[str]) -> str | None:
    """cmd's stdout, or None when it fails, times out or cannot start."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=CALLEES_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def _whole(node) -> bool:
    """node lists all its callees: "truncated" exactly False, "total" an int (not a bool), "callees" a list at
    least that long."""
    return (isinstance(node, dict) and node.get("truncated") is False and type(node.get("total")) is int
            and isinstance(node.get("callees"), list) and len(node["callees"]) >= node["total"])


def _paths(output: str | None) -> list[str] | None:
    """The filePath of every target and callee in codegraph's JSON output; None when the answer is not complete (no
    output, bad JSON, or the top level or a definition not whole)."""
    try:
        data = json.loads(output or "")
    except ValueError:
        return None
    if not (_whole(data) and isinstance(data.get("definitions"), list) and all(map(_whole, data["definitions"]))):
        return None
    return [node["filePath"] for node in data.get("targets", []) + data["callees"] if "filePath" in node]


def _in_tree(tree: Path, root: Path, raw: str) -> str | None:
    """raw (relative to the queried root, or absolute) as a path relative to tree when that file exists, else None:
    a path inside tree is made relative to it, any other path inside root keeps its path relative to root."""
    path = (root / raw).resolve()
    base = tree.resolve() if path.is_relative_to(tree.resolve()) else root.resolve()
    if not path.is_relative_to(base):
        return None
    relative = str(path.relative_to(base))
    return relative if (tree / relative).is_file() else None


def _index_root(tree: Path, repo: Path | None) -> Path | None:
    """tree when it has a .codegraph index, else repo when it has one, else None."""
    return next((root for root in (tree, repo) if root is not None and (root / ".codegraph").is_dir()), None)


def failing_test_callees(tree: Path, tests: list[str], run: Callable[[list[str]], str | None] | None = None,
                         repo: Path | None = None) -> tuple[list[list], list[str]]:
    """([[relpath, None]] for the files of tree that the failing tests' symbols call, each once, from tree's index or
    else repo's; the names of the tests whose answer was incomplete, in input order, each once); ([], []) when neither
    has an index. A test's symbol is the last part of its name after "::", "/" or "." ("()" dropped)."""
    root = _index_root(tree, repo)
    if root is None:
        return [], []
    run = run or _run
    frames, incomplete = [], []
    for test in tests:
        symbol = re.split(r"::|/|\.", test.removesuffix("()"))[-1]
        paths = _paths(run(["codegraph", "callees", symbol, "-p", str(root), "-j", "-l", str(CALLEES_LIMIT)]))
        if paths is None and test not in incomplete:
            incomplete.append(test)
        for raw in paths or []:
            relative = _in_tree(tree, root, raw)
            if relative is not None and [relative, None] not in frames:
                frames.append([relative, None])
    return frames, incomplete
