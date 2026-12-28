from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.session_root import session_root

if TYPE_CHECKING:
    from dan.model.team import Team


def team_folder(files, team: Team, manifest_path: str | os.PathLike[str]) -> str:
    real = Path(files.realpath(manifest_path))
    root = files.expanduser(session_root(team, real.stem), strict=True)
    if Path(root).is_absolute():
        return root
    return str(real.parent / root)
