from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_record(ports: LandingPorts, team: Team, zone: str, wo: str) -> dict | None:
    live = team.wo_file(wo)
    for path in (live, live.with_suffix(".retired.json")):
        try:
            record = read_record(ports.files, path, None)
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("zone") == zone:
            return record
    return None
