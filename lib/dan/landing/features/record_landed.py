from __future__ import annotations

from dan.landing.features.current_children import current_children
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_landed(ports: LandingPorts, team: Team, change_id: str, commit: str) -> None:
    """The squash change_id is published at commit: record that on each feature child it holds ("landed": commit), and,
    once every child not withdrawn has landed, the parent's landing ("landed": {"commit", "time"}). There is no parent
    squash (SPEC v5.5 §17A step 4)."""
    store = FeatureStore(ports, team)
    if not any(child.get("change_id") == change_id
               for feature in store.read().values() for child in feature["children"]):
        return
    with store.edit() as features:
        for parent, feature in features.items():
            for child in feature["children"]:
                if child.get("change_id") == change_id:
                    child["landed"] = commit
            active = [child for child in current_children(feature) if child["state"] != "withdrawn"]
            if "landed" not in feature and active and all("landed" in child for child in active):
                feature["landed"] = {"commit": commit, "time": now(ports)}
                ports.emit(f"feature {parent} landed at {commit}")
