from __future__ import annotations

from dan.landing.features.resolve_cleanup import resolve_cleanup
from dan.landing.features.store import FeatureStore
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def resolve_absent_cleanups(ports: LandingPorts, team: Team, zone: str) -> None:
    """Resolve the pending cleanup of each child of zone whose folder is now gone, however it went and whether or not
    its work order record is left (SPEC v5.5 §17A step 3)."""
    for feature in FeatureStore(ports, team).read().values():
        for child in feature["children"]:
            if child["group"] != zone or not child["cleanup_pending"]:
                continue
            tree = team.root / "wo" / zone / child["id"]
            if not (ports.files.is_link(tree) or ports.files.exists(tree)):
                resolve_cleanup(ports, team, {"wo": child["id"], "parent": child["parent"]})
