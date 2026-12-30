from collections.abc import Sequence

from dan.landing.folders.zone_policy_result_id import zone_policy_result_id
from dan.model.policy_result import PolicyResult
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp


def record_zone_policy_result(ports: LandingPorts, *, order: str, name: str, zone: str, revision: str,
                              evidence: Sequence[str], supersedes: str | None = None, actor: str | None = None,
                              result_id: str | None = None) -> str:
    result = PolicyResult(zone_policy_result_id(name) if result_id is None else result_id, name, "pass", revision, zone,
                          stamp(ports.clock.now(), Stamp.UTC), actor if actor is not None else ports.actor,
                          tuple(evidence), supersedes)
    ports.promotion.record_result(order, result, store=ports.promotion_store)
    return result.id
