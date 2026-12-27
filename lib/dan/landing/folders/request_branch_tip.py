from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def request_branch_tip(ports: LandingPorts, team: Team, rec: dict) -> tuple[str, str | None]:
    """The request's branch req/<zone>/<workspace> and its tip, None when the branch is gone."""
    branch = f"req/{rec['zone']}/{rec['workspace']}"
    ref = f"refs/heads/{branch}"
    return branch, ports.git_history.refs(str(team.repo), (ref,)).get(ref)
