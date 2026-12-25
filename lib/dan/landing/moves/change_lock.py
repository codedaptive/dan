from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from dan.landing.moves.locks import file_lock
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def change_lock(ports: LandingPorts, team: Team, zone: str, *, wait: bool = True) -> Iterator[None]:
    """The zone's change lock: an exclusive flock on team.dir / "v55-change-<zone>.lock" (zone is the bare name) for
    the block only. Every step that moves or rewrites the zone's branch holds it (a join, a squash, a fold, a
    squash-withdraw, a zone move, the docs land), and zit only for its folder steps, so a running ZIT never holds a
    join off (SPEC v5.5 G3). It is taken inside the zone's ZIT lock wherever both are held. wait=False raises
    BlockingIOError when it is held."""
    with file_lock(ports, team.dir / f"v55-change-{zone}.lock", wait=wait):
        yield
