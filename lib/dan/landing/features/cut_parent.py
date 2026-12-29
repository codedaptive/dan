from __future__ import annotations

from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cut_parent(ports: LandingPorts, team: Team, wo: str, goal: str | None, done: str | None) -> None:
    """Record a feature's parent order, which holds no folder (SPEC v5.5 §17A step 1). A zone's name is refused: it is
    a `wo-cut ZONE WO` without its WO."""
    if wo in team.zones or wo == "orc":
        die(ports, f"wo-cut {wo}: {wo} is a zone; name the work order: wo-cut {wo} WO")
    store = FeatureStore(ports, team)
    with store.edit() as features:
        refuse_existing(ports, features, wo)
        if ports.files.exists(team.wo_file(wo)):
            die(ports, f"work order {wo} exists")
        features[wo] = {"parent": wo, "children": [], "dan": {"goal": goal, "done": done}}
    ports.emit(f"feature {wo}: cut, no folder")
