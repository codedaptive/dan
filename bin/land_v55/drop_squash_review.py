from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_squash_review(team: Team, zone: str, commit: str, change_id: str) -> None:
    """Remove the approval of the zone's squash out (drop_approval, with commit for an old-form record) and the
    change's sent-back record, either of which may be absent, so land-change finds no approval and show
    --since-approval has no review to compare with. drop_approval takes the approvals lock itself; the record is then
    removed under that lock in a block of its own, since the flock is not re-entrant."""
    host.drop_approval(team, zone, commit)
    with host.approvals_lock(team):
        (team.dir / "sent-back" / f"{change_id}.json").unlink(missing_ok=True)
