"""wuji_folder: what kind of this lane's Wuji folder a folder is, read from its Wuji record.

Wuji makes each folder it hands out (a request, a zone, an attempt) a git worktree and writes what the folder is to
`wuji-folder.json` in that worktree's own git dir, the one its `.git` file names: the kind, and the zone the folder
belongs to, which must be this lane. Files only, no git call, so the hooks stay quick.
Stdlib only.
"""
import json
from pathlib import Path

from zone_guard.config import LANE

_GITDIR = "gitdir: "
_KINDS = ("request", "zone", "attempt")


def wuji_folder(root: Path) -> str | None:
    """The kind ("request", "zone" or "attempt") of root's Wuji record when root's .git is a file naming a git dir
    whose wuji-folder.json is a record of this lane; None on anything else, a missing, unreadable or malformed file
    included."""
    try:
        line = (root / ".git").read_text().rstrip("\r\n")
        if not line.startswith(_GITDIR):
            return None
        # git resolves a relative gitdir against the folder holding the .git file; an absolute one stays as it is.
        record = json.loads((root / line[len(_GITDIR):] / "wuji-folder.json").read_text())
    except (OSError, ValueError):   # a .git folder reads as OSError; ValueError: bad JSON or not UTF-8
        return None
    if not isinstance(record, dict) or record.get("zone") != LANE or record.get("kind") not in _KINDS:
        return None
    return record["kind"]
