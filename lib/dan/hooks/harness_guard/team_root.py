from pathlib import Path

from dan.manifest.reader import session_root


def team_root(ctx):
    """The team folder from session_root (the manifest's worktree_root, else ~/devlop/team-<manifest stem>); None for
    an empty or relative root or on any error."""
    try:
        m = ctx.ports.files.read_manifest(ctx.MANIFEST)
        root = session_root(m, Path(ctx.MANIFEST).stem)
        if not isinstance(root, str) or not root:
            return None
        home = Path(ctx.expand(root))
        return ctx.resolved(home) if home.is_absolute() else None
    except Exception:
        return None
