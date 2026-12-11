from __future__ import annotations

import re

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_output: object


# One symbol line of `codegraph node --file F --symbols-only`: "- `alpha` (function) (x) -> int — :4".
_SYMBOL = re.compile(r"^- `(?P<name>[^`]+)` \((?P<kind>[^)]+)\).* — :(?P<line>\d+)$")
_NOT_INDEXED = "No indexed file matches"
# codegraph 1.6.3-sm.18 lists at most 200 symbol rows, then this line when there are more (the output cap below can
# cut it away); no CLI option widens the list.
_MORE = re.compile(r"^- … \+(?P<more>\d+) more$")
# The whole line truncateOutput appends when it cuts node's text at its 15000-character cap.
_CUT = "... (output truncated)"


def _file_block(worktree: str, path: str, run: _Runner) -> tuple[list[str], list[str]]:
    """(lines, names) from F's `codegraph node`: one "  symbol" line per name, in node's order, each to be followed
    by that symbol's callers and impact; or, with no names, the one note line that ends F's block."""
    out = _output(["codegraph", "node", "-p", worktree, "--file", path, "--symbols-only"], run)
    if out.startswith(_NOT_INDEXED):
        return ["  (not in the index)"], []
    rows = out.splitlines()
    symbols = [m for m in map(_SYMBOL.match, rows) if m]
    more = next(filter(None, map(_MORE.match, rows)), None)
    if more or _CUT in rows:
        raise _Unusable(f"incomplete: codegraph node cut the symbol list of {path} short ({len(symbols)} shown, "
                        + (f"+{more['more']} more)" if more else "output truncated)"))
    if not symbols:
        return ["  (no symbols)"], []
    return [f"  symbol {m['name']} {m['kind']} :{m['line']}" for m in symbols], [m["name"] for m in symbols]
