from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from functools import partial
from typing import TYPE_CHECKING

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.close_facts import close_facts
from dan.landing.folders.plan_close_reports import plan_close_reports
from dan.landing.folders.proof_gaps import proof_gaps
from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp

if TYPE_CHECKING:
    from dan.model.close_disposition import CloseDisposition


def close_verified_order(ports: LandingPorts, *, order: str, zone: str, revision: str, zone_test_id: str | None,
                         ref: str, sha: str, join_receipt: Mapping | None,
                         disposition_for: Callable[[tuple[str, str]], CloseDisposition],
                         save_proof: Callable[[tuple[str, str]], None] | None = None,
                         closing_ids: tuple[str, str] | None = None, push_readback: Mapping | None = None,
                         pending_push_id: str | None = None, prior_join_receipts: Sequence[Mapping] = (),
                         defer: Callable[[Callable[[], None]], None] | None = None) -> bool:
    """Prove order's zone-test and push-verified pair, save it with save_proof, report the missing lifecycle facts, then
    close as disposition_for says. closing_ids replays that saved pair and records no result; pending_push_id is the
    push result id reserved for this close, reused when stored and else recorded. defer takes the reports and close to
    run later. False for a pair that is not current and passing; missing or wrong proof refuses (exit 3)."""
    facts_for = partial(close_facts, revision=revision, ref=ref, sha=sha, join_receipt=join_receipt,
                        push_readback=push_readback, prior_join_receipts=prior_join_receipts)
    readback = {"ref": ref, "sha": sha}
    if ports.promotion_store is None:
        plan_close_reports(ports, order=order, store=None, missing=("order store",), **facts_for((), None)[0])
    proven = (_fresh_pair(ports, order, zone, revision, zone_test_id, readback, facts_for, pending_push_id)
              if closing_ids is None
              else _saved_pair(ports, order, zone, revision, zone_test_id, readback, facts_for, closing_ids))
    if proven is None:
        return False
    pair, report = proven
    if save_proof:
        save_proof(pair)

    def complete() -> None:
        report()
        disposition = disposition_for(pair)
        ports.feature_policy.close(order, store=ports.promotion_store, at=stamp(ports.clock.now(), Stamp.UTC),
                                   actor=ports.actor, evidence=pair, disposition=disposition)

    if defer:
        defer(complete)
    else:
        complete()
    return True


def _fresh_pair(ports: LandingPorts, order: str, zone: str, revision: str, zone_test_id: str | None,
                readback: dict, facts_for: Callable, pending_push_id: str | None
                ) -> tuple[tuple[str, str], Callable[[], None]] | None:
    before = ports.promotion.stored_results(order, store=ports.promotion_store)
    if any(result.id == pending_push_id for result in before.results):
        return _saved_pair(ports, order, zone, revision, zone_test_id, readback, facts_for,
                           (zone_test_id, pending_push_id))
    missing, conflicts = proof_gaps(before.results, (zone_test_id, None), revision, readback)
    if not zone_test_id:
        missing.append("zone-test id")
    report = _plan(ports, order, facts_for(before.results, zone_test_id), missing, conflicts)
    standing = _standing_links(before, zone)
    if before.state not in ("results", "empty") or len(standing) > 1:
        return None
    previous = next(iter(standing), None)
    evidence = _evidence(readback, zone_test_id)
    push_id = record_zone_policy_result(ports, order=order, name="push-verified", zone=zone, revision=revision,
                                        evidence=evidence, supersedes=previous, result_id=pending_push_id)
    pair = (zone_test_id, push_id)
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    missing, conflicts = proof_gaps(stored.results, pair, revision, readback)
    if missing:
        refuse_feature(ports, f"{order}: proof-unavailable: {', '.join(missing)}", "proof-unavailable")
    if conflicts:
        _refuse_conflicts(ports, order, conflicts)
    return (pair, report) if _proven(stored, pair, zone, revision, evidence, previous) else None


def _saved_pair(ports: LandingPorts, order: str, zone: str, revision: str, zone_test_id: str | None,
                readback: dict, facts_for: Callable, pair: tuple[str, str]
                ) -> tuple[tuple[str, str], Callable[[], None]] | None:
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    report = _plan(ports, order, facts_for(stored.results, pair[0]),
                   *proof_gaps(stored.results, pair, revision, readback))
    if not zone_test_id or pair[0] != zone_test_id:
        return None
    return (pair, report) if saved_pair_proven(stored, pair, zone, revision, readback) else None


def saved_pair_proven(stored, pair: tuple[str, str], zone: str, revision: str, readback: dict) -> bool:
    """Whether the saved pair is zone's current passing zone-test and push-verified pair at revision, with its receipt
    and exactly the saved ref and SHA."""
    previous = next((result.supersedes for result in stored.results if result.id == pair[1]), None)
    return (proof_gaps(stored.results, pair, revision, readback) == ([], [])
            and _proven(stored, pair, zone, revision, _evidence(readback, pair[0]), previous))


def _plan(ports: LandingPorts, order: str, receipts: tuple, missing: list[str], conflicts: list[str]) -> Callable:
    saved, missing, conflicts = receipts[0], missing + receipts[1], conflicts + receipts[2]
    if conflicts and not missing:
        _refuse_conflicts(ports, order, conflicts)
    return plan_close_reports(ports, order=order, store=ports.promotion_store, missing=missing, **saved)


def _refuse_conflicts(ports: LandingPorts, order: str, conflicts: list[str]) -> None:
    refuse_feature(ports, f"{order}: proof-mismatch: {'; '.join(conflicts)}", "proof-mismatch")


def _evidence(readback: dict, zone_test_id: str) -> tuple[str, ...]:
    return (f"ref={readback['ref']}", f"sha={readback['sha']}", f"zone-test-id={zone_test_id}")


def _standing_links(stored, zone: str) -> list[str]:
    superseded = {result.supersedes for result in stored.results}
    return [result.id for result in stored.results
            if (result.name, result.scope) == ("push-verified", zone) and result.id not in superseded
            and any(item.startswith("zone-test-id=") for item in result.evidence)]


def _proven(stored, pair: tuple[str, str], zone: str, revision: str, evidence: tuple[str, ...],
            previous: str | None) -> bool:
    zone_test_id, push_id = pair
    if stored.state != "results" or any(result.supersedes in pair for result in stored.results):
        return False
    tested = [result for result in stored.results if result.id == zone_test_id]
    pushed = [result for result in stored.results if result.id == push_id]
    if [(r.name, r.outcome, r.revision, r.scope) for r in tested] != [("zone-test", "pass", revision, zone)]:
        return False
    return [(r.name, r.outcome, r.revision, r.scope, r.evidence, r.supersedes) for r in pushed] == [
        ("push-verified", "pass", revision, zone, evidence, previous)]
