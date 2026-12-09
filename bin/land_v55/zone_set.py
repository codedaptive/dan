from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_set(team: Team, zone: str) -> None:
    """Refuse a zone held by a landing set (SPEC v5.5 §17) named in SETS_FILE: exit 2 (CONFLICT), since landing sets
    on ccwuji come with wave B, after the switch. Every path that reads a zone's set stops here for a set named before
    the switch, except `set --end` (cmd_set ends a set without zone_set). None when no set holds the zone."""
    path = team.dir / host.SETS_FILE
    if not path.exists():
        return None
    for name, record in host.json.loads(path.read_text()).items():
        if zone in (member["zone"] for member in record["members"]):
            host.die(f"zone {zone} is in landing set {name}: "
                     "landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
    return None
