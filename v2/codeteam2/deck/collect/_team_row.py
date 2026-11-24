"""_team_row: one manifest's team row, v1 or codeteam2, with the free space of the volume holding its root.

Free space comes from shared's disk_free_gib, which counts purgeable space as macOS does. It costs about a second
per call, and the team roots mostly share one volume, so a collect pass asks once per volume: ctx.free_gb maps
os.stat(root).st_dev to that volume's answer.
"""
import os
import sys
from pathlib import Path

# shared's helpers live in the repo's share/ folder, which is not a package; put it on the path (as herdr_ensure_server
# does) before importing from it.
if (share := str(Path(__file__).resolve().parents[4] / "share")) not in sys.path:
    sys.path.insert(0, share)
from codeteam_disk_free import disk_free_gib

from ._load_team import _load_team
from ._v2_team import _v2_team


def _free_gb(path):
    """The free GiB of the volume holding path, to two places; None when disk_free_gib cannot read it."""
    free = disk_free_gib(path)
    return None if free is None else round(free, 2)


def _volume_free_gb(volumes, root):
    """_free_gb of root's volume, asked once per volume in volumes (st_dev -> GiB); None when root cannot be
    stat'ed."""
    try:
        dev = os.stat(root).st_dev
    except OSError:
        return None
    if dev not in volumes:
        volumes[dev] = _free_gb(root)
    return volumes[dev]


def _team_row(ctx, path):
    try:
        v1t, t2 = _load_team(ctx.cache, path)
        if t2:
            row = _v2_team(ctx, path, v1t, t2)
        else:
            row = {"name": v1t.product, "manifest": str(path), "home": str(v1t.home), "root": str(v1t.root),
                   "state": "v1", "heartbeat_age_s": None, "cap": None, "running": 0, "lanes_running": 0,
                   "mail_waiting": None, "msgs_last_hour": None, "messages": None, "disk": None, "sessions": []}
    except (Exception, SystemExit) as e:      # a manifest or team that will not load is a row, not a crash
        return {"name": path.stem, "manifest": str(path), "state": "?", "error": str(e), "sessions": []}
    row["free_gb"] = _volume_free_gb(ctx.free_gb, v1t.root)
    return row
