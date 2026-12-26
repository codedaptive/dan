from pathlib import Path

from dan.manifest.team_folder import team_folder as shared_team_folder
from dan.model.team import Team


def team_folder(ctx, team: Team, manifest: str | Path) -> Path | None:
    """Shared's team folder for the manifest as a Path; None when it cannot be worked out."""
    try:
        return Path(shared_team_folder(ctx.ports.files, team, ctx.expand(manifest)))
    except (OSError, RuntimeError, ValueError):
        return None
