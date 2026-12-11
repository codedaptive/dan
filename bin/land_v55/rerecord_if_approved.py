from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerecord_if_approved(team: Team, zone: str, approved: str | None, save: Callable[[], None]) -> bool:
    """Under approvals_lock, call save (a moved zone's re-record) and return True when the zone's approval still names
    approved, the commit read before the move; else print that it was not re-recorded (the approval was dropped during
    the move by a send-back or withdrawal, or none was held: approved is None) and return False, so the re-record does
    not bring it back."""
    with host.approvals_lock(team):
        if approved is not None and host.approved_commit(team, zone, approved) == approved:
            save()
            return True
    print(f"approval of {zone} at {approved} was not re-recorded: dropped during the move, or none was held")
    return False
