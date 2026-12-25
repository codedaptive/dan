"""The patrol's SQUASH HELD check for a team that lands ([land] enabled): squash_held on the team's land/ and
<repo>/.git, under the patrol's rule that one check never fails the patrol.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.landing import landing
from dan.model.history import STATE_FOLDER
from dan.patrol.squash_held import squash_held

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolTeam


def patrol_squash_held(files, t: PatrolTeam, now: float) -> list[str]:
    """squash_held's lines for a team that lands ([land] enabled); [] for any other team, or when the check fails."""
    try:
        if landing(t):
            return squash_held(files, t.root / "land", Path(t.repo) / STATE_FOLDER["ccwuji"], now)
    except Exception:
        pass
    return []
