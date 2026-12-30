from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.close_verified_order import close_verified_order
from dan.landing.folders.finish_closed_zone_order import (finish_closed_zone_order, path_present, removal_error,
                                                          save_close)
from dan.landing.folders.proof_gaps import proof_gaps
from dan.landing.folders.read_close_history import read_close_history
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_FINAL = ("removed", "kept", "clean-failed")


def finish_zone_order(ports: LandingPorts, team: Team, rec: dict, *, zone: str, revision: str,
                      zone_test_id: str | None, ref: str, sha: str, state: str, remove: Callable[[], None],
                      deliberately_keep: tuple[str, ...] = (),
                      defer: Callable[[Callable[[], str]], None] | None = None) -> str | None:
    """Under the caller's order lock, finish rec's order after its zone push and return "removed", "kept",
    "clean-failed" or None. rec["verified_close"] holds the proof and its kind: "reporting", "removing", then the
    disposition a later call reuses. Lost proof refuses (exit 3); other holds are printed on stderr. With defer, a
    first close saves its proof, hands defer the call that finishes it and returns the outcome, and returns None."""
    tree, saved = Path(rec["tree"]), rec.get("verified_close")
    if state not in ("open", "closed") or (state == "closed" and not saved):
        return None
    missing = ["saved disposition"] if _disposition_lost(ports, tree, saved, state) else []
    if saved:
        missing += _saved_gaps(ports, rec["wo"], saved)
    if missing:
        if state != "closed" and not (rec.get("join_receipt") or {}).get("revision"):
            missing.append("join revision")
        _refuse_unavailable(ports, rec["wo"], missing)
    keep = tuple(saved["kept"]) if saved and saved.get("kept") else deliberately_keep
    if refusal := _refusal(ports, tree, saved, state, keep):
        ports.emit(f"held {rec['wo']}: {refusal}", file=ports.stderr())
        return None
    if state == "closed":
        return finish_closed_zone_order(ports, team, rec, zone=zone, tree=tree, remove=remove)
    return _close_open(ports, team, rec, zone=zone, revision=revision, zone_test_id=zone_test_id, ref=ref, sha=sha,
                       keep=keep, remove=remove, defer=None if saved else defer)


def _close_open(ports: LandingPorts, team: Team, rec: dict, *, zone: str, revision: str, zone_test_id: str | None,
                ref: str, sha: str, keep: tuple[str, ...], remove: Callable[[], None],
                defer: Callable[[Callable[[], str]], None] | None) -> str | None:
    tree, saved, closing_ids = Path(rec["tree"]), rec.get("verified_close"), None
    if saved:
        revision, ref, sha, closing_ids = saved["revision"], saved["ref"], saved["sha"], tuple(saved["ids"])
        zone_test_id = closing_ids[0]
    elif sha and sha != revision:
        ports.emit(f"held {rec['wo']}: proof-mismatch: sha {sha}, revision {revision}", file=ports.stderr())
        return None
    from dan.model.close_disposition import CloseDisposition

    proof = {"revision": revision, "ref": ref, "sha": sha}
    pending = None if saved else rec.get("pending_close_ids")
    pending_push_id = None if pending is None else _reserved_push_id(ports, rec["wo"], pending, zone_test_id)

    def disposition_for(ids: tuple[str, str]) -> CloseDisposition:
        if saved and saved["kind"] in _FINAL:
            kind, error, kept = saved["kind"], saved.get("error", ""), tuple(saved.get("kept", ()))
        else:
            kind, error, kept = "kept", "", keep
            if not keep:
                save_close(team, rec, {"ids": list(ids), **proof}, "removing")
                error = removal_error(ports, rec["wo"], tree, remove)
                kind = "clean-failed" if error else "removed"
            save_close(team, rec, {"ids": list(ids), **proof}, kind, error=error, kept=keep)
        return CloseDisposition(kind, **{name: value for name, value in (("error", error), ("kept", kept)) if value})

    def save_proof(ids: tuple[str, str]) -> None:
        rec.pop("pending_close_ids", None)
        save_close(team, rec, {"ids": list(ids), **proof}, "reporting", kept=keep)

    def queue(complete: Callable[[], None]) -> None:
        def finish() -> str:
            complete()
            return rec["verified_close"]["kind"]

        defer(finish)

    closed = close_verified_order(
        ports, order=rec["wo"], zone=zone, revision=revision, zone_test_id=zone_test_id, ref=ref, sha=sha,
        join_receipt=rec.get("join_receipt"), push_readback=rec.get("push_readback"), disposition_for=disposition_for,
        closing_ids=closing_ids, pending_push_id=pending_push_id, save_proof=None if saved else save_proof,
        defer=queue if defer else None, prior_join_receipts=rec.get("prior_join_receipts", ()))
    return rec["verified_close"]["kind"] if closed and not defer else None


