"""Features for landing reviews."""
from .records import guard_name


def ra(team):
    """The review-after-publish settings and the window for the first-time landing report."""
    c = team.cfg.get("review_after") or {}
    return {"enabled": bool(c.get("enabled", True)), "first_time_days": float(c.get("first_time_days", 7)),
            "owners": c.get("owners")}


def owners(team):
    """The reviewers after publish present on the team; the guard reviews before landing. Perkins is not an owner: he reviews
    landed work when his orchestrator asks (D561)."""
    names = {x.get("name") for x in team.m.get("assistants", [])}
    want = ra(team)["owners"] or ["Nagatha"]
    guard = guard_name(team)
    return [o for o in want if o not in (guard, "Perkins") and o in names]
