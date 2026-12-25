import dan.landing.moves.locks as moves_locks
from dan.landing.land_files import ZONE_BASES_FILE
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_zone_base(ports: LandingPorts, team: Team, zone: str, commit: str) -> None:
    path = team.dir / ZONE_BASES_FILE
    with moves_locks.file_lock(ports, path.with_name(path.name + ".lock")):
        bases = read_record(ports.files, path, {})
        bases[zone] = commit
        save_record(ports, path, bases)


def zone_base(ports: LandingPorts, team: Team, zone: str) -> str | None:
    try:
        bases = read_record(ports.files, team.dir / ZONE_BASES_FILE, {})
    except (OSError, ValueError, RecursionError):
        return None
    commit = bases.get(zone) if isinstance(bases, dict) else None
    return commit if isinstance(commit, str) else None
