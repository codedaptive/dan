from __future__ import annotations

from pathlib import Path

from dan.landing.features.check_producers import check_producers
from dan.landing.features.current_children import current_children
from dan.landing.features.producer_word import producer_word
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.moves.locks import file_lock
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def cut_child(ports: LandingPorts, team: Team, zone: str, wo: str, parent: str, depends_on: list[str] | None,
              paths: list[str] | None, goal: str | None, done: str | None, *, attempt_of: str | None = None,
              correction: dict | None = None) -> Path:
    """Cut the feature child wo in zone on a merge of the zone's newest commit with each of its producers' sides, and
    only those (SPEC v5.5 §17A steps 1 and 2). A parent has one child not withdrawn in each zone: a lock on the parent
    and zone is held from that check until the child is recorded. Nothing is recorded in the feature when the folder is
    not made. With attempt_of, wo is registered with the feature policy before its folder is made and takes that
    child's slot; correction is added to its work order record."""
    store = FeatureStore(ports, team)
    with file_lock(ports, team.dir / f"v55-child-cut-{parent}-{zone}.lock"):
        children, current, producers = _admit(ports, store, zone, wo, parent, depends_on, attempt_of)
        partners, sides = [], []
        for name in dict.fromkeys(current.get(name, name) for name in producers):
            word = producer_word(ports, team, children[name])
            if word is None:
                refuse_feature(ports, f"wo-cut {wo}: side-unavailable: producer {name} has no commit ccwuji can merge "
                                      "that holds exactly its side's work", "side-unavailable")
            partners.append(f"{children[name]['group']}/{name}")
            sides.append(word)
        if attempt_of is not None:
            _register(ports, wo, parent, attempt_of, group=zone, goal=goal, done_when=done, depends_on=producers)
        feature = {"parent": parent, "dependencies": producers, "partners": partners, **(correction or {})}
        path = wo_cut_folder(ports, team, zone, wo, paths, None, goal, done, feature=feature, sides=sides)
        with store.edit() as features:
            features[parent]["children"].append(
                {"id": wo, "parent": parent, "group": zone, "state": "cut", "dependencies": producers,
                 "unmet_dependencies": [], "cleanup_pending": False})
            if attempt_of is not None:
                features[parent]["corrected"] = True
    return path


def _register(ports: LandingPorts, wo: str, parent: str, attempt_of: str, **order) -> None:
    """The successor's order in the feature policy. One already recorded for this predecessor is success."""
    try:
        ports.feature_policy.cut(wo, store=ports.promotion_store, parent=parent, attempt_of=attempt_of,
                                 at=stamp(ports.clock.now(), Stamp.UTC), actor=ports.actor, **order)
    except PolicyFault as fault:
        if fault.outcome == "record-exists" and any(
                child.id == wo and child.attempt_of == attempt_of
                for child in ports.feature_policy.feature(parent, store=ports.promotion_store).children):
            return
        refuse_feature(ports, f"wo-cut {wo}: {fault.outcome}", fault.outcome)


def _admit(ports: LandingPorts, store: FeatureStore, zone: str, wo: str, parent: str,
           depends_on: list[str] | None, attempt_of: str | None) -> tuple[dict[str, dict], dict[str, str], list[str]]:
    """The parent's children by id, its superseded attempts and the producers wo is cut on; refuses a cut the feature
    does not allow."""
    features = store.read()
    what = f"wo-cut {wo}"
    refuse_existing(ports, features, wo)
    feature = features.get(parent)
    if feature is None or "landed" in feature:
        refuse_feature(ports, f"{what}: not-found: no open feature {parent}; cut it first with wo-cut {parent}")
    children = {child["id"]: child for child in feature["children"]}
    _require_slot(ports, what, feature, parent, zone, attempt_of)
    current = feature.get("current", {})
    producers = list(dict.fromkeys(depends_on or []))
    check_producers(ports, what, children, current, wo, producers)
    return children, current, producers


def _require_slot(ports: LandingPorts, what: str, feature: dict, parent: str, zone: str,
                  attempt_of: str | None) -> None:
    """Refuse (group-taken) unless zone's slot is free and, with attempt_of, that is its closed or withdrawn holder."""
    slot = [child for child in current_children(feature) if child["group"] == zone]
    for other in slot:
        if other["id"] != attempt_of and other["state"] != "withdrawn":
            refuse_feature(ports, f"{what}: group-taken: feature {parent} already has child {other['id']} in {zone}",
                           "group-taken")
    if attempt_of is not None and not any(
            child["id"] == attempt_of and child["state"] in ("closed", "withdrawn") for child in slot):
        refuse_feature(ports, f"{what}: group-taken: {attempt_of} is not the closed or withdrawn holder of {zone} "
                              f"in feature {parent}", "group-taken")
