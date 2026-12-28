from collections.abc import Callable

from dan.landing.records.policy_shadow import policy_shadow
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def shadow_gate(
    ports: LandingPorts, team: Team, zone: str, current: str, decide: Callable[[], None]
) -> None:
    """Run today's land check, decide, and shadow it whether it returns or stops; its outcome stands."""
    try:
        decide()
    except SystemExit:
        policy_shadow(ports, team, "land", team.integration, current, zone, "land")(False)
        raise
    policy_shadow(ports, team, "land", team.integration, current, zone, "land")(True)
