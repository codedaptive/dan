from pathlib import Path

from dan.hooks.team_folder import team_folder
from dan.hooks.zone_guard.manifest_table import cached_manifest


def hand_step_folder(ctx) -> Path | None:
    folder = team_folder(ctx, cached_manifest(ctx), Path(ctx.manifest).stem)
    return folder / "team" / "hand-steps" if folder else None
