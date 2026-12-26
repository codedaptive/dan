"""wuji_kind: what a folder's Wuji record says it is, for any zone.

Wuji makes each folder it hands out a git worktree and writes what the folder is to `wuji-folder.json` in that
worktree's own git dir, the one its `.git` file names. A relative gitdir is read against the folder holding the .git
file, as git reads it. The record is read through shared's folder record reader (dan.paths.folder_record). A folder
with no record is not a Wuji folder; a record the reader refuses is a WujiFault carrying the reader's reason, which
every caller refuses or reports (SPEC v5.5 §8). Files only, no git call, so the hooks stay quick.
"""
from pathlib import Path

from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.paths.folder_record import folder_record

RECORD_NAME = "wuji-folder.json"
_GITDIR = "gitdir: "


def wuji_kind(ctx, root: Path) -> tuple[str, str] | WujiFault | None:
    """(kind, zone) from root's Wuji record, as shared's folder record reader gives them. None when root is not a Wuji
    folder: no .git, a .git folder, a .git file that names no git dir, or a git dir with no wuji-folder.json. A
    WujiFault when the .git file or the record cannot be read, or the reader refuses the record, with its reason."""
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
        record = folder_record(files.read_text(source))
    except (OSError, ValueError, RecursionError) as error:
        return WujiFault(source, str(error))
    return record.kind, record.zone
