from pathlib import Path

from dan.manifest.reader import session_root


def team_folder(ctx, team: dict, manifest: str | Path) -> Path | None:
    """The team folder session_root names, with ~ expanded; None when that folder is not absolute.
    The stem is the resolved manifest's: a symlinked manifest counts under its target's name."""
    folder = Path(ctx.expand(session_root(team, Path(ctx.ports.files.realpath(ctx.expand(manifest))).stem)))
    return folder if folder.is_absolute() else None
