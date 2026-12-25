from __future__ import annotations

import dan.landing.landing.integration as landing_integration
from dan.landing.shared.commands import die
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def v55_zones(team: Team) -> list[str]:
    """The zones a v5.5 landing knows: the manifest's, then orc unless the manifest names it (SPEC v5.5 §2: orc is a
    zone whose folder is the whole repository)."""
    return [*team.zones, *([] if "orc" in team.zones else ["orc"])]


def zone_for_squash(ports: LandingPorts, team: Team, change_id: str, what: str) -> str:
    """The first of v55_zones whose squash out is change_id; else die (exit 5) with
    `<what>: no zone's squash record holds <change_id>`."""
    zone = next((z for z in v55_zones(team) if landing_integration.zone_squash(ports, team, z) == change_id), None)
    if zone is None:
        die(ports, f"{what}: no zone's squash record holds {change_id}")
    return zone


def zone_coordinator(team: Team, zone: str) -> str:
    """Route orc to the orchestrator, docs: requests to docs and other zones to their coordinators."""
    return seat_recipient(team.m, zone)
