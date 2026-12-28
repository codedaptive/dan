from dan.landing.records.result_at import result_at
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def superseded_result(
    ports: LandingPorts, team: Team, scope: str, name: str, revisions: tuple[str | None, ...]
) -> str | None:
    for revision in revisions:
        if prior := result_at(ports, team, scope, name, revision):
            return prior["id"]
    return None
