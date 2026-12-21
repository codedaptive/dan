from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def kept_tip(ports: LandingPorts, team: Team, request: str) -> str | None:
    return git(ports, team.repo, "for-each-ref", "--sort=-refname", "--count=1", "--format=%(refname)",
               f"refs/wuji/dropped/{request}/*/branch").stdout.strip() or None
