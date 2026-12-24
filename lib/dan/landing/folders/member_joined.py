from pathlib import Path

from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def member_joined(ports: LandingPorts, team: Team, zone: str, wo: str) -> bool:
    live = team.wo_file(wo)
    current = _zone_record(ports, live, zone) or _zone_record(ports, live.with_suffix(".retired.json"), zone)
    return "joined" in current or "joined" in _zone_record(ports, live.with_suffix(".landed.json"), zone)


def _zone_record(ports: LandingPorts, path: Path, zone: str) -> dict:
    try:
        record = read_record(ports.files, path, None)
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) and record.get("zone") == zone else {}
