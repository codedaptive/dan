from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.landing.folders.close_verified_order import close_verified_order
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def finish_zone_order(ports: LandingPorts, team: Team, rec: dict, *, zone: str, revision: str,
                      zone_test_id: str | None, ref: str, sha: str, state: str, remove: Callable[[], None],
                      deliberately_keep: tuple[str, ...] = ()) -> str | None:
    """Finish rec's order after its zone push, under the caller's order lock, and return the folder's outcome:
    "removed", "kept" or "clean-failed" once an open order closes, "removed" once a closed one has nothing left to
    clean, else None. deliberately_keep names entries of the folder, which then stays. rec["verified_close"] holds the
    proof pair, its revision, ref and SHA: saved as "removing" before the folder's removal and as the outcome, with a
    kept one's entries, before the close. A later call revalidates that pair and records no other proof. A folder back
    after "removed", gone with no saved removal, or missing a kept entry is refused, with the reason on stderr."""
    tree, saved = Path(rec["tree"]), rec.get("verified_close")
    if state not in ("open", "closed") or (state == "closed" and not saved):
        return None
    from dan.model.close_disposition import CloseDisposition

    keep = tuple(saved["kept"]) if saved and saved["kind"] == "kept" else deliberately_keep
    if refusal := _refusal(ports, tree, saved, state, keep):
        ports.emit(f"held {rec['wo']}: {refusal}", file=ports.stderr())
        return None
    if state == "closed":
        return _finish_closed(ports, team, rec, zone, tree, remove)
    if saved:
        revision, ref, sha, zone_test_id = saved["revision"], saved["ref"], saved["sha"], saved["ids"][0]

    def disposition_for(ids: tuple[str, str]) -> CloseDisposition:
        proof = {"ids": list(ids), "revision": revision, "ref": ref, "sha": sha}
        if not _present(ports, tree):
            disposition = CloseDisposition("removed")
        elif keep:
            disposition = CloseDisposition("kept", kept=keep)
        else:
            _save_close(team, rec, proof, "removing")
            error = _removal_error(ports, rec["wo"], tree, remove)
            disposition = CloseDisposition("clean-failed", error=error) if error else CloseDisposition("removed")
        _save_close(team, rec, proof, disposition.kind, error=disposition.error,
                    kept=keep if disposition.kind == "kept" else ())
        return disposition

    closed = close_verified_order(ports, order=rec["wo"], zone=zone, revision=revision, zone_test_id=zone_test_id,
                                  ref=ref, sha=sha, disposition_for=disposition_for,
                                  closing_ids=tuple(saved["ids"]) if saved else None)
    return rec["verified_close"]["kind"] if closed else None


def _refusal(ports: LandingPorts, tree: Path, saved: dict | None, state: str,
             keep: tuple[str, ...]) -> str | None:
    if not _present(ports, tree):
        unproven = state == "open" and (not saved or saved["kind"] == "kept")
        return f"{tree} is gone with no verified removal" if unproven else None
    if saved and saved["kind"] == "removed":
        return f"{tree} is back after its verified removal; not removed again"
    for entry in keep if state == "open" else ():
        path = Path(entry)
        if (path.is_absolute() or not path.parts or ".." in path.parts or not _present(ports, tree / path)
                or not ports.files.resolve((tree / path).parent).is_relative_to(ports.files.resolve(tree))):
            return f"cannot keep {entry!r}: it names no entry inside {tree}"
    return None


def _finish_closed(ports: LandingPorts, team: Team, rec: dict, zone: str, tree: Path,
                   remove: Callable[[], None]) -> str | None:
    """With a matching cleanup_pending, one removal try and then cleanup_resolved. Without one, the saved removal is
    done only when the folder is gone and the order's close_evidence is the saved pair. Never a second close."""
    order, store, saved = rec["wo"], ports.promotion_store, rec["verified_close"]
    pending = ports.feature_policy.cleanup_pending(store=store)
    if not any((debt.id, debt.group) == (order, zone) for debt in pending):
        if saved["kind"] == "kept" or _present(ports, tree):
            return None
        if sorted(ports.feature_policy.close_evidence(order, store=store)) != sorted(saved["ids"]):
            ports.emit(f"held {order}: its close evidence is not the saved pair {', '.join(saved['ids'])}",
                       file=ports.stderr())
            return None
        _save_close(team, rec, saved, "removed")
        return "removed"
    if _present(ports, tree) and (error := _removal_error(ports, order, tree, remove)):
        ports.emit(f"held {order}: cleanup still pending: {error}", file=ports.stderr())
        return None
    _save_close(team, rec, saved, "removed")
    ports.feature_policy.cleanup_resolved(order, store=store, at=stamp(ports.clock.now(), Stamp.UTC),
                                          actor=ports.actor)
    return "removed"


def _save_close(team: Team, rec: dict, proof: dict, kind: str, *, error: str = "",
                kept: tuple[str, ...] = ()) -> None:
    rec["verified_close"] = {**proof, "kind": kind, "error": error, **({"kept": list(kept)} if kept else {})}
    team.save_wo(rec)


def _present(ports: LandingPorts, tree: Path) -> bool:
    return ports.files.is_link(tree) or ports.files.exists(tree)


def _removal_error(ports: LandingPorts, order: str, tree: Path, remove: Callable[[], None]) -> str:
    """Try remove once: "" when the folder is then gone, else why it is still there."""
    reason = ""
    try:
        remove()
    except (JjError, OSError) as error:
        reason = str(error) or type(error).__name__
    except SystemExit:
        reason = "not removed"
    if _present(ports, tree):
        return reason or f"{tree} is still there"
    if reason:
        ports.emit(f"{order}: folder removed, but its removal reported: {reason}", file=ports.stderr())
    return ""
