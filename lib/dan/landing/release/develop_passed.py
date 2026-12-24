from dan.landing.validation.history import stage6_passed, validation_rows
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def develop_passed(ports: LandingPorts, team: LandingTeam, commit: str) -> bool:
    rows = validation_rows(ports, team)
    if not jin2(team.m):
        return stage6_passed(rows, commit)
    return next((row.get("exit") for row in reversed(rows) if row.get("commit") == commit), None) == 0
