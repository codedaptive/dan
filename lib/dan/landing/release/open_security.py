from dan.landing.review.findings import all_findings
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def open_security(ports: LandingPorts, team: LandingTeam, main: str, candidate: str) -> list[dict]:
    git = ports.git_history
    repo = str(team.repo)
    changes = set()
    orders = set()
    for row in published_rows(ports, team):
        oid = git.verified_commit(repo, row["commit"])
        if oid and git.is_ancestor(repo, oid, candidate) and not git.is_ancestor(repo, oid, main):
            changes.add(row["change_id"])
            orders.update(row.get("wos", ()))
    return [item for item in all_findings(team, ports=ports)
            if item.get("kind") == "security" and item.get("state") == "open"
            and (item.get("feature") in changes or not orders.isdisjoint(item.get("wos", ())))]
