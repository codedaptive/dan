from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial

from dan.landing.landing.refusal_fault import refusal_fault
from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def set_lock(ports: LandingPorts, team: Team, name: str | None) -> Iterator[None]:
    if name is None:
        yield
        return
    path = team.dir / f"v55-set-{name}.lock"
    with ports.file_lock(
        path, deadline=lock_wait_deadline(team.m),
        overdue=partial(refusal_fault, ports, team, path,
                        f"set {name}: waited past lock_wait_deadline_s for {path.name}; still waiting"),
    ):
        yield
