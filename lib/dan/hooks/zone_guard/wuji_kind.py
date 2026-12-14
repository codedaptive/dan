"""wuji_kind: what a folder's Wuji record says it is, for any zone.

Wuji makes each folder it hands out (a request, a zone, an attempt) a git worktree and writes what the folder is to
`wuji-folder.json` in that worktree's own git dir, the one its `.git` file names: the kind, and the zone the folder
belongs to. A relative gitdir is read against the folder holding the .git file, as git reads it. Files only, no git
call, so the hooks stay quick. Stdlib only.
"""
import json
from pathlib import Path

_GITDIR = "gitdir: "
_KINDS = ("request", "zone", "attempt")


def wuji_kind(ctx, root: Path) -> tuple[str, object] | None:
    """(kind, zone) from root's Wuji record, kind being "request", "zone" or "attempt", when root's .git is a file
    naming a git dir whose wuji-folder.json is such a record; None on anything else, a .git folder and a missing,
    unreadable, non-UTF-8 or malformed file included."""
    try:
        line = ctx.ports.files.read_text(root / '.git').rstrip("\r\n")
        if not line.startswith(_GITDIR):
            return None
        record = json.loads(ctx.ports.files.read_text(root / line[len(_GITDIR):] / 'wuji-folder.json'))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or record.get("kind") not in _KINDS:
        return None
    return record["kind"], record.get("zone")
