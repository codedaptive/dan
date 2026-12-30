from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from functools import partial
from hashlib import sha256

from dan.landing.folders.finish_zone_order import finish_zone_order
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.landing.moves.locks import file_lock
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_zone_orders(ports: LandingPorts, team: Team, zone: str, commit: str,
                       held: list[dict]) -> Callable[[dict, str, str, Callable[[], None]], str | None]:
    """Record the zone-test result at commit of each request in held that has no saved close proof and whose
    order_state is open, and return finish(rec, ref, sha, remove), to ask once the push of commit has read back.
    Under the order's lock it reads the record and state again and returns finish_zone_order's outcome. None means
    the request is held, with the reason on stderr."""
    receipts = _receipts(ports, team, zone, commit) if held else []
    tests = {rec["wo"]: _record_test(ports, rec["wo"], zone, commit, receipts)
             for rec in held if "verified_close" not in rec and _is_open(ports, rec["wo"])}
    return partial(_finish, ports, team, zone, commit, tests)


def _is_open(ports: LandingPorts, wo: str) -> bool:
    with suppress(PolicyFault, AttributeError):
        return ports.feature_policy.order_state(wo, store=ports.promotion_store) == "open"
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


def _finish(ports: LandingPorts, team: Team, zone: str, commit: str, tests: dict[str, str | None], rec: dict,
            ref: str, sha: str, remove: Callable[[], None]) -> str | None:
    wo = rec["wo"]
    try:
        with _order_lock(ports, wo):
            if not ports.files.exists(team.wo_file(wo)):
                return None
            rec.update(team.wo(wo))
            state = ports.feature_policy.order_state(wo, store=ports.promotion_store)
            outcome = finish_zone_order(ports, team, rec, zone=zone, revision=commit, zone_test_id=tests.get(wo),
                                        ref=ref, sha=sha, state=state, remove=remove)
    except (PolicyFault, AttributeError, OSError, ImportError) as error:
        ports.emit(f"held {wo}: order not finished: {error} {getattr(error, 'detail', '')}".rstrip(),
                   file=ports.stderr())
        return None
    if not outcome:
        proven = tests.get(wo) or rec.get("verified_close")
        ports.emit(_held_line(wo, state, commit, bool(proven)), file=ports.stderr())
    return outcome


def _held_line(wo: str, state: str | None, commit: str, tested: bool) -> str:
    if state in ("closed", "withdrawn"):
        return kept_line(wo, f"order already {state}, no close started")
    if state != "open":
        return f"held {wo}: order_state is {state or 'unavailable'}, no close started"
    reason = (f"no passing proof pair was finished at {commit}" if tested
              else f"no zone-test result recorded at {commit}")
    return f"held {wo}: order not closed: {reason}"


@contextmanager
def _order_lock(ports: LandingPorts, wo: str) -> Iterator[None]:
    """One exclusive lock per (policy store, order), beside the resolved store, shared by every process closing it."""
    store = ports.files.resolve(ports.promotion_store)
    ports.files.ensure_folder(store.parent)
    with file_lock(ports, store.parent / f"{store.name}.order-{sha256(wo.encode()).hexdigest()}.lock"):
        yield
