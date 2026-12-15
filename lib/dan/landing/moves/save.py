from __future__ import annotations

from collections.abc import Callable

import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def rerecord_if_approved(
    ports: LandingPorts, team: Team, zone: str, approved: str | None, save: Callable[[], None]
) -> bool:
    """Under approvals_lock, call save (a moved zone's re-record) and return True when the zone's approval still names
    approved, the commit read before the move; else print that it was not re-recorded (the approval was dropped during
    the move by a send-back or withdrawal, or none was held: approved is None) and return False, so the re-record does
    not bring it back."""
    with moves_locks.approvals_lock(ports, team):
        if approved is not None and approval_storage.approved_commit(ports, team, zone, approved) == approved:
            save()
            return True
    ports.emit(f"approval of {zone} at {approved} was not re-recorded: dropped during the move, or none was held")
    return False
