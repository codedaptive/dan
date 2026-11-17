"""The files a failing test calls into, from the tree's CodeGraph index (rule 13; D554, creator #4663).

Bob, via the creator: the culprit's call path is the stack "plus CodeGraph callees" of the failing test, where the
product's repo has a CodeGraph index, "with no index, the stack alone". Only `codegraph callees` is run: an index
command (or `--fresh`, which syncs) would change a shared index from inside a landing. A callee carries no line, so
it matches an entry at file level.
"""

import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

CALLEES_TIMEOUT_S = 60      # one query on a built index answers in seconds; a hung server must not hold the lock


def _run(cmd: list[str]) -> str | None:
    """cmd's stdout, or None when it fails, times out or cannot start."""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=CALLEES_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def _paths(output: str | None) -> list[str]:
    """The filePath of every target and callee in codegraph's JSON output; [] for none or bad JSON."""
    try:
        data = json.loads(output or "")
    except ValueError:
        return []
    return [node["filePath"] for node in data.get("targets", []) + data.get("callees", []) if "filePath" in node]


def failing_test_callees(tree: Path, tests: list[str],
                         run: Callable[[list[str]], str | None] | None = None) -> list[list]:
    """[[relpath, None]] for the files inside tree that the failing tests' symbols call, each once; [] when tree
    has no .codegraph index. A test's symbol is the last part of its name after "::", "/" or "." ("()" dropped)."""
    if not (tree / ".codegraph").is_dir():
        return []
    run = run or _run
    root = tree.resolve()
    frames = []
    for test in tests:
        symbol = re.split(r"::|/|\.", test.removesuffix("()"))[-1]
        for raw in _paths(run(["codegraph", "callees", symbol, "-p", str(tree), "-j", "-l", "200"])):
            path = (tree / raw).resolve()
            if path.is_relative_to(root) and [str(path.relative_to(root)), None] not in frames:
                frames.append([str(path.relative_to(root)), None])
    return frames
