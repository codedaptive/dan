from dan.hooks.team_folder import team_folder


def team_root(ctx):
    """Shared team_folder's folder for the session's manifest, resolved; None when it cannot be worked out."""
    try:
        folder = team_folder(ctx, ctx.ports.files.read_manifest(ctx.MANIFEST), ctx.MANIFEST)
        return ctx.resolved(folder) if folder else None
    except Exception:
        return None
