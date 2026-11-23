"""mortar_request: whether a folder is one of this lane's Mortar request folders.

Mortar (0.3.0) makes each request folder a git worktree and writes what the folder is to `mortar-folder.json` in that
worktree's own git dir, the one its `.git` file names. A request folder's record has kind "request" and the zone the
request belongs to, which must be this lane. Files only, no git call, so the pretool hook stays quick.
Stdlib only.
"""
import json
from pathlib import Path

from zone_guard.config import LANE

_GITDIR = "gitdir: "


def mortar_request(root: Path) -> bool:
    """True when root's .git is a file naming a git dir whose mortar-folder.json is a request record of this lane;
    False on anything else, a missing, unreadable or malformed file included."""
    try:
        line = (root / ".git").read_text().rstrip("\r\n")
        if not line.startswith(_GITDIR):
            return False
        # git resolves a relative gitdir against the folder holding the .git file; an absolute one stays as it is.
        record = json.loads((root / line[len(_GITDIR):] / "mortar-folder.json").read_text())
    except (OSError, ValueError):   # a .git folder reads as OSError; ValueError: bad JSON or not UTF-8
        return False
    return isinstance(record, dict) and record.get("kind") == "request" and record.get("zone") == LANE
