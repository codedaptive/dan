from __future__ import annotations

from dan.landing.land_files import LANDING_FILE, SETS_FILE
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def end_landed_sets(
    ports: LandingPorts, team: Team, members: list[dict], record: dict | None = None
) -> list[str]:
    """End live sets covered by the landed squashes, in first-member order."""
    from dan.landing.folders.sets import end_set, member_zones

    landed: dict[str, set[str]] = {}
    for member in members:
        if name := member.get("v55_set"):
            landed.setdefault(name, set()).add(member["zone"])

    names = []
    for name, zones in landed.items():
        set_record = read_record(ports.files, team.dir / SETS_FILE, {}).get(name)
        if set_record is None or not member_zones(set_record["members"]) <= zones:
            continue
        if end_set(ports, team, name) is not None:
            names.append(name)
    if record is not None:
        ended = record.get("ended_sets", []) + names
        if ended:
            record["ended_sets"] = list(dict.fromkeys(ended))
            save_record(ports, team.dir / LANDING_FILE, record)
    return names