def _reserved_push_id(ports: LandingPorts, order: str, pending: object, zone_test_id: str | None) -> str:
    """The push result id saved with order's readback, only beside the exact zone-test id saved with it."""
    if not _id_pair(pending):
        refuse_feature(ports, f"{order}: proof-unavailable: saved pending close ids", "proof-unavailable")
    if pending[0] != zone_test_id:
        refuse_feature(ports, f"{order}: proof-mismatch: zone-test id is not the saved {pending[0]}", "proof-mismatch")
    return pending[1]


def _id_pair(ids: object) -> bool:
    return isinstance(ids, list) and len(ids) == 2 and all(isinstance(item, str) and item for item in ids)


def _disposition_lost(ports: LandingPorts, tree: Path, saved: dict | None, state: str) -> bool:
    if not saved:
        return not path_present(ports, tree)
    kind, kept = saved.get("kind"), saved.get("kept")
    if kind == "kept":
        return not (isinstance(kept, list) and kept and all(isinstance(entry, str) and entry for entry in kept))
    if kind == "clean-failed":
        return not saved.get("error")
    return kind != "removed" and (kind != "reporting" or state == "closed" or not path_present(ports, tree))


def _saved_gaps(ports: LandingPorts, order: str, saved: dict) -> list[str]:
    """Everything the saved proof, the order store and the stored results it points to lack."""
    missing = [] if saved.get("revision") else ["saved revision"]
    ids, store = saved.get("ids"), ports.promotion_store
    if not _id_pair(ids):
        missing, ids = [*missing, "saved ids"], [None, None]
    results = () if store is None else ports.promotion.stored_results(order, store=store).results
    readback = {"ref": saved.get("ref"), "sha": saved.get("sha")}
    pair = (None, None) if store is None else tuple(ids)
    missing += proof_gaps(results, pair, saved.get("revision"), readback)[0]
    return missing if store is not None else [*missing, "order store"]


def _refuse_unavailable(ports: LandingPorts, order: str, missing: list[str]) -> None:
    try:
        read_close_history(ports, order=order, store=ports.promotion_store)
    except PolicyFault as fault:
        missing = [*missing, f"history ({fault.outcome})"]
    refuse_feature(ports, f"{order}: proof-unavailable: {', '.join(missing)}", "proof-unavailable")


def _refusal(ports: LandingPorts, tree: Path, saved: dict | None, state: str, keep: tuple[str, ...]) -> str | None:
    if not path_present(ports, tree):
        unproven = state != "closed" and saved["kind"] == "kept"
        return f"{tree} is gone with no verified removal" if unproven else None
    if saved and saved["kind"] == "removed":
        return f"{tree} is back after its verified removal; not removed again"
    for entry in keep if state != "closed" else ():
        path = Path(entry)
        if (path.is_absolute() or not path.parts or ".." in path.parts or not path_present(ports, tree / path)
                or not ports.files.resolve((tree / path).parent).is_relative_to(ports.files.resolve(tree))):
            return f"cannot keep {entry!r}: it names no entry inside {tree}"
    return None
