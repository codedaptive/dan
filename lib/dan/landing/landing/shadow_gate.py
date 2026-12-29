from collections.abc import Callable

from dan.landing.records.evidence import covered_orders
from dan.landing.records.policy_shadow import policy_shadow, record_orders
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def shadow_gate(
    ports: LandingPorts, team: Team, zone: str, current: str, decide: Callable[[], None]
) -> None:
    """Run today's land check, decide, and shadow it whether it returns or stops; its outcome stands."""
    def shadow(today: bool) -> None:
        orders = covered_orders(ports, team, [current])
        if today:
            record_orders(ports, team, zone, "approval", current, orders)
        policy_shadow(ports, team, "land", team.integration, current, zone, "land", orders)(today)

    try:
        decide()
    except SystemExit:
        shadow(False)
        raise
    shadow(True)
