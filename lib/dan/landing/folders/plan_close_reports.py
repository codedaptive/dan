from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.read_close_history import read_close_history
from dan.model.files import FilePath
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts

_SAVED = {"join": ("revision", "set"), "zone-test-pass": ("revision",), "push-verified": ("pushed", "remote")}
_CARRIED = {**_SAVED, "zone-test-pass": ("revision", "outcome")}


def plan_close_reports(ports: LandingPorts, *, order: str, store: FilePath | None,
                       facts: Mapping[str, Mapping | None], missing: Sequence[str] = (),
                       prior_join_receipts: Sequence[Mapping] = ()) -> Callable[[], None]:
    """Check order's lifecycle history against the saved receipts in facts, writing nothing, and return the call that
    reports the facts the history lacks, and a later join over the one history took from prior_join_receipts. Refuses
    (exit 3) proof-unavailable naming every missing item, proof-mismatch, or attribution-missing naming every receipt
    time or session not saved; the returned call refuses already-joined when that later join is refused."""
    unavailable, history = list(missing), ()
    try:
        history = read_close_history(ports, order=order, store=store)
    except PolicyFault as fault:
        unavailable.append(f"history ({fault.outcome})")
    present = {fact.kind for fact in history}
    unavailable += [kind for kind, fields in _SAVED.items()
                    if not _complete(facts.get(kind), fields[:1] if kind in present else fields)]
    if unavailable:
        refuse_feature(ports, f"{order}: proof-unavailable: {', '.join(unavailable)}", "proof-unavailable")
    recorded = _recorded(ports, order, history)
    expected = {**facts, "zone-test-pass": {**facts["zone-test-pass"], "outcome": "passed"}}
    earlier = _rejoined_from(recorded, facts, prior_join_receipts)
    for kind, values in ({} if earlier else recorded).items():
        for name, value in values.items():
            if expected[kind].get(name) not in (None, value):
                _mismatch(ports, order, f"{kind} {name}: saved {expected[kind][name]}, history {value}")
    _require_attribution(ports, order, {**facts, **({"prior join": earlier} if earlier else {})})

    def report() -> None:
        policy = ports.feature_policy
        if earlier or "join" not in recorded:
            joined = facts["join"]
            try:
                policy.report_join(order, store=store, at=joined["at"], actor=joined["actor"],
                                   revision=joined["revision"], set=joined["set"])
            except PolicyFault as fault:
                if not earlier or fault.outcome != "already-joined":
                    raise
                refuse_feature(ports, f"{order}: already-joined: history joined {earlier['revision']}, latest receipt "
                                      f"{joined['revision']}; held for a numbered correction", "already-joined")
        if "zone-test-pass" not in recorded:
            tested = facts["zone-test-pass"]
            policy.report_zone_test(order, store=store, at=tested["at"], actor=tested["actor"],
                                    revision=tested["revision"])
        if "push-verified" not in recorded:
            pushed = facts["push-verified"]
            policy.report_push_verified(order, store=store, at=pushed["at"], actor=pushed["actor"],
                                        pushed=pushed["pushed"], remote=pushed["remote"])

    return report


def _complete(fact: Mapping | None, fields: tuple[str, ...]) -> bool:
    return bool(fact) and bool(fact.get(fields[0])) and all(name in fact for name in fields)


def _recorded(ports: LandingPorts, order: str, history: tuple) -> dict[str, dict]:
    """Each recorded kind's known values. A repeat that disagrees, or a kind first recorded out of order or without an
    earlier one, refuses."""
    recorded: dict[str, dict] = {}
    for fact in history:
        values = recorded.setdefault(fact.kind, {})
        for name in _CARRIED[fact.kind]:
            value = getattr(fact, name, None)
            if value is not None and values.setdefault(name, value) != value:
                _mismatch(ports, order, f"{fact.kind} {name}: history {values[name]} and {value}")
    for kind, due in zip(recorded, _CARRIED):
        if kind != due:
            _mismatch(ports, order, f"history has {kind} where {due} belongs")
    return recorded


def _rejoined_from(recorded: Mapping[str, Mapping], facts: Mapping[str, Mapping],
                   prior_join_receipts: Sequence[Mapping]) -> Mapping | None:
    """The earlier join receipt behind history's only fact, when a later join at another revision is the one tested and
    pushed; else None."""
    held, latest = recorded.get("join"), facts["join"]
    if list(recorded) != ["join"] or latest["revision"] == held["revision"] or "set" not in latest:
        return None
    if not latest["revision"] == facts["zone-test-pass"]["revision"] == facts["push-verified"]["pushed"]:
        return None
    return next((prior for prior in reversed(prior_join_receipts)
                 if all(prior.get(name) == value for name, value in held.items())), None)


def _require_attribution(ports: LandingPorts, order: str, receipts: Mapping[str, Mapping]) -> None:
    lacking = [f"{kind} {name}" for kind, receipt in receipts.items() for name in ("at", "actor")
               if receipt.get(name) in (None, "", "?")]
    if lacking:
        refuse_feature(ports, f"{order}: attribution-missing: {', '.join(lacking)}", "attribution-missing")


def _mismatch(ports: LandingPorts, order: str, what: str) -> None:
    refuse_feature(ports, f"{order}: proof-mismatch: {what}", "proof-mismatch")
