from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def contained_in_tip(ports: LandingPorts, team: Team, rec: dict, commit: str, tip: str) -> bool:
    """tip holds the commit, or, after a zone move replayed it, a patch-equal copy of each own commit."""
    if not commit:
        return False
    if not git(ports, team.repo, "merge-base", "--is-ancestor", commit, tip, check=False).returncode:
        return True
    boundary = rec.get("zone_boundary") or rec.get("base")
    if not boundary:
        return False
    cherry = git(ports, team.repo, "cherry", tip, commit, boundary, check=False)
    return not cherry.returncode and not any(line.startswith("+") for line in cherry.stdout.splitlines())
