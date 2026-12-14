"""The work orders a live land names, for the patrol's checks that leave them alone."""
from __future__ import annotations

import os
from typing import TYPE_CHECKING

from dan.team.entries import directory

from .running_lands import running_lands

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolTeam


def patrol_landing(ports, t: PatrolTeam, manifest: str | os.PathLike[str]) -> frozenset[str]:
    """running_lands' names on a team with land/wo; frozenset() otherwise, or when the check fails."""
    try:
        if not directory(ports.files, t.root / "land" / "wo"):
            return frozenset()
        return frozenset(running_lands(ports.proc, manifest))
    except Exception:      # a patrol never fails on one check
        return frozenset()
