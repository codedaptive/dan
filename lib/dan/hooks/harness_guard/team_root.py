from dan.hooks.team_folder import team_folder


def team_root(ctx):
    """The team folder from session_root (the manifest's worktree_root, else ~/devlop/team-<resolved manifest's stem>);
    None for an empty or relative root or on any error."""
    try:
        folder = team_folder(ctx, ctx.ports.files.read_manifest(ctx.MANIFEST), ctx.MANIFEST)
        return ctx.resolved(folder) if folder else None
    except Exception:
        return None
