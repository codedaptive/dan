"""The work orders a live land names, for the patrol's checks that leave them alone."""
import os
from pathlib import Path
from typing import Protocol


class _Team(Protocol):
    """What this function reads of v1's Team (bin/codeteam, loaded at runtime by codeteam2/program.py, so not importable)."""

    @property
    def root(self) -> Path: ...


def patrol_landing(t: _Team, manifest: str | os.PathLike[str]) -> frozenset[str]:
    """running_lands' names on a team with land/wo; frozenset() otherwise, or when the check fails."""
    try:
        if not (t.root / "land" / "wo").is_dir():
            return frozenset()
        from . import patrol          # imported here: patrol imports this module
        return frozenset(patrol.running_lands(manifest))
    except Exception:      # a patrol never fails on one check
        return frozenset()
