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
                       facts: Mapping[str, Mapping | None], missing: Sequence[str] = ()) -> Callable[[], None]:
    """Check order's lifecycle history against the saved receipts in facts, writing nothing, and return the call that
    reports the facts the history lacks. Refuses (exit 3) proof-unavailable naming every missing item, or
    proof-mismatch."""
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
    for kind, values in recorded.items():
        for name, value in values.items():
            if expected[kind].get(name) not in (None, value):
                _mismatch(ports, order, f"{kind} {name}: saved {expected[kind][name]}, history {value}")

    def report() -> None:
        policy = ports.feature_policy
        if "join" not in recorded:
            policy.report_join(order, store=store, revision=facts["join"]["revision"], set=facts["join"]["set"])
        if "zone-test-pass" not in recorded:
            policy.report_zone_test(order, store=store, revision=facts["zone-test-pass"]["revision"])
        if "push-verified" not in recorded:
            pushed = facts["push-verified"]
            policy.report_push_verified(order, store=store, pushed=pushed["pushed"], remote=pushed["remote"])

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


def _mismatch(ports: LandingPorts, order: str, what: str) -> None:
    refuse_feature(ports, f"{order}: proof-mismatch: {what}", "proof-mismatch")
