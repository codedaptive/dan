from collections.abc import Sequence
from uuid import uuid4

from dan.model.policy_result import PolicyResult
from dan.ports.landing import LandingPorts
from dan.timefmt.stamp import Stamp, stamp


def record_zone_policy_result(ports: LandingPorts, *, order: str, name: str, zone: str, revision: str,
                              evidence: Sequence[str], supersedes: str | None = None) -> str:
    result = PolicyResult(f"{name}-{uuid4().hex[:12]}", name, "pass", revision, zone,
                          stamp(ports.clock.now(), Stamp.UTC), ports.actor, tuple(evidence), supersedes)
    ports.promotion.record_result(order, result, store=ports.promotion_store)
    return result.id
