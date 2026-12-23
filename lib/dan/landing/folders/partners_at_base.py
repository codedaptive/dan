from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def partners_at_base(ports: LandingPorts, team: LandingTeam, partners: list[str], commit: str | None) -> bool:
    if not commit or not partners:
        return False
    try:
        return all(
            git(ports, team.repo, "merge-base", "--is-ancestor", f"refs/heads/zone/{partner}", commit, check=False).returncode == 0
            for partner in partners
        )
    except (OSError, ProcessError):
        return False
