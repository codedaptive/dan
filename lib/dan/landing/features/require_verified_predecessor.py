from __future__ import annotations

from collections.abc import Sequence
from typing import NoReturn

from dan.landing.features.check_order_identity import check_order_identity
from dan.landing.features.refuse_feature import refuse_feature
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.ports.landing import LandingPorts


def require_verified_predecessor(ports: LandingPorts, what: str, predecessor: str, facts: dict,
                                 state: str | None) -> None:
    """Refuse (predecessor-unverified) unless the policy store's order predecessor is exactly facts (group, parent,
    goal, done_when, dependencies and attempt_of, all from trusted records) and state, its order_state, is closed with
    one unsuperseded passing pair stored: a push-verified naming its ref, its sha and the zone-test-id of a zone-test
    that holds receipts, both at that sha. A withdrawn predecessor of a feature child needs only the identity."""
    if "attempt_of" not in facts:
        _refuse(ports, what, f"the attempt_of link of {predecessor} is not established")
    found = ports.feature_policy.order(predecessor, store=ports.promotion_store)
    if found is None:
        _refuse(ports, what, f"{predecessor} has no policy order")
    try:
        check_order_identity(found, predecessor, **facts)
    except PolicyFault as fault:
        _refuse(ports, what, fault.detail)
    if state == "withdrawn" and facts["parent"] is not None:
        return
    if state != "closed":
        _refuse(ports, what, f"order_state of {predecessor} is {state or 'unavailable'}, not closed")
    stored = ports.promotion.stored_results(predecessor, store=ports.promotion_store)
    if stored.state != "results":
        _refuse(ports, what, f"{predecessor} stored results are {stored.state}")
    if (pairs := _count_pairs(stored.results, facts["group"])) != 1:
        _refuse(ports, what, f"{predecessor} holds {pairs} passing zone-test and push-verified pairs, not one")


def _count_pairs(results: Sequence[PolicyResult], group: str) -> int:
    if len({result.id for result in results}) != len(results):
        return 0
    superseded = {result.supersedes for result in results}
    standing = [result for result in results if result.id not in superseded and result.revision
                and (result.outcome, result.scope) == ("pass", group)]
    tests = {(f"zone-test-id={result.id}", result.revision) for result in standing
             if result.name == "zone-test" and result.evidence and all(result.evidence)}
    count = 0
    for push in standing:
        named = [item for item in push.evidence if item.startswith("zone-test-id=")]
        count += (push.name == "push-verified" and len(named) == 1 and (named[0], push.revision) in tests
                  and f"sha={push.revision}" in push.evidence
                  and any(item.startswith("ref=") and item != "ref=" for item in push.evidence))
    return count


def _refuse(ports: LandingPorts, what: str, reason: str) -> NoReturn:
    refuse_feature(ports, f"{what}: predecessor-unverified: {reason}", "predecessor-unverified")
