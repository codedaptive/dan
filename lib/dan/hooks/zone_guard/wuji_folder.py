"""wuji_folder: what kind of this lane's Wuji folder a folder is, read from its Wuji record (wuji_kind), whose zone
must be this lane.
"""
from pathlib import Path


from dan.hooks.zone_guard.wuji_kind import wuji_kind


def wuji_folder(ctx, root: Path) -> str | None:
    """The kind ("request", "zone" or "attempt") of root's Wuji record when root's .git is a file naming a git dir
    whose wuji-folder.json is a record of this lane; None on anything else, a missing, unreadable or malformed file
    included."""
    record = wuji_kind(ctx, root)
    if record is None or record[1] != ctx.LANE:
        return None
    return record[0]
