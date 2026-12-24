from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.runtime.session import Session


def seat_cwds(session: Session, manifest: Path) -> list[tuple[str, Path]]:
    t = session.Team(manifest)
    team = session.load_json(t.team_file, None) or {}
    seats = []
    for key in [*t.staff(), *team.get("lanes", {})]:
        cwd, display, *_ = session.launch_target(t, team, key)
        seats.append((display, Path(cwd)))
    return seats
