"""wuji_kind: what a folder's Wuji record says it is, for any zone.

Wuji makes each folder it hands out (a request, a zone, an attempt) a git worktree and writes what the folder is to
`wuji-folder.json` in that worktree's own git dir, the one its `.git` file names: the kind, and the zone the folder
belongs to. A relative gitdir is read against the folder holding the .git file, as git reads it. A folder with no
record is not a Wuji folder; a record that is there but cannot be read is a WujiFault, which every caller refuses or
reports (SPEC v5.5 §8). Files only, no git call, so the hooks stay quick. Stdlib only.
"""
import json
from pathlib import Path

from dan.hooks.zone_guard.wuji_fault import WujiFault

RECORD_NAME = "wuji-folder.json"
_GITDIR = "gitdir: "
_KINDS = ("request", "zone", "attempt")


def wuji_kind(ctx, root: Path) -> tuple[str, str] | WujiFault | None:
    """(kind, zone) from root's Wuji record, kind being "request", "zone" or "attempt". None when root is not a Wuji
    folder: no .git, a .git folder, a .git file that names no git dir, or a git dir with no wuji-folder.json. A
    WujiFault when the .git file or the record is there but cannot be read or decoded, or the record is not a JSON
    object with one of those kinds and a zone that is a string."""
    files, source = ctx.ports.files, root / '.git'
    if not files.exists(source) or files.is_dir(source):
        return None
    try:
        line = files.read_text(source).rstrip("\r\n")
        if not line.startswith(_GITDIR):
            return None
        source = root / line[len(_GITDIR):] / RECORD_NAME
        if not files.exists(source):
            return None
        record = json.loads(files.read_text(source))
    except (OSError, ValueError, RecursionError) as error:
        return WujiFault(source, str(error))
    if not isinstance(record, dict):
        return WujiFault(source, "not a JSON object")
    if record.get("kind") not in _KINDS:
        return WujiFault(source, f"its kind is not one of {', '.join(_KINDS)}")
    if not isinstance(record.get("zone"), str):
        return WujiFault(source, "its zone is missing or not a string")
    return record["kind"], record["zone"]
