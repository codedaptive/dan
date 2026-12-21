from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_joined_tip(ports: LandingPorts, team: Team, rec: dict) -> None:
    repo, zone, name = str(team.repo), rec["zone"], rec["workspace"]
    branch = f"refs/heads/req/{zone}/{name}"
    if tip := ports.git_history.refs(repo, (branch,)).get(branch):
        kept = f"refs/wuji/dropped/{zone}/{name}/{ports.clock.now_ns():016x}-joined/branch"
        ports.git_history.update_ref(repo, kept, tip, reason=f"{rec['wo']} joined zone/{zone}")
