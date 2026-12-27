from dan.landing.checks.member_folder import member_folder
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
        if tree := member_folder(ports, zone, read_record(ports.files, team.wo_file(wo), None)):
            return git_stdout(ports, tree, "rev-parse", "HEAD")
        return git_stdout(ports, team.repo, "rev-parse", partner_side(ports, team, zone))
    except (OSError, ValueError, RuntimeError) as error:
        raise RuntimeError(f"{zone}:{wo} cannot be pinned: {error}") from error
