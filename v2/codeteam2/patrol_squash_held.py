"""The patrol's SQUASH HELD check for a [land] v55 team: the v5.5 gate, then squash_held on the team's land/ and
<repo>/.git, under the patrol's rule that one check never fails the patrol.
"""
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from .squash_held import squash_held


class _Team(Protocol):
    """What this function reads of v1's Team (the `team.t` that patrol.findings passes). A Protocol because v1 is
    bin/codeteam loaded at runtime (codeteam2/program.py), so `v1.Team` cannot be imported for typing.
    """

    @property
    def root(self) -> Path: ...

    @property
    def repo(self) -> str | os.PathLike[str]: ...

    @property
    def m(self) -> Mapping[str, Any]: ...


def patrol_squash_held(t: _Team, now: float) -> list[str]:
    """squash_held's lines for a [land] v55 team; [] for any other team, or when the check fails."""
    from codeteam2.program import v1
    try:
        if v1.land_v55(t):
            # share/codeteam_jj.py's STATE_FOLDER["ccwuji"], where codeteam-land writes the S-2 records; a literal so
            # the patrol imports no other zone's code.
            return squash_held(t.root / "land", Path(t.repo) / ".git", now)
    except Exception:      # a patrol never fails on one check
        pass
    return []
