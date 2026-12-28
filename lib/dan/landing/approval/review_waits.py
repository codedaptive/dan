from dan.landing.approval.approvals_at import approvals_at
from dan.landing.review.history import commit_times
from dan.landing.review.records import guard_name
from dan.ports.landing import LandingPorts

_PREFIX = "refs/wuji/squash/"


def review_waits(ports: LandingPorts, team) -> list[dict]:
    """Each zone's squash out that has no approval at its commit, in zone order."""
    waiting = []
    for ref, commit, change in ports.git_history.squash_refs(team.repo):
        if not ref.startswith(_PREFIX):
            continue
        zone = ref.removeprefix(_PREFIX)
        if not approvals_at(ports, team, zone, commit):
            waiting.append((zone, change.strip(), commit))
    times = commit_times(team, [commit for _, _, commit in waiting], ports=ports)
    reviewer = guard_name(team)
    return [{"zone": zone, "change_id": change_id, "reviewer": reviewer, "made_at": times[commit]}
            for zone, change_id, commit in sorted(waiting)]
