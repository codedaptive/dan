from collections.abc import Sequence

from dan.landing.folders.record_zone_policy_result import record_zone_policy_result
from dan.ports.landing import LandingPorts


def record_zone_order_test(ports: LandingPorts, *, order: str, zone: str, revision: str,
                           receipts: Sequence[str]) -> str | None:
    if not receipts or not all(receipts):
        return None
    return record_zone_policy_result(ports, order=order, name="zone-test", zone=zone, revision=revision,
                                     evidence=receipts)
