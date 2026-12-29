from __future__ import annotations

from dan.landing.features.resolve_cleanup import resolve_cleanup
from dan.landing.features.store import FeatureStore
from dan.landing.features.update_child import update_child
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def close_child(ports: LandingPorts, team: Team, rec: dict, *, removed: bool = False, kept: tuple[str, ...] = (),
                clean_failed: str | None = None) -> None:
    """Close a feature child after its verified push (SPEC v5.5 §17A step 3) with exactly one of ccwko close's forms:
    removed, kept (the entries left on purpose) or clean_failed (the error), which alone opens cleanup_pending and its
    cleanup_debt. A withdrawn child is never closed. A child closes once: after that, removed resolves what is pending
    and the other forms change nothing."""
    if [removed, bool(kept), clean_failed is not None].count(True) != 1:
        raise ValueError("close takes exactly one of removed, kept or clean_failed")
    if "parent" not in rec:
        return
    state = FeatureStore(ports, team).child(rec["wo"])["state"]
    if state == "closed" and removed:
        resolve_cleanup(ports, team, rec)
    if state in ("closed", "withdrawn"):
        return
    if clean_failed is not None:
        update_child(ports, team, rec, state="closed", close={"clean_failed": clean_failed}, cleanup_pending=True,
                     cleanup_debt={"id": rec["wo"], "group": rec["zone"], "error": clean_failed})
        return
    update_child(ports, team, rec, state="closed", close={"kept": list(kept)} if kept else {"removed": True})
