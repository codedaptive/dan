from collections.abc import Sequence

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts


def record_zone_order_test(ports: LandingPorts, *, order: str, zone: str, revision: str,
                           receipts: Sequence[str]) -> str | None:
    if not receipts or not all(receipts):
        return None
    actor = ports.env.get("CODETEAM_SESSION")
    if not actor or actor.strip() in ("", "?"):
        refuse_feature(ports, f"{order}: attribution-missing: zone-test-pass actor", "attribution-missing")
    return record_zone_policy_result(ports, order=order, name="zone-test", zone=zone, revision=revision,
                                     evidence=receipts, actor=actor)
