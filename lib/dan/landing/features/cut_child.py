from __future__ import annotations

from pathlib import Path

from dan.landing.features.admit_feature_slot import admit_feature_slot
from dan.landing.features.check_order_identity import check_order_identity
from dan.landing.features.check_producers import check_producers
from dan.landing.features.feature_slot_lock import feature_slot_lock
from dan.landing.features.producer_word import producer_word
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.require_verified_predecessor import require_verified_predecessor
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def cut_child(ports: LandingPorts, team: Team, zone: str, wo: str, parent: str, depends_on: list[str] | None,
              paths: list[str] | None, goal: str | None, done: str | None, *, staff_as_orc: bool = False,
              correction: dict | None = None, predecessor_facts: dict | None = None) -> Path:
    """Cut the feature child wo in zone on a merge of the zone's newest commit with each of its producers' sides, and
    only those (SPEC v5.5 §17A steps 1 and 2), and register it in the policy store, all under the slot's lock. An order
    the store already holds as exactly this cut is not admitted or cut again: only what is missing locally is made, and
    a retired folder is never reopened. correction, a rejected request's successor, names its predecessor under
    "attempt_of" and is added to the work order record; a successor the store does not hold yet is cut only once
    require_verified_predecessor accepts predecessor_facts. Returns the request folder's path, made or not."""
    from dan.landing.wo_trees.cut import cut_task

    attempt_of = (correction or {}).get("attempt_of")
    producers = list(dict.fromkeys(depends_on or []))
    try:
        with feature_slot_lock(ports, parent, zone):
            found = ports.feature_policy.order(wo, store=ports.promotion_store)
            recut = False
            if not staff_as_orc:
                goal, done, recut = cut_task(ports, team, wo, goal, done)
            told = _told(found, wo, zone, parent, goal, done, attempt_of, producers)
            missing, folder = _standing(ports, team, found, zone, wo, recut, correction)
            if missing:
                _require_open(ports, team, wo, parent)
            if found is None:
                state = _admit(ports, team, zone, wo, parent, attempt_of)
                if attempt_of is not None:
                    require_verified_predecessor(ports, f"wo-cut {wo}", attempt_of, predecessor_facts, state)
            partners, sides = _sides(ports, team, wo, parent, producers) if folder else ([], [])
            if found is None:
                ports.feature_policy.cut(
                    wo, store=ports.promotion_store, group=zone, **told, at=stamp(ports.clock.now(), Stamp.UTC),
                    actor=ports.actor, parent=parent, depends_on=producers, attempt_of=attempt_of)
            if folder:
                fields = {"parent": parent, "dependencies": producers, "partners": partners, **(correction or {})}
                wo_cut_folder(ports, team, zone, wo, paths, None, goal, done, feature=fields, sides=sides)
            if missing:
                _record_child(ports, team, zone, wo, parent, producers, correction is not None)
    except PolicyFault as fault:
        refuse_feature(ports, f"wo-cut {wo}: {fault.outcome} {fault.detail}".rstrip(), fault.outcome)
    return team.root / "wo" / zone / wo


def _told(found, wo: str, zone: str, parent: str, goal: str | None, done: str | None, attempt_of: str | None,
          producers: list[str]) -> dict[str, str]:
    """The goal and done_when the policy store is told, the request's id for one a staff cut leaves out. Refuses an
    order found there that is not this cut."""
    told = {"goal": goal or wo, "done_when": done or wo}
    if found is not None:
        check_order_identity(found, wo, group=zone, parent=parent, **told, attempt_of=attempt_of,
                             dependencies=producers)
    return told


def _standing(ports: LandingPorts, team: Team, found, zone: str, wo: str, recut: bool,
              correction: dict | None) -> tuple[bool, bool]:
    """Whether wo's feature still lacks it and whether its folder is to be made. Refuses an id a feature already has and
    a folder that may not be cut. Local records count as this cut's own only for an order the store holds or a
    correction."""
    from dan.landing.wo_trees.cut import cut_zone

    ours = found is not None or correction is not None
    made, retired = _local(ports, team, zone, wo) if ours else (False, False)
    store = FeatureStore(ports, team)
    features = store.read(project=False)
    recorded = store.child(wo, features) is not None
    if found is None and not (recorded and (made or retired)):
        refuse_existing(ports, features, wo)
    missing = not (recorded or retired)
    folder = missing and not made
    if folder:
        cut_zone(ports, team, zone, wo, False, recut and ours)
    return missing, folder


def _local(ports: LandingPorts, team: Team, zone: str, wo: str) -> tuple[bool, bool]:
    """Whether wo's live record and folder are both there, and whether only its retired record is."""
    live = team.wo_file(wo)
    if ports.files.exists(live):
        return ports.files.exists(team.root / "wo" / zone / wo), False
    return False, ports.files.exists(live.with_suffix(".retired.json"))


def _require_open(ports: LandingPorts, team: Team, wo: str, parent: str) -> None:
    feature = FeatureStore(ports, team).read(project=False).get(parent)
    if feature is None or "landed" in feature:
        refuse_feature(ports, f"wo-cut {wo}: not-found: no open feature {parent}; cut it first with wo-cut {parent}")


def _admit(ports: LandingPorts, team: Team, zone: str, wo: str, parent: str, attempt_of: str | None) -> str | None:
    view = ports.feature_policy.feature(parent, store=ports.promotion_store)
    feature = FeatureStore(ports, team).read(project=False).get(parent, {"children": []})
    local = [child["id"] for child in feature["children"] if child["group"] == zone and child["id"] != wo]
    return admit_feature_slot(ports, f"wo-cut {wo}", view, zone, attempt_of, local)


def _sides(ports: LandingPorts, team: Team, wo: str, parent: str,
           producers: list[str]) -> tuple[list[str], list[str]]:
    """The partner words and commits of wo's producers, each at its current attempt."""
    feature = FeatureStore(ports, team).read()[parent]
    children = {child["id"]: child for child in feature["children"]}
    current = feature.get("current", {})
    check_producers(ports, f"wo-cut {wo}", children, current, wo, producers)
    partners, sides = [], []
    for name in dict.fromkeys(current.get(name, name) for name in producers):
        word = producer_word(ports, team, children[name])
        if word is None:
            refuse_feature(ports, f"wo-cut {wo}: side-unavailable: producer {name} has no commit ccwuji can merge "
                                  "that holds exactly its side's work", "side-unavailable")
        partners.append(f"{children[name]['group']}/{name}")
        sides.append(word)
    return partners, sides


def _record_child(ports: LandingPorts, team: Team, zone: str, wo: str, parent: str, producers: list[str],
                  corrected: bool) -> None:
    with FeatureStore(ports, team).edit() as features:
        features[parent]["children"].append(
            {"id": wo, "parent": parent, "group": zone, "state": "cut", "dependencies": producers,
             "unmet_dependencies": [], "cleanup_pending": False})
        if corrected:
            features[parent]["corrected"] = True
