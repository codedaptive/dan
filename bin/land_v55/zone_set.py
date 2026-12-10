from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_set(team: Team, zone: str) -> dict | None:
    """The landing set holding the zone (SPEC v5.5 §17), read from SETS_FILE: the set's record ("members" in landing
    order, as [{"zone", "wo"}, ...], "named", "squashed", "g4") with its "name" and the zone's "partners", the set's
    other member zones in set order; None when no set holds the zone. A zone is in one set at a time (cmd_set refuses
    a second)."""
    path = team.dir / host.SETS_FILE
    if not path.exists():
        return None
    for name, record in host.json.loads(path.read_text()).items():
        zones = [member["zone"] for member in record["members"]]
        if zone in zones:
            return {**record, "name": name, "partners": [other for other in zones if other != zone]}
    return None
