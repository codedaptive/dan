from __future__ import annotations

from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def resolve_cleanup(ports: LandingPorts, team: Team, rec: dict) -> None:
    """A feature child's folder whose removal had failed is now gone: clear its cleanup_debt, keeping when and by whom
    it was resolved (SPEC v5.5 §17A step 3)."""
    if "parent" not in rec:
        return
    store = FeatureStore(ports, team)
    with store.edit() as features:
        child = store.child(rec["wo"], features)
        if child["cleanup_pending"]:
            child.update(cleanup_pending=False, cleanup_resolved={"at": now(ports), "actor": "codeteam-land"})
            del child["cleanup_debt"]
