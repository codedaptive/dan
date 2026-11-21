from __future__ import annotations

import re

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_output: object
_json: object


# One symbol line of `codegraph node --file F --symbols-only`: "- `alpha` (function) (x) -> int — :4".
_SYMBOL = re.compile(r"^- `(?P<name>[^`]+)` \((?P<kind>[^)]+)\).* — :(?P<line>\d+)$")
_NOT_INDEXED = "No indexed file matches"
# codegraph 1.6.2-sm.15 lists at most 200 symbol rows, then this line when there are more (the output cap below can
# cut it away); no CLI option widens the list.
_MORE = re.compile(r"^- … \+(?P<more>\d+) more$")
# The whole line truncateOutput appends when it cuts node's text at its 15000-character cap.
_CUT = "... (output truncated)"


def _file_block(worktree: str, path: str, run: _Runner) -> list[str]:
    out = _output(["codegraph", "node", "-p", worktree, "--file", path, "--symbols-only"], run)
    if out.startswith(_NOT_INDEXED):
        return [f"== {path}", "  (not in the index)"]
    rows = out.splitlines()
    symbols = [m for m in map(_SYMBOL.match, rows) if m]
    more = next(filter(None, map(_MORE.match, rows)), None)
    if more or _CUT in rows:
        raise _Unusable(f"incomplete: codegraph node cut the symbol list of {path} short ({len(symbols)} shown, "
                        + (f"+{more['more']} more)" if more else "output truncated)"))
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
    if found.get("truncated"):
        raise _Unusable(f"incomplete: codegraph impact cut the impact of {name} in {path} short (truncated: true)")
    # Affected entries carry no id, so the target itself is recognised by name, file and line.
    targets = {(t["name"], t["filePath"], t["startLine"]) for t in found.get("targets", [])}
    lines = [f"    impact {a['name']} {a['filePath']}:{a['startLine']}"
             for a in found.get("affected", []) if (a["name"], a["filePath"], a["startLine"]) not in targets]
    return lines or ["    (no impact)"]
