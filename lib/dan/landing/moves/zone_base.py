from dan.landing.land_files import ZONE_BASES_FILE
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_base(ports: LandingPorts, team: Team, zone: str) -> str | None:
    try:
        bases = read_record(ports.files, team.dir / ZONE_BASES_FILE, {})
    except (OSError, ValueError, RecursionError):
        return None
    commit = bases.get(zone) if isinstance(bases, dict) else None
    return commit if isinstance(commit, str) else None
