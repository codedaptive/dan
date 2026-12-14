"""The patrol's SQUASH HELD check for a [land] v55 team: the v5.5 gate, then squash_held on the team's land/ and
<repo>/.git, under the patrol's rule that one check never fails the patrol.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.landing import land_v55
from dan.model.history import STATE_FOLDER
from dan.patrol.squash_held import squash_held

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolTeam


def patrol_squash_held(files, t: PatrolTeam, now: float) -> list[str]:
    """squash_held's lines for a [land] v55 team; [] for any other team, or when the check fails."""
    try:
        if land_v55(t):
            return squash_held(files, t.root / "land", Path(t.repo) / STATE_FOLDER["ccwuji"], now)
    except Exception:      # a patrol never fails on one check
        pass
    return []
