from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from hashlib import sha256

from dan.landing.folders.close_verified_order import close_verified_order
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.landing.moves.locks import file_lock
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_zone_orders(ports: LandingPorts, team: Team, zone: str, commit: str,
                       held: list[dict]) -> Callable[[str, str, str], bool]:
    """Record the zone-test result at commit of each request in held whose order_state is open, and return
    may_remove(wo, ref, sha), to ask once the push of commit has read back. Under the order's lock it reads the state
    again and, for an order still open, records push-verified, with or without a zone-test result, and is True only
    when the order then closes (close_verified_order). A closed or withdrawn order gets no result and no close. Such
    an order, and a missing state, order, receipt or readback, says why on stderr and is False: the request is held."""
    receipts = _receipts(ports, team, zone, commit) if held else []
    tests = {rec["wo"]: _record_test(ports, rec["wo"], zone, commit, receipts)
             for rec in held if _is_open(ports, rec["wo"])}
    return partial(_may_remove, ports, zone, commit, tests)


def _is_open(ports: LandingPorts, wo: str) -> bool:
    try:
        state = ports.feature_policy.order_state(wo, store=ports.promotion_store)
    except (PolicyFault, AttributeError) as error:
        ports.emit(f"held {wo}: order_state unreadable: {error} {getattr(error, 'detail', '')}".rstrip(),
                   file=ports.stderr())
        return False
    if state == "open":
        return True
    line = (kept_line(wo, f"order already {state}, no close started") if state in ("closed", "withdrawn")
            else f"held {wo}: order_state is {state or 'unavailable'}, no close started")
    ports.emit(line, file=ports.stderr())
    return False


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
    if wo not in tests:
        return False
    try:
        with _order_lock(ports, wo):
            if not _is_open(ports, wo):
                return False
            if close_verified_order(ports, order=wo, zone=zone, revision=commit, zone_test_id=tests[wo], ref=ref,
                                    sha=sha):
                return True
        reason = (f"zone-test and push-verified did not both read back as passing at {commit}" if tests[wo]
                  else f"no zone-test result recorded at {commit}")
    except (PolicyFault, AttributeError, OSError) as error:
        reason = f"{error} {getattr(error, 'detail', '')}".rstrip()
    ports.emit(f"held {wo}: order not closed: {reason}", file=ports.stderr())
    return False


@contextmanager
def _order_lock(ports: LandingPorts, wo: str) -> Iterator[None]:
    """One exclusive lock per (policy store, order), beside the resolved store, shared by every process closing it."""
    store = ports.files.resolve(ports.promotion_store)
    ports.files.ensure_folder(store.parent)
    with file_lock(ports, store.parent / f"{store.name}.order-{sha256(wo.encode()).hexdigest()}.lock"):
        yield
