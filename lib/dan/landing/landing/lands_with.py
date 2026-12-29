from __future__ import annotations

import dan.landing.folders.membership as folders_membership
from dan.landing.features.feature_unit import feature_unit
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def lands_with(ports: LandingPorts, team: Team, features: dict, zone: str, change_id: str) -> str | None:
    """The name of what the member lands and leaves with: its landing set's (§17), else "feature <parents>" (§17A);
    None when it lands on its own."""
    held = folders_membership.landing_set(ports, team, zone)
    if held is not None:
        return held["name"]
    parents = feature_unit(features, change_id)[0]
    return f"feature {' '.join(parents)}" if parents else None
