from __future__ import annotations

from dan.landing.publication.heads_push import push_heads
from dan.landing.shared.commands import NOT_LANDED, now
from dan.landing.shared.remote_timeout import remote_timeout
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def publish_heads(ports: LandingPorts, team: Team, commit: str) -> int:
    """Push commit to the base branch on the manifest's heads_remote, log the outcome and return the exit code."""
    remote = team.m.get("heads_remote")
    if remote in (None, "", "none"):
        return 0
    ref = f"refs/heads/{team.m.get('base', 'main')}"
    result = push_heads(ports.git_history, str(team.repo), remote, ref, commit, timeout=remote_timeout(team))
    outcome = result.pop("outcome")
    team.log({"time": now(ports), "heads_push": outcome, **result})
    if outcome == "pushed":
        ports.emit(f"heads push: {ref} on {remote} is at {commit}")
        return 0
    error = f" ({' '.join(result['error'].split())})" if "error" in result else ""
    read_back = result["read_back"] or "unread"
    ports.emit(
        f"heads push {outcome}: {ref} on {remote} reads back {read_back}, expected {commit}{error}; "
        f"retry: codeteam-land {team.manifest} heads-push",
        file=ports.stderr(),
    )
    return NOT_LANDED
