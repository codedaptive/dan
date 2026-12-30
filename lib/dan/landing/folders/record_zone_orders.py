from __future__ import annotations

from collections.abc import Callable
from functools import partial

from dan.landing.folders.close_verified_order import close_verified_order
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_zone_orders(ports: LandingPorts, team: Team, zone: str, commit: str,
                       held: list[dict]) -> Callable[[str, str, str], bool]:
    """Record the zone-test result at commit of each request in held and return may_remove(wo, ref, sha), to ask once
    the push of commit has read back. It records push-verified, with or without a zone-test result, and is True only
    when the request's order then closes (close_verified_order). A missing order, receipt or readback says why on
    stderr and is False: the request is held."""
    receipts = _receipts(ports, team, zone, commit) if held else []
    tests = {rec["wo"]: _record_test(ports, rec["wo"], zone, commit, receipts) for rec in held}
    return partial(_may_remove, ports, zone, commit, tests)


def _receipts(ports: LandingPorts, team: Team, zone: str, commit: str) -> list[str]:
    """The receipts of the zone's latest ZIT row at exactly commit; none when that row failed or names none."""
    row = next((row for row in reversed(read_landing_rows(team, ports=ports))
                if row.get("commit") == commit and zit_verdict(row, zone) is not None), None)
    return row.get("result_ids", []) if row and zit_verdict(row, zone) else []


def _record_test(ports: LandingPorts, wo: str, zone: str, commit: str, receipts: list[str]) -> str | None:
    try:
        return record_zone_order_test(ports, order=wo, zone=zone, revision=commit, receipts=receipts)
    except (PolicyFault, AttributeError) as error:
        ports.emit(f"zone-test not recorded for {wo}: {error} {getattr(error, 'detail', '')}".rstrip(),
                   file=ports.stderr())
        return None


def _may_remove(ports: LandingPorts, zone: str, commit: str, tests: dict[str, str | None], wo: str, ref: str,
                sha: str) -> bool:
    try:
        if close_verified_order(ports, order=wo, zone=zone, revision=commit, zone_test_id=tests[wo], ref=ref, sha=sha):
            return True
        reason = (f"zone-test and push-verified did not both read back as passing at {commit}" if tests[wo]
                  else f"no zone-test result recorded at {commit}")
    except (PolicyFault, AttributeError) as error:
        reason = f"{error} {getattr(error, 'detail', '')}".rstrip()
    ports.emit(f"held {wo}: order not closed: {reason}", file=ports.stderr())
    return False
