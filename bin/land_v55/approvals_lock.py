from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def approvals_lock(team: Team) -> Iterator[None]:
    """An exclusive flock on team.dir / "approvals.lock" for the block only. It serialises an approval's removal
    (drop_approval) with a moved zone's re-record (rerecord_if_approved), which runs after the landing lock is released
    (SPEC v5.5 §9: a move never waits for a landing), so a re-record cannot bring back an approval dropped while the
    zone moved. It is held only briefly, never around jj or a move, and the landing lock is never taken inside it."""
    with host.file_lock(team.dir / "approvals.lock"):
        yield
