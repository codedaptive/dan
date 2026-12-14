"""_team_row: one manifest's team row, v1 or codeteam2."""
from ._load_team import _load_team
from ._v2_team import _v2_team


def _team_row(ports, ctx, path):
    try:
        v1t, t2 = _load_team(ports, ctx.cache, path)
        if t2:
            return _v2_team(ports, ctx, path, v1t, t2)
        return {"name": v1t.product, "manifest": str(path), "home": str(v1t.home), "root": str(v1t.root),
                "state": "v1", "heartbeat_age_s": None, "cap": None, "running": 0, "lanes_running": 0,
                "mail_waiting": None, "msgs_last_hour": None, "messages": None, "sessions": []}
    except (Exception, SystemExit) as e:      # a manifest or team that will not load is a row, not a crash
        return {"name": path.stem, "manifest": str(path), "state": "?", "error": str(e), "sessions": []}
