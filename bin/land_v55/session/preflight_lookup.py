from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it

import json
import re
from typing import Callable

_Runner = Callable[[list[str]], tuple[int, str, str]]

# One symbol line of `codegraph node --file F --symbols-only`: "- `alpha` (function) (x) -> int — :4".
_SYMBOL = re.compile(r"^- `(?P<name>[^`]+)` \((?P<kind>[^)]+)\).* — :(?P<line>\d+)$")
_NOT_INDEXED = "No indexed file matches"


class _Unusable(Exception):
    """The index cannot answer; the message is the reason printed after "index unusable at W: "."""


def preflight_lookup(worktree: str, files: list[str], run: _Runner) -> tuple[int, str]:
    """Symbols, callers, impact and covering tests of a planned file set, from the codegraph CLI.

    `files` are relative to `worktree`; `run(argv)` returns (returncode, stdout, stderr). Only read commands run,
    each naming `worktree` (`-p W`; `status` takes it as its argument), in this order: `codegraph status --json W`; per file
    `codegraph node -p W --file F --symbols-only`; per symbol `codegraph callers -p W -j -f F S`, then
    `codegraph impact -p W -j -f F S`; once at the end `codegraph affected -p W -j F...`.

    Returns (exit code, text). Exit 0, the output:

        preflight-lookup: W
        == F                              one block per planned file, in the order given
          symbol NAME KIND :LINE          one per symbol the file defines, then its callers and impact:
            caller NAME PATH:LINE
            (no callers)                  when it has none
            (callers truncated at N)      when codegraph listed only the first N
            impact NAME PATH:LINE         symbols a change to it reaches, leaving out an entry with the
                                          symbol's own name, path and line (same name elsewhere is shown)
            (no impact)                   when it reaches none
          (no symbols)                    the file is indexed and defines no symbol
          (not in the index)              codegraph does not index the file; no symbol queries run for it
        == tests
          test PATH                       one per test file `codegraph affected` names for the whole set
          (no tests found by codegraph affected)

    Exit 2: no files given; the text is "preflight-lookup: no files given" and no command runs.
    Exit 3: the index is unusable (no index, files pending, a rebuild running, another tree's index, an index
    state other than complete, or a command that exits non-zero or gives no JSON). No partial result is shown;
    the text is exactly two lines:

        preflight-lookup: index unusable at W: REASON
        fallback: rg -nw <symbol> in W for each symbol the planned files define; no codegraph result is shown
    """
    if not files:
        return 2, "preflight-lookup: no files given\n"
    try:
        _check_status(worktree, run)
        lines = [f"preflight-lookup: {worktree}"]
        for path in files:
            lines += _file_block(worktree, path, run)
        lines += _tests_block(worktree, files, run)
    except _Unusable as reason:
        return 3, (f"preflight-lookup: index unusable at {worktree}: {reason}\n"
                   f"fallback: rg -nw <symbol> in {worktree} for each symbol the planned files define; "
                   "no codegraph result is shown\n")
    return 0, "".join(f"{line}\n" for line in lines)


def _output(argv: list[str], run: _Runner) -> str:
    rc, out, err = run(argv)
    if rc != 0:
        first = err.splitlines()[0] if err else ""
        raise _Unusable(f"codegraph {argv[1]} exited {rc}: {first}")
    return out


def _json(argv: list[str], run: _Runner) -> dict:
    out = _output(argv, run)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        raise _Unusable(f"codegraph {argv[1]} gave no JSON") from None


def _check_status(worktree: str, run: _Runner) -> None:
    status = _json(["codegraph", "status", "--json", worktree], run)
    pending = status.get("pendingChanges") or {}
    added, modified, removed = (pending.get(k, 0) for k in ("added", "modified", "removed"))
    state = (status.get("index") or {}).get("state")
    if not status.get("initialized"):
        raise _Unusable("no index")
    if added + modified + removed:
        raise _Unusable(f"not fresh: {added + modified + removed} files pending "
                        f"(added {added}, modified {modified}, removed {removed})")
    if status.get("rebuildInProgress"):
        raise _Unusable("a rebuild is running")
    if status.get("worktreeMismatch"):
        raise _Unusable(f"index belongs to another tree: {status['worktreeMismatch']}")
    if state != "complete":
        raise _Unusable(f"index state {state}")


def _file_block(worktree: str, path: str, run: _Runner) -> list[str]:
    out = _output(["codegraph", "node", "-p", worktree, "--file", path, "--symbols-only"], run)
    if out.startswith(_NOT_INDEXED):
        return [f"== {path}", "  (not in the index)"]
    symbols = [m for m in map(_SYMBOL.match, out.splitlines()) if m]
    if not symbols:
        return [f"== {path}", "  (no symbols)"]
    lines = [f"== {path}"]
    for m in symbols:
        lines.append(f"  symbol {m['name']} {m['kind']} :{m['line']}")
        lines += _callers(worktree, path, m["name"], run)
        lines += _impact(worktree, path, m["name"], run)
    return lines


def _callers(worktree: str, path: str, name: str, run: _Runner) -> list[str]:
    found = _json(["codegraph", "callers", "-p", worktree, "-j", "-f", path, name], run)
    lines = [f"    caller {c['name']} {c['filePath']}:{c['startLine']}" for c in found.get("callers", [])]
    if found.get("truncated"):
        lines.append(f"    (callers truncated at {found.get('limit')})")
    return lines or ["    (no callers)"]


def _impact(worktree: str, path: str, name: str, run: _Runner) -> list[str]:
    found = _json(["codegraph", "impact", "-p", worktree, "-j", "-f", path, name], run)
    # Affected entries carry no id, so the target itself is recognised by name, file and line.
    targets = {(t["name"], t["filePath"], t["startLine"]) for t in found.get("targets", [])}
    lines = [f"    impact {a['name']} {a['filePath']}:{a['startLine']}"
             for a in found.get("affected", []) if (a["name"], a["filePath"], a["startLine"]) not in targets]
    return lines or ["    (no impact)"]


def _tests_block(worktree: str, files: list[str], run: _Runner) -> list[str]:
    found = _json(["codegraph", "affected", "-p", worktree, "-j", *files], run)
    return ["== tests", *([f"  test {p}" for p in found.get("affectedTests", [])]
                          or ["  (no tests found by codegraph affected)"])]
