# backlog_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def backlog_finding(team: Team, a, me: str) -> bool:
    if not a.feature.startswith("v54-backlog-"):
        return False
    zone = a.feature.removeprefix("v54-backlog-")
    p = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
    if not p.exists() or me != team.c("kong", team.m.get("guard", "Kong")):
        return False
    if not a.wo:
        a.wo = []
    if not a.zone:
        a.zone = zone
    return True
