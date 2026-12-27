from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def set_lock(ports: LandingPorts, team: Team, name: str | None) -> Iterator[None]:
    if name is None:
        yield
        return
    with ports.file_lock(team.dir / f"v55-set-{name}.lock"):
        yield
