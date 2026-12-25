"""wuji_folder: what kind of this lane's Wuji folder a folder is, read from its Wuji record (wuji_kind), whose zone
must be this lane.
"""
from pathlib import Path

from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_kind import wuji_kind


def wuji_folder(ctx, root: Path) -> str | WujiFault | None:
    """The kind ("request", "zone" or "attempt") of root's Wuji record when it is a record of this lane; wuji_kind's
    WujiFault, whatever the lane, when the record is there but cannot be read; None on anything else."""
    record = wuji_kind(ctx, root)
    if isinstance(record, WujiFault):
        return record
    if record is None or record[1] != ctx.LANE:
        return None
    return record[0]
