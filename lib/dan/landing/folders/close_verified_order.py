from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp


def close_verified_order(ports: LandingPorts, *, order: str, zone: str, revision: str, zone_test_id: str | None,
                         ref: str, sha: str) -> bool:
    if not ref or not sha or sha != revision:
        return False
    evidence = (f"ref={ref}", f"sha={sha}", *([f"zone-test-id={zone_test_id}"] if zone_test_id else []))
    push_id = record_zone_policy_result(ports, order=order, name="push-verified", zone=zone, revision=revision,
                                        evidence=evidence)
    if not zone_test_id:
        return False
    stored = ports.promotion.stored_results(order, store=ports.promotion_store)
    if not _proven(stored, zone_test_id, push_id, zone, revision, evidence):
        return False
    ports.feature_policy.close(order, store=ports.promotion_store, at=stamp(ports.clock.now(), Stamp.UTC),
                               actor=ports.actor, evidence=(zone_test_id, push_id))
    return True


def _proven(stored, zone_test_id: str, push_id: str, zone: str, revision: str, evidence: tuple[str, ...]) -> bool:
    if stored.state != "results" or any(result.supersedes in (zone_test_id, push_id) for result in stored.results):
        return False
    tested = [result for result in stored.results if result.id == zone_test_id]
    pushed = [result for result in stored.results if result.id == push_id]
    if [(r.name, r.outcome, r.revision, r.scope) for r in tested] != [("zone-test", "pass", revision, zone)]:
        return False
    if [(r.name, r.outcome, r.revision, r.scope, r.evidence) for r in pushed] != [
            ("push-verified", "pass", revision, zone, evidence)]:
        return False
    return bool(tested[0].evidence) and all(tested[0].evidence)
