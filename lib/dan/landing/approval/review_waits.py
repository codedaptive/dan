from dan.landing.approval.records import approval_files
from dan.landing.review.history import commit_times
from dan.landing.review.records import guard_name
from dan.ports.landing import LandingPorts

_PREFIX = "refs/wuji/squash/"


def review_waits(ports: LandingPorts, team) -> list[dict]:
    """Each zone's squash out that has no approval at its commit, in zone order."""
    approvals = [record for _, record in approval_files(ports, team)]
    waiting = []
    for ref, commit, change in ports.git_history.squash_refs(team.repo):
        if not ref.startswith(_PREFIX):
            continue
        zone = ref.removeprefix(_PREFIX)
        if not any(r.get("commit_id") == commit and r.get("zone", zone) == zone for r in approvals):
            waiting.append((zone, change.strip(), commit))
    times = commit_times(team, [commit for _, _, commit in waiting], ports=ports)
    reviewer = guard_name(team)
    return [{"zone": zone, "change_id": change_id, "reviewer": reviewer, "made_at": times[commit]}
            for zone, change_id, commit in sorted(waiting)]
