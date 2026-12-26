"""The team folder a manifest names. A relative root starts at the real manifest's folder."""
import os
from pathlib import Path

from dan.manifest.reader import session_root
from dan.model.team import Team


def team_folder(files, team: Team, manifest_path: str | os.PathLike[str]) -> str:
    real = Path(files.realpath(manifest_path))
    root = files.expanduser(session_root(team, real.stem), strict=True)
    if Path(root).is_absolute():
        return root
    return str(real.parent / root)
