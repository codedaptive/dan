from pathlib import PurePosixPath

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def in_commit(ports: LandingPorts, team: Team, paths: list[str], at: str) -> list[str]:
    files = ports.workflow.file_list(team.repo, at)
    present = {".", *files, *(str(d) for f in files for d in PurePosixPath(f).parents)}
    return [p for p in paths if p.rstrip("/") in present]
