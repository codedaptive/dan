def git_common_dir(ctx, folder) -> str | None:
    """folder's git common dir, absolute and resolved; None on a git error."""
    from dan.model.errors import GitError
    try:
        return ctx.ports.files.realpath(ctx.ports.guarded.git_dir(str(folder), common=True))
    except GitError:
        return None
