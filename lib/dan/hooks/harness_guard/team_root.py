from dan.hooks.team_folder import team_folder


def team_root(ctx):
    """The team folder team_folder gives, resolved; None when it gives none or on any error."""
    try:
        folder = team_folder(ctx, ctx.ports.files.read_manifest(ctx.MANIFEST), ctx.MANIFEST)
        return ctx.resolved(folder) if folder else None
    except Exception:
        return None
