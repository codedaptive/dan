from __future__ import annotations

import json
import os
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


def trim_hold_log(path: Path, keep_after: float, tickets: frozenset[str]) -> None:
    """Rewrite the hold log at path keeping, in order, only the lines whose JSON "ticket" is one of tickets or whose
    "time" is at least keep_after. Any other line is dropped, including one that is not a JSON object or has no
    numeric time: it cannot be shown to be within retention. A missing file is left missing. The rewrite goes to a
    temp file beside path, then os.replace, so a reader sees the old file or the new one, never a partial one."""
    try:
        lines = path.read_text().splitlines(keepends=True)
    except FileNotFoundError:
        return
    temp = path.with_name(path.name + ".trim")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as out:
        out.writelines(line if line.endswith("\n") else line + "\n" for line in lines if _kept(line, keep_after, tickets))
    os.replace(temp, path)
