from pathlib import Path

from dan.manifest.reader import session_root


def team_folder(ctx, team: dict, manifest: str | Path) -> Path | None:
    """The team folder session_root names, with ~ expanded; None when that root is empty, not a string or relative.
    The stem is the resolved manifest's: a symlinked manifest counts under its target's name."""
    root = session_root(team, Path(ctx.ports.files.realpath(ctx.expand(manifest))).stem)
    if not isinstance(root, str) or not root:
        return None
    folder = Path(ctx.expand(root))
    return folder if folder.is_absolute() else None
