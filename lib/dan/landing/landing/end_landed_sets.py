from __future__ import annotations

from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def end_landed_sets(ports: LandingPorts, team: Team, members: list[dict]) -> list[str]:
    """End live sets covered by the landed squashes, in first-member order."""
    from dan.landing.folders.sets import end_set, member_zones

    landed: dict[str, set[str]] = {}
    for member in members:
        if name := member.get("v55_set"):
            landed.setdefault(name, set()).add(member["zone"])

    ended = []
    for name, zones in landed.items():
        record = read_record(ports.files, team.dir / SETS_FILE, {}).get(name)
        if record is None or not member_zones(record["members"]) <= zones:
            continue
        if end_set(ports, team, name) is not None:
            ended.append(name)
    return ended
