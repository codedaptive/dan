from __future__ import annotations

from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import die
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def cut_parent(ports: LandingPorts, team: Team, wo: str, goal: str | None, done: str | None) -> None:
    """Register a feature's parent order, which holds no folder (SPEC v5.5 §17A step 1), then record it. A zone's name
    is refused: it is a `wo-cut ZONE WO` without its WO."""
    if wo in team.zones or wo == "orc":
        die(ports, f"wo-cut {wo}: {wo} is a zone; name the work order: wo-cut {wo} WO")
    store = FeatureStore(ports, team)
    with store.edit() as features:
        if wo not in features:
            refuse_existing(ports, features, wo)
        if ports.files.exists(team.wo_file(wo)):
            die(ports, f"work order {wo} exists")
        try:
            _register(ports, wo, goal, done)
        except PolicyFault as fault:
            refuse_feature(ports, f"wo-cut {wo}: {fault.outcome}\n{fault.detail}".rstrip(), fault.outcome)
        features.setdefault(wo, {"parent": wo, "children": [], "dan": {"goal": goal, "done": done}})
    ports.emit(f"feature {wo}: cut, no folder")


def _register(ports: LandingPorts, wo: str, goal: str | None, done: str | None) -> None:
    """The parent's ccwko order, with no group and no parent. One already recorded under this id passes only as an
    exact replay."""
    goal = goal if goal and goal.strip() else f"staff work order {wo}"
    done_when = done if done and done.strip() else "not given"
    try:
        ports.feature_policy.cut(
            wo, store=ports.promotion_store, group=None, goal=goal, done_when=done_when,
            at=stamp(ports.clock.now(), Stamp.UTC), actor=ports.env.get("CODETEAM_SESSION") or "codeteam-land")
    except PolicyFault as fault:
        if fault.outcome != "record-exists":
            raise
        from dan.model.order_identity import OrderIdentity

        recorded = ports.feature_policy.order(wo, store=ports.promotion_store)
        refusal = f"wo-cut {wo}: record-exists: parent {wo}"
        if recorded is None:
            refuse_feature(ports, f"{refusal} has no order to read back", fault.outcome)
        differing = OrderIdentity(wo, None, None, goal, done_when, None, ()).differences(recorded)
        if differing:
            refuse_feature(ports, f"{refusal} differs in {', '.join(differing)}", fault.outcome)
