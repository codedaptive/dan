from __future__ import annotations

from pathlib import Path

from dan.landing.features.check_producers import check_producers
from dan.landing.features.producer_word import producer_word
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.moves.locks import file_lock
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cut_child(ports: LandingPorts, team: Team, zone: str, wo: str, parent: str, depends_on: list[str] | None,
              paths: list[str] | None, goal: str | None, done: str | None) -> Path:
    """Cut the feature child wo in zone on a merge of the zone's newest commit with each of its producers' sides, and
    only those (SPEC v5.5 §17A steps 1 and 2). A parent has one child not withdrawn in each zone: a lock on the parent
    and zone is held from that check until the child is recorded. Nothing is recorded in the feature when the folder is
    not made."""
    store = FeatureStore(ports, team)
    with file_lock(ports, team.dir / f"v55-child-cut-{parent}-{zone}.lock"):
        children, producers = _admit(ports, store, zone, wo, parent, depends_on)
        partners, sides = [], []
        for name in producers:
            word = producer_word(ports, team, children[name])
            if word is None:
                refuse_feature(ports, f"wo-cut {wo}: side-unavailable: producer {name} has no commit ccwuji can merge "
                                      "that holds exactly its side's work", "side-unavailable")
            partners.append(f"{children[name]['group']}/{name}")
            sides.append(word)
        path = wo_cut_folder(ports, team, zone, wo, paths, None, goal, done,
                             feature={"parent": parent, "dependencies": producers, "partners": partners}, sides=sides)
        with store.edit() as features:
            features[parent]["children"].append(
                {"id": wo, "parent": parent, "group": zone, "state": "cut", "dependencies": producers,
                 "unmet_dependencies": [], "cleanup_pending": False})
    return path


def _admit(ports: LandingPorts, store: FeatureStore, zone: str, wo: str, parent: str,
           depends_on: list[str] | None) -> tuple[dict[str, dict], list[str]]:
    """The parent's children by id and the producers wo is cut on; refuses a cut the feature does not allow."""
    features = store.read()
    what = f"wo-cut {wo}"
    refuse_existing(ports, features, wo)
    feature = features.get(parent)
    if feature is None or "landed" in feature:
        refuse_feature(ports, f"{what}: not-found: no open feature {parent}; cut it first with wo-cut {parent}")
    children = {child["id"]: child for child in feature["children"]}
    for other in children.values():
        if other["group"] == zone and other["state"] != "withdrawn":
            refuse_feature(ports, f"{what}: group-taken: feature {parent} already has child {other['id']} in {zone}",
                           "group-taken")
    producers = list(dict.fromkeys(depends_on or []))
    check_producers(ports, what, children, wo, producers)
    return children, producers
