from dan.landing.folders.joined_on_zone import joined_on_zone
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def bound_member(ports: LandingPorts, team: Team, zone: str, named: set[str], members: list[dict]) -> bool:
    return any(
        m["wo"] in named or (m["zone"] == zone and joined_on_zone(ports, team, zone, m["wo"])) for m in members
    )
