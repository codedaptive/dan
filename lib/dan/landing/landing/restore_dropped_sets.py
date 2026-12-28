from dan.landing.folders.restore_set import restore_set
from dan.landing.landing.membership import landing_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def restore_dropped_sets(
    ports: LandingPorts, team: LandingTeam, rec: dict, trimmed: dict | None
) -> dict | None:
    if trimmed is rec or not rec.get("ended_sets"):
        return trimmed
    kept = set() if trimmed is None else {m["change_id"] for m in landing_members(trimmed)}
    dropped = {m.get("v55_set") for m in landing_members(rec) if m["change_id"] not in kept}
    remaining = []
    for name in rec["ended_sets"]:
        if name in dropped:
            restore_set(ports, team, name)
        else:
            remaining.append(name)
    return None if trimmed is None else {**trimmed, "ended_sets": remaining}
