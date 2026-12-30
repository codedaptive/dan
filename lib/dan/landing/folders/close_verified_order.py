from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp


def close_verified_order(ports: LandingPorts, *, order: str, zone: str, revision: str, zone_test_id: str | None,
                         ref: str, sha: str) -> bool:
    if not ref or not sha or sha != revision:
        return False
    evidence = (f"ref={ref}", f"sha={sha}")
    previous = None
    if zone_test_id:
        before = ports.promotion.stored_results(order, store=ports.promotion_store)
        standing = _standing_links(before, zone)
        if before.state not in ("results", "empty") or len(standing) > 1:
            return False
        previous = next(iter(standing), None)
        evidence += (f"zone-test-id={zone_test_id}",)
    push_id = record_zone_policy_result(ports, order=order, name="push-verified", zone=zone, revision=revision,
                                        evidence=evidence, supersedes=previous)
    if not zone_test_id:
        return False
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    if not _proven(stored, zone_test_id, push_id, zone, revision, evidence, previous):
        return False
    ports.feature_policy.close(order, store=ports.promotion_store, at=stamp(ports.clock.now(), Stamp.UTC),
                               actor=ports.actor, evidence=(zone_test_id, push_id))
    return True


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
