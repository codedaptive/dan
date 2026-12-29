from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def holds_more(ports: LandingPorts, team: Team, rec: dict, commit: str, tip: str) -> bool:
    """Whether the request's tip has work commit does not carry. A feature child's folder sits on its producers'
    commits, which are not its work, so only the commits naming its request count."""
    history, repo = ports.git_history, str(team.repo)
    unmatched = history.unmatched_commits(repo, commit, tip)
    if "parent" not in rec:
        return bool(unmatched or history.log(repo, (tip,), exclude=(commit,), merges=True, limit=1))
    return any(rec["workspace"] in requests and sha in unmatched
               for sha, requests in history.commit_requests(repo, (f"{commit}..{tip}",)))
