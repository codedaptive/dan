from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp

if TYPE_CHECKING:
    from dan.model.close_disposition import CloseDisposition


def close_verified_order(ports: LandingPorts, *, order: str, zone: str, revision: str, zone_test_id: str | None,
                         ref: str, sha: str, disposition_for: Callable[[tuple[str, str]], CloseDisposition],
                         closing_ids: tuple[str, str] | None = None) -> bool:
    if not ref or not sha or sha != revision:
        return False
    evidence = (f"ref={ref}", f"sha={sha}")
    if zone_test_id:
        evidence += (f"zone-test-id={zone_test_id}",)
    pair = (_record_push(ports, order, zone, revision, zone_test_id, evidence) if closing_ids is None
            else _stored_pair(ports, order, zone, revision, zone_test_id, evidence, closing_ids))
    if pair is None:
        return False
    disposition = disposition_for(pair)
    ports.feature_policy.close(order, store=ports.promotion_store, at=stamp(ports.clock.now(), Stamp.UTC),
                               actor=ports.actor, evidence=pair, disposition=disposition)
    return True


def _record_push(ports: LandingPorts, order: str, zone: str, revision: str, zone_test_id: str | None,
                 evidence: tuple[str, ...]) -> tuple[str, str] | None:
    previous = None
    if zone_test_id:
        before = ports.promotion.stored_results(order, store=ports.promotion_store)
        standing = _standing_links(before, zone)
        if before.state not in ("results", "empty") or len(standing) > 1:
            return None
        previous = next(iter(standing), None)
    push_id = record_zone_policy_result(ports, order=order, name="push-verified", zone=zone, revision=revision,
                                        evidence=evidence, supersedes=previous)
    if not zone_test_id:
        return None
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    proven = _proven(stored, zone_test_id, push_id, zone, revision, evidence, previous)
    return (zone_test_id, push_id) if proven else None


def _stored_pair(ports: LandingPorts, order: str, zone: str, revision: str, zone_test_id: str | None,
                 evidence: tuple[str, ...], closing_ids: tuple[str, str]) -> tuple[str, str] | None:
    tested_id, push_id = closing_ids
    if not zone_test_id or tested_id != zone_test_id:
        return None
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    previous = next((result.supersedes for result in stored.results if result.id == push_id), None)
    proven = _proven(stored, zone_test_id, push_id, zone, revision, evidence, previous)
    return (zone_test_id, push_id) if proven else None


def _standing_links(stored, zone: str) -> list[str]:
    superseded = {result.supersedes for result in stored.results}
    return [result.id for result in stored.results
            if (result.name, result.scope) == ("push-verified", zone) and result.id not in superseded
            and any(item.startswith("zone-test-id=") for item in result.evidence)]


def _proven(stored, zone_test_id: str, push_id: str, zone: str, revision: str, evidence: tuple[str, ...],
            previous: str | None) -> bool:
    if stored.state != "results" or any(result.supersedes in (zone_test_id, push_id) for result in stored.results):
        return False
    tested = [result for result in stored.results if result.id == zone_test_id]
    pushed = [result for result in stored.results if result.id == push_id]
    if [(r.name, r.outcome, r.revision, r.scope) for r in tested] != [("zone-test", "pass", revision, zone)]:
        return False
    if [(r.name, r.outcome, r.revision, r.scope, r.evidence, r.supersedes) for r in pushed] != [
            ("push-verified", "pass", revision, zone, evidence, previous)]:
        return False
    return bool(tested[0].evidence) and all(tested[0].evidence)
