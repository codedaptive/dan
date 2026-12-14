from __future__ import annotations

import json
from pathlib import Path


def _kept(line: str, keep_after: float, tickets: frozenset[str]) -> bool:
    try:
        entry = json.loads(line)
        stamp = entry.get("time")
    except (ValueError, AttributeError):
        return False
    if isinstance(ticket := entry.get("ticket"), str) and ticket in tickets:
        return True
    return isinstance(stamp, (int, float)) and not isinstance(stamp, bool) and stamp >= keep_after


def trim_hold_log(files, path: Path, keep_after: float, tickets: frozenset[str]) -> None:
    """Rewrite the hold log at path keeping, in order, only the lines whose JSON "ticket" is one of tickets or whose
    "time" is at least keep_after. Any other line is dropped, including one that is not a JSON object or has no
    numeric time: it cannot be shown to be within retention. A missing file is left missing. Atomic publication lets readers
    see only the previous log or its complete replacement."""
    try:
        lines = files.read_text(path).splitlines(keepends=True)
    except OSError as error:
        if error.errno != 2:
            raise
        return
    kept = "".join(line if line.endswith("\n") else line + "\n"
                   for line in lines if _kept(line, keep_after, tickets))
    files.write_atomic(path, kept, mode=0o600)
