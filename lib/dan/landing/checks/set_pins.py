from pathlib import Path

from dan.landing.checks.record import git_stdout
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.sets import partner_side
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_pins(ports: LandingPorts, team: Team, members: list[dict]) -> list[str]:
    return sorted(f"{m['zone']}:{m['wo']}@{_commit(ports, team, m['zone'], m['wo'])}" for m in members)


def _commit(ports: LandingPorts, team: Team, zone: str, wo: str) -> str:
    try:
        if member_joined(ports, team, zone, wo):
            return git_stdout(ports, team.repo, "rev-parse", partner_side(ports, team, f"{zone}/{wo}"))
        record = read_record(ports.files, team.wo_file(wo), None)
        tree = record.get("tree") if isinstance(record, dict) and record.get("zone") == zone else None
        if tree and ports.files.is_dir(Path(tree)):
            return git_stdout(ports, Path(tree), "rev-parse", "HEAD")
    except (OSError, ValueError, RuntimeError) as error:
        raise RuntimeError(f"{zone}:{wo} cannot be pinned: {error}") from error
    raise RuntimeError(f"{zone}:{wo} cannot be pinned: it has not joined and has no request folder")
