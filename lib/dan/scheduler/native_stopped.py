"""Whether a native seat's failed model check still bars it."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import ManifestError
from dan.model.team import Session
from dan.team.team_seat_model import seat_model

if TYPE_CHECKING:
    from .runtime import Runtime


def native_stopped(rt: Runtime, s: Session, rec: dict) -> bool:
    """True while the seat still has the harness and model that failed its first-turn check."""
    check = rec.get("native_model")
    if not check or check["passed"] is not False:
        return False
    try:
        harness = rt.seat_harness(rt.team.data.manifest, s.key)
    except ManifestError:
        return False
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    return (harness, seat_model(rt.team, s, target.model)) == (check["harness"], check["model"])
