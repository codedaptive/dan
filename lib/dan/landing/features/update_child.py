from __future__ import annotations

from dan.landing.features.store import FeatureStore
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def update_child(ports: LandingPorts, team: Team, rec: dict, **fields) -> None:
    """Save fields on the feature child of the work order record rec."""
    store = FeatureStore(ports, team)
    with store.edit() as features:
        store.child(rec["wo"], features).update(fields)
