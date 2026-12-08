from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def landing_hold_lock(team: Team, zone: str) -> Iterator[None]:
    """The zone's landing-hold lock (SPEC v5.5 §8 step 1, §9): an exclusive flock on team.dir / "v55-hold-<zone>.lock"
    (zone is the bare name) for the block only. G6 holds it for one squash's record write, commit read and merge; a
    zone's move for its re-read of LANDING_FILE and its rebase. Nothing G6 runs inside it takes another lock, so G6
    never waits on a lock that waits on it; a move under history "ccwuji" holds it across the later zones' ZIT try-locks
    and hold locks (move_zones_onto)."""
    with host.file_lock(team.dir / f"v55-hold-{zone}.lock"):
        yield
