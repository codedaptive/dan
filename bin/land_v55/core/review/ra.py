# ra: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def ra(team):
    """Feature review settings and the window for the first-time landing report."""
    c = team.cfg.get("review_after") or {}
    return {"enabled": bool(c.get("enabled", True)), "first_time_days": float(c.get("first_time_days", 7)),
            "feature_wait_hours": float(c.get("feature_wait_hours", 4)), "owners": c.get("owners")}
