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
    goal, done_when, dependencies and attempt_of, all from trusted records), state, its order_state, is closed, and
    the evidence ids the policy store's close_evidence reads from its close are two distinct stored results: a zone-test
    and a push-verified, both standing passes of the group at one revision. No other stored result stands in for them.
    A withdrawn predecessor is refused predecessor-not-closed, and a PolicyFault from close_evidence by its outcome."""
    if "attempt_of" not in facts:
        _refuse(ports, what, f"the attempt_of link of {predecessor} is not established")
    found = ports.feature_policy.order(predecessor, store=ports.promotion_store)
    if found is None:
        _refuse(ports, what, f"{predecessor} has no policy order")
    try:
        check_order_identity(found, predecessor, **facts)
    except PolicyFault as fault:
        _refuse(ports, what, fault.detail)
    if state == "withdrawn":
        refuse_feature(ports, f"{what}: predecessor-not-closed: {predecessor} is withdrawn; refer this part to the "
                              "Designer, who retires it or authorizes a new request", "predecessor-not-closed")
    if state != "closed":
        _refuse(ports, what, f"order_state of {predecessor} is {state or 'unavailable'}, not closed")
    closing_ids = _close_evidence(ports, what, predecessor)
    _check_closing_pair(ports, what, predecessor, facts["group"],
                        _closing_results(ports, what, predecessor, closing_ids), closing_ids)


def _close_evidence(ports: LandingPorts, what: str, predecessor: str) -> tuple[str, ...]:
    read = getattr(ports.feature_policy, "close_evidence", None)
    if read is None:
        _refuse(ports, what, f"the close evidence of {predecessor} cannot be read back")
    try:
        return read(predecessor, store=ports.promotion_store)
    except PolicyFault as fault:
        refuse_feature(ports, f"{what}: {fault.outcome}: close evidence of {predecessor} {fault.detail}".rstrip(),
                       fault.outcome)


def _closing_results(ports: LandingPorts, what: str, predecessor: str,
                     closing_ids: Sequence[str] | None) -> Sequence[PolicyResult]:
    if closing_ids is None or len(closing_ids) != 2 or len(set(closing_ids)) != 2 or not all(closing_ids):
        _refuse(ports, what, f"the closing ids of {predecessor} are "
                             f"{', '.join(closing_ids or ()) or 'not established'}, not two distinct ids")
    stored = ports.promotion.stored_results(predecessor, store=ports.promotion_store)
    if stored.state != "results":
        _refuse(ports, what, f"{predecessor} stored results are {stored.state}")
    return stored.results


def _check_closing_pair(ports: LandingPorts, what: str, predecessor: str, group: str,
                        results: Sequence[PolicyResult], closing_ids: Sequence[str]) -> None:
    pair = {}
    for closing_id in closing_ids:
        result = _standing_pass(ports, what, predecessor, group, results, closing_id)
        if result.name not in ("zone-test", "push-verified") or result.name in pair:
            _refuse(ports, what, f"closing id {closing_id} of {predecessor} is a {result.name} result, not the one "
                                 "zone-test or push-verified its close needs")
        pair[result.name] = result
    push = pair["push-verified"]
    if push.revision != pair["zone-test"].revision:
        _refuse(ports, what, f"closing id {push.id} of {predecessor} is not at the zone-test's revision")


def _standing_pass(ports: LandingPorts, what: str, predecessor: str, group: str, results: Sequence[PolicyResult],
                   closing_id: str) -> PolicyResult:
    found = [result for result in results if result.id == closing_id]
    if len(found) != 1:
        _refuse(ports, what, f"closing id {closing_id} of {predecessor} names {len(found)} stored results, not one")
    result = found[0]
    superseded = closing_id in {other.supersedes for other in results}
    if superseded or not result.revision or (result.outcome, result.scope) != ("pass", group):
        _refuse(ports, what, f"closing id {closing_id} of {predecessor} is not a standing {group} pass at a revision")
    return result


def _refuse(ports: LandingPorts, what: str, reason: str) -> NoReturn:
    refuse_feature(ports, f"{what}: predecessor-unverified: {reason}", "predecessor-unverified")
