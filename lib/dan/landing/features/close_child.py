from __future__ import annotations

from typing import TYPE_CHECKING

from dan.landing.features.resolve_cleanup import resolve_cleanup
from dan.landing.features.store import FeatureStore
from dan.landing.features.update_child import update_child
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

if TYPE_CHECKING:
    from dan.model.close_disposition import CloseDisposition


def close_child(ports: LandingPorts, team: Team, rec: dict, *, disposition: CloseDisposition) -> None:
    """Close a feature child after its verified push (SPEC v5.5 §17A step 3) as disposition says: removed, kept (the
    entries left on purpose) or clean-failed (the error), which alone opens cleanup_pending and its cleanup_debt. A
    withdrawn child is never closed. A child closes once: after that, removed resolves what is pending and the other
    kinds change nothing."""
    if "parent" not in rec:
        return
    state = FeatureStore(ports, team).child(rec["wo"])["state"]
    if state == "closed" and disposition.kind == "removed":
        resolve_cleanup(ports, team, rec)
    if state in ("closed", "withdrawn"):
        return
    if disposition.kind == "clean-failed":
        update_child(ports, team, rec, state="closed", close={"clean_failed": disposition.error}, cleanup_pending=True,
                     cleanup_debt={"id": rec["wo"], "group": rec["zone"], "error": disposition.error})
        return
    update_child(ports, team, rec, state="closed",
                 close={"kept": list(disposition.kept)} if disposition.kind == "kept" else {"removed": True})
