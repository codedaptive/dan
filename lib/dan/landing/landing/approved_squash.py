from __future__ import annotations

import dan.landing.approval.verify as approval_verify
import dan.landing.landing.integration as landing_integration
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def approved_squash(ports: LandingPorts, team: Team, zone: str, holds: dict) -> tuple[str, dict] | None:
    """(its change ID, its standing approval's record) for the zone's squash out; None when the zone has no squash
    out, its change ID is in holds (squash_holds'), or no approval stands for its commit (standing_approval)."""
    change_id = landing_integration.zone_squash(ports, team, zone)
    if change_id is None or change_id in holds:
        return None
    record = approval_verify.standing_approval(
        ports, team, zone, landing_integration.zone_squash_commit(ports, team, zone)
    )
    return None if record is None else (change_id, record)
