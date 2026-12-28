from dan.landing.records.record_result import record_result
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_integration_result(ports: LandingPorts, team: Team, name: str, outcome: str, tip: str) -> None:
    time = now(ports)
    team.log({"time": time, "result": name, "outcome": outcome, "commit": tip})
    record_result(ports, team, name, outcome, tip, "integration", "codeteam-land", [f"land/landed.log@{time}"])
