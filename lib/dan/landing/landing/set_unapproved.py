from __future__ import annotations

import dan.landing.landing.approved_squash as landing_approved_squash
import dan.landing.landing.holds as landing_holds
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_unapproved(ports: LandingPorts, team: Team, held: dict) -> list[str]:
    """The zones of the landing set `held` (landing_set's), in set order, whose squash out is not approved
    (approved_squash); [] when the set is complete."""
    holds = landing_holds.squash_holds(ports, team)
    return [
        zone for zone in held["zones"] if landing_approved_squash.approved_squash(ports, team, zone, holds) is None
    ]
