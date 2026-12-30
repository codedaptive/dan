from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.close_verified_order import saved_pair_proven
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def finish_closed_zone_order(ports: LandingPorts, team: Team, rec: dict, *, zone: str, tree: Path,
                             remove: Callable[[], None]) -> str | None:
    """Resolve accepted cleanup debt once the saved pair is proven; without debt, confirm the saved removal against
    the order's close_evidence. A kept folder is left. A failed cleanup whose folder is gone with no observed removal
    refuses (exit 3). Never a second close."""
    order, store, saved = rec["wo"], ports.promotion_store, rec["verified_close"]
    if saved["kind"] == "kept":
        return None
    present = path_present(ports, tree)
    if saved["kind"] == "clean-failed" and not present:
        refuse_feature(ports, f"{order}: proof-unavailable: saved disposition, no observed removal",
                       "proof-unavailable")
    pending = ports.feature_policy.cleanup_pending(store=store)
    if not any((debt.id, debt.group) == (order, zone) for debt in pending):
        if present or saved["kind"] != "removed":
            return None
        if sorted(ports.feature_policy.close_evidence(order, store=store)) != sorted(saved["ids"]):
            ports.emit(f"held {order}: its close evidence is not the saved pair {', '.join(saved['ids'])}",
                       file=ports.stderr())
            return None
        return "removed"
    stored = ports.promotion.stored_results(order, store=store)
    readback = {"ref": saved["ref"], "sha": saved["sha"]}
    if not saved_pair_proven(stored, tuple(saved["ids"]), zone, saved["revision"], readback):
        ports.emit(f"held {order}: the saved pair is not its passing zone-test and push proof", file=ports.stderr())
        return None
    if present and (error := removal_error(ports, order, tree, remove)):
        ports.emit(f"held {order}: cleanup still pending: {error}", file=ports.stderr())
        return None
    save_close(team, rec, saved, "removed")
    ports.feature_policy.cleanup_resolved(order, store=store, at=stamp(ports.clock.now(), Stamp.UTC),
                                          actor=ports.actor)
    return "removed"


def save_close(team: Team, rec: dict, proof: dict, kind: str, *, error: str = "",
               kept: tuple[str, ...] = ()) -> None:
    rec["verified_close"] = {**proof, "kind": kind, "error": error, **({"kept": list(kept)} if kept else {})}
    team.save_wo(rec)


def path_present(ports: LandingPorts, path: Path) -> bool:
    return ports.files.is_link(path) or ports.files.exists(path)


def removal_error(ports: LandingPorts, order: str, tree: Path, remove: Callable[[], None]) -> str:
    """Try remove once: "" when the folder is then gone, else why it is still there."""
    reason = ""
    try:
        remove()
    except (JjError, OSError) as error:
        reason = str(error) or type(error).__name__
    except SystemExit:
        reason = "not removed"
    if path_present(ports, tree):
        return reason or f"{tree} is still there"
    if reason:
        ports.emit(f"{order}: folder removed, but its removal reported: {reason}", file=ports.stderr())
    return ""
