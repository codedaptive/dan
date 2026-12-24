from dan.landing.owners.paths import fix_forward_owner
from dan.landing.positions.first_parent_paths import first_parent_paths
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def hotfix_commit(ports: LandingPorts, team: Team, commit: str) -> dict:
    changed = first_parent_paths(ports, team.repo, commit)
    owners = {fix_forward_owner(ports, team, path) for path in changed}
    return {
        "change_id": commit,
        "zone": owners.pop() if len(owners) == 1 else "orc",
        "commit": commit,
        "position": commit,
        "changed": changed,
    }
