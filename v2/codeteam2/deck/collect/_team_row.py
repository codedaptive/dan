"""_team_row: one manifest's team row, v1 or codeteam2, with the volume's free space."""
import os

from ._load_team import _load_team
from ._v2_team import _v2_team


def _free_gb(path):
    try:
        st = os.statvfs(path)
    except OSError:
        return None
    return round(st.f_bavail * st.f_frsize / 2 ** 30, 2)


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
    row["free_gb"] = _free_gb(v1t.root)
    return row
