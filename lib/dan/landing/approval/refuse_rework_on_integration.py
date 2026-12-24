from __future__ import annotations

from dan.landing.approval.on_integration import on_integration
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_rework_on_integration(ports: LandingPorts, team: Team, zone: str, change: str) -> None:
    """Exit 5 before reworking an unpublished squash on integration (SPEC v5.5 §7 step 1)."""
    if landed := on_integration(ports, team, change):
        die(
            ports,
            f"squash {zone}: {change} is on integration in the landing {landed}; squash {zone} "
            "again once that landing publishes or the squash is backed out",
        )
