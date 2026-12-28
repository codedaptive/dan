from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def file_lock(ports: LandingPorts, path: Path, *, wait: bool = True,
              deadline: float | None = None, overdue: Callable[[float], None] | None = None) -> Iterator[None]:
    started = ports.clock.monotonic() if wait and deadline is not None else None
    token = ports.files.lock(path, mode=0o666, timeout=deadline if wait else 0)
    if token is None and started is not None:
        if overdue is not None:
            overdue(ports.clock.monotonic() - started)
        token = ports.files.lock(path, mode=0o666, timeout=None)
    if token is None:
        raise BlockingIOError(str(path))
    try:
        yield
    finally:
        ports.files.unlock(token)


@contextmanager
def moves_run_lock(ports: LandingPorts, team: Team, *, wait: bool = True) -> Iterator[None]:
    with file_lock(ports, team.dir / "zone-moves-run.lock", wait=wait):
        yield


@contextmanager
def landing_hold_lock(ports: LandingPorts, team: Team, zone: str) -> Iterator[None]:
    """The zone's landing-hold lock (SPEC v5.5 §8 step 1, §9): an exclusive flock on team.dir / "v55-hold-<zone>.lock"
    (zone is the bare name) for the block only. G6 holds it for one squash's record write, commit read and merge; a
    zone's move for its re-read of LANDING_FILE and its rebase. Nothing G6 runs inside it takes another lock, so G6
    never waits on a lock that waits on it; a move holds it across the later zones' ZIT try-locks
    and hold locks (move_zones_onto)."""
    with file_lock(ports, team.dir / f"v55-hold-{zone}.lock"):
        yield


@contextmanager
def approvals_lock(ports: LandingPorts, team: Team) -> Iterator[None]:
    """An exclusive flock on team.dir / "approvals.lock" for the block only. It serialises an approval's removal
    (drop_approval) with a moved zone's re-record (rerecord_if_approved), which runs after the landing lock is released
    (SPEC v5.5 §9: a move never waits for a landing), so a re-record cannot bring back an approval dropped while the
    zone moved. G8 (publish_landing, publish_batch) holds it from its second review read through the move of base (the
    push), so an approval dropped during that window waits for the move; send-back holds it across
    its git read of base and its record write, squash-withdraw across its git read of base and its withdrawal record's
    write (and again to remove that record when the withdraw fails after that write with the squash still out),
    sent-back-drop across its record's read and write, and G6's check_landing_approval across the re-read and save of
    a kept approval, before the squash's landing-hold lock is taken; approve holds it around each save of an approval
    (cmd_approve), and its re-record (rerecord_approval) across the re-read and save of a kept approval. The flock is
    not re-entrant: nothing run inside it takes it again, and the landing lock is never taken inside it (the order is landing, then approvals; the
    landing-hold lock is never held around it)."""
    with file_lock(ports, team.dir / "approvals.lock"):
        yield
