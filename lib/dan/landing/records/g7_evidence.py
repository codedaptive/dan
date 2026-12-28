from dan.landing.records.result_at import result_at
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def g7_evidence(ports: LandingPorts, team: Team, rec: dict) -> list[str]:
    row = result_at(ports, team, "integration", "g7-passed", rec.get("position"))
    return [row["id"]] if row else ["land/landed.log"]
