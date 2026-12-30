from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from functools import partial
from pathlib import Path

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.finish_zone_order import finish_zone_order
from dan.landing.folders.has_zone_readback import has_zone_readback
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.require_fresh_close_history import require_fresh_close_history
from dan.landing.folders.zone_order_close import ZoneOrderClose
from dan.landing.folders.zone_policy_result_id import zone_policy_result_id
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


@contextmanager
def record_zone_orders(close: ZoneOrderClose, commit: str, held: list[dict]) -> Iterator[Callable[[str, str], None]]:
    """Preflight the whole batch before writing any test results. Hold its locks through readback and close."""
    ports, team, zone = close.ports, close.team, close.zone
    if not held or not getattr(ports, "promotion_store", None):
        for rec in held:
            ports.emit(kept_line(rec["wo"], "no order store configured"), file=ports.stderr())
        yield partial(_finish, close, commit, [])
        return
    with ExitStack() as locks:
        receipts = _receipts(ports, team, zone, commit)
        orders, candidates = _preflight(close, locks, held, receipts)
        tested = []
        for rec in orders:
            with close.independent():
                tested.append((rec, _record_test(ports, rec["wo"], zone, commit, receipts)))
        if candidates and not tested and close.refusal:
            raise close.refusal
        yield partial(_finish, close, commit, tested)


def _preflight(close: ZoneOrderClose, locks: ExitStack, held: list[dict], receipts: list[str]) -> tuple[list[dict], int]:
    ports, orders, candidates = close.ports, [], len(held)
    for wo in sorted(rec["wo"] for rec in held):
        with close.independent():
            rec = locks.enter_context(close.locked(wo))
            if "joined" not in rec or has_zone_readback(rec):
                refuse_feature(ports, f"proof-mismatch {wo}: joined record changed", "proof-mismatch")
            state = close.state(wo)
            if state != "open":
                ports.emit(kept_line(wo, f"order {state}, no close started"), file=ports.stderr())
                candidates -= 1
                continue
            _require_receipts(ports, rec, receipts)
            try:
                require_fresh_close_history(ports, order=wo)
            except AttributeError as error:
                refuse_feature(ports, f"proof-unavailable {wo}: history: {error}", "proof-unavailable")
            _require_join_attribution(ports, wo, rec["join_receipt"])
            orders.append(rec)
    return orders, candidates


def _require_join_attribution(ports: LandingPorts, wo: str, join: dict) -> None:
    missing = [f"join {key}" for key in ("at", "actor") if not _text(join.get(key)) or join[key].strip() == "?"]
    if missing:
        refuse_feature(ports, f"{wo}: attribution-missing: {', '.join(missing)}", "attribution-missing")


def _record_test(ports: LandingPorts, wo: str, zone: str, commit: str, receipts: list[str]) -> str:
    try:
        result = record_zone_order_test(ports, order=wo, zone=zone, revision=commit, receipts=receipts)
    except (PolicyFault, AttributeError) as error:
        refuse_feature(ports, f"proof-unavailable {wo}: zone-test: {error} {getattr(error, 'detail', '')}".rstrip(),
                       "proof-unavailable")
    if not result:
        refuse_feature(ports, f"proof-unavailable {wo}: zone-test result at {commit}", "proof-unavailable")
    return result


def _finish(close: ZoneOrderClose, commit: str, tested: list[tuple[dict, str]], ref: str, sha: str) -> None:
    """Save every eligible order's exact proof before any report, removal or close can interrupt the batch."""
    if not tested:
        return
    ports, team = close.ports, close.team
    readback = {"revision": commit, "ref": ref, "sha": sha, "at": stamp(ports.clock.now(), Stamp.UTC),
                "actor": ports.env.get("CODETEAM_SESSION")}
    for rec, test_id in tested:
        rec["push_readback"] = readback.copy()
        rec["pending_close_ids"] = [test_id, zone_policy_result_id("push-verified")]
        team.save_wo(rec)
    prepared = []
    for rec, test_id in tested:
        with close.independent(), close.guard(rec):
            state = close.state(rec["wo"])
            if state != "open":
                ports.emit(kept_line(rec["wo"], f"order {state}, no close started"), file=ports.stderr())
                continue
            deferred: list[Callable[[], str]] = []
            finish_zone_order(ports, team, rec, zone=close.zone, revision=commit, zone_test_id=test_id,
                              ref=ref, sha=sha, state=state, remove=partial(remove_request_tree, ports, team, rec),
                              defer=deferred.append)
            if deferred:
                prepared.append((rec, deferred[0]))
            else:
                ports.emit(f"held {rec['wo']}: no passing proof pair at {commit}", file=ports.stderr())
    for rec, run in prepared:
        with close.independent():
            close.finish(rec, commit, run)


def _require_receipts(ports: LandingPorts, rec: dict, receipts: list[str]) -> None:
    join = rec.get("join_receipt")
    missing = []
    if not isinstance(join, dict):
        missing.append("join receipt")
    elif not _text(join.get("revision")):
        missing.append("join revision")
    elif "set" not in join or not (join["set"] is None or _text(join["set"])):
        missing.append("join set")
    if not receipts:
        missing.append("zone-test-pass receipt")
    tree = Path(rec["tree"])
    if not (ports.files.is_link(tree) or ports.files.exists(tree)):
        missing.append("saved disposition")
    if missing:
        refuse_feature(ports, f"proof-unavailable {rec['wo']}: {', '.join(missing)}", "proof-unavailable")


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _receipts(ports: LandingPorts, team: Team, zone: str, commit: str) -> list[str]:
    row = next((row for row in reversed(read_landing_rows(team, ports=ports))
                if row.get("commit") == commit and zit_verdict(row, zone) is not None), None)
    ids = row.get("result_ids") if row and zit_verdict(row, zone) else None
    return ids if isinstance(ids, list) and all(map(_text, ids)) else []
