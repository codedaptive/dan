from __future__ import annotations

from dan.landing.features.store import FeatureStore
from dan.landing.publication.followups import squash_wos
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def bind_squash(ports: LandingPorts, team: Team, zone: str, made) -> None:
    """Record on each unlanded feature child of zone the squash that holds it (SPEC v5.5 §17A step 4): change_id and
    squash (its commit) when the squash's work orders (squash_wos) name the child. A child the same change no longer
    holds loses both. A withdrawn child is bound the same way, which holds the squash (feature_unit). When the work
    orders cannot be read, every child that has joined, withdrawn ones too, takes the change_id, marked "unread" and
    with no squash, so the squash never lands alone and its feature waits for a squash that reads."""
    store = FeatureStore(ports, team)
    if not any(child["group"] == zone for feature in store.read().values() for child in feature["children"]):
        return
    wos = squash_wos(ports, team.repo, made.commit_id)
    with store.edit() as features:
        for feature in features.values():
            for child in feature["children"]:
                if child["group"] != zone or "landed" in child:
                    continue
                if wos is None:
                    if "joined" in child:
                        child.pop("squash", None)
                        child.update(change_id=made.change_id, unread=True)
                elif child["id"] in wos:
                    child.pop("unread", None)
                    child.update(change_id=made.change_id, squash=made.commit_id)
                elif child.get("change_id") == made.change_id:
                    for key in ("change_id", "squash", "unread"):
                        child.pop(key, None)
