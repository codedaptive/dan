import os
from pathlib import Path


def manifest_route(ct_home: Path, team_root: Path | None) -> str:
    override = os.environ.get("CODETEAM_MANIFEST")
    if override:
        return os.path.expanduser(override)
    name = team_root.name if team_root else ""
    return str(ct_home / "teams" / f"{name.removeprefix('team-')}.toml")
