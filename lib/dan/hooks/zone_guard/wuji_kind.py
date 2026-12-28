"""wuji_kind: what a folder's Wuji record says it is, for any zone.

Wuji makes each folder it hands out a git worktree and writes what the folder is to a record in that worktree's own git
dir, the one its `.git` file names. Shared's dan.paths.read_folder_record finds and reads the record. A folder with no
record is not a Wuji folder; a record the reader refuses is a WujiFault carrying the reader's reason, which every caller
refuses or reports (SPEC v5.5 §8). Files only, no git call, so the hooks stay quick.
"""
from pathlib import Path

from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.model.errors import WujiRecordFault
from dan.paths.read_folder_record import read_folder_record


def wuji_kind(ctx, root: Path) -> tuple[str, str] | WujiFault | None:
    """(kind, zone) from root's Wuji record, as shared's folder record reader gives them. None when root is not a Wuji
    folder: no .git, a .git folder, a .git file that names no git dir, or a git dir with no record. A WujiFault when
    the .git file or the record cannot be read, or the reader refuses the record, with its reason."""
    try:
        found = read_folder_record(ctx.ports.files, root)
    except WujiRecordFault as error:
        return WujiFault(error.path, error.reason)
    if found is None:
        return None
    _, record = found
    return record.kind, record.zone
