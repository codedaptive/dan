from __future__ import annotations

from pathlib import Path

import dan.landing.checks.owed as checks_owed
from dan.landing.folders.restore_set import restore_set
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.positions.guard import record_positions
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def reset_landing(
    ports: LandingPorts, team: Team, rec: dict, folder: Path, origin: str | None = None, step: str = "land-verdict"
) -> str:
    """First the placeless failures rec carries in "g7_placeless" move to OWED_FILE (off_path_fix_forward, owe_only),
    so a raise after the landing stops waiting leaves them owed. Then integration is reset onto the visible commit of
    `origin`'s change when given, else of the base the landing started from (rec["base"]) (reset_onto: a recorded
    commit hidden by a rewrite since is never revived); its position is recorded (S-1) under `step`, the command that
    reset it; the landing no longer waits, and the position is returned.
    Restore the sets this landing ended before removing its waiting record."""
    checks_owed.off_path_fix_forward(ports, team, rec, [], owe_only=True)
    position = reset_onto(ports, team, folder, rec["base"] if origin is None else origin)
    record_positions(ports, team, {f"refs/heads/{team.integration}": position}, step)
    for name in rec.get("ended_sets", []):
        restore_set(ports, team, name)
    ports.files.remove(team.dir / LANDING_FILE)
    return position


def reset_onto(ports: LandingPorts, team: Team, folder: Path, origin: str) -> str:
    """Integration reset in `folder` onto origin (SPEC v5.5 §8 steps 1 and 4); returns its position."""
    return ports.history.reset_integration(folder, team.integration, origin)
