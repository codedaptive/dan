from pathlib import Path

from dan.landing.shared.records import request_names
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def request_commits(ports: LandingPorts, team: Team, zone: str) -> dict[str, str]:
    branch = f"refs/heads/zone/{zone}"
    commits = ports.git_history.log(
        str(team.repo), (branch,), exclude=(f"refs/heads/{team.m.get('base', 'main')}",)
    )
    requests: dict[str, str] = {}
    for commit in commits:
        for wo in request_names(commit.message):
            if wo and Path(wo).name == wo:
                requests.setdefault(wo, commit.oid)
    return requests
