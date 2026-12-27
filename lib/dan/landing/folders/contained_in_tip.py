from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def contained_in_tip(ports: LandingPorts, team: Team, rec: dict, commit: str, tip: str) -> bool:
    if not commit:
        return False
    record = f"refs/wuji/replayed/{rec.get('zone', '')}/{commit}"
    copy = ports.git_history.refs(str(team.repo), (record,)).get(record)
    return any(not git(ports, team.repo, "merge-base", "--is-ancestor", held, tip, check=False).returncode
               for held in (commit, copy) if held)
