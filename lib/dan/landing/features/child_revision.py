from __future__ import annotations

from dan.landing.features.revision_key import revision_key
from dan.landing.features.store import FeatureStore
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def child_revision(ports: LandingPorts, team: Team, rec: dict) -> dict[str, str]:
    """The "revision" field of a feature child's tool-check and join records; nothing for any other request. It names a
    producer only at a commit the folder's HEAD holds, its side (FeatureStore.sides) or else its joined commit, so no
    record claims a revision the folder did not have."""
    if "parent" not in rec:
        return {}
    store = FeatureStore(ports, team)
    held = {producer: commit for producer, side in store.sides(rec["wo"]).items()
            for commit in (store.child(producer).get("joined"), side)
            if commit and ports.git_history.is_ancestor(rec["tree"], commit, "HEAD")}
    return {"revision": revision_key(held)}
