from __future__ import annotations

from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stage6_target(ports: LandingPorts, team: Team) -> str:
    """The commit validation tests next: the base's tip (each publish moves it, §10)."""
    return out(ports, team.repo, "rev-parse", team.m.get("base", "main"))
