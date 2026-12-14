import os


def is_allow_file(ctx, p):
    """Whether the resolved path p is the team's allow list (team/guard-allow.toml) itself: the same file by identity
    (a hard link to it, or a case variant on a case-insensitive disk) or by case-folded path. False with no team root
    (no list)."""
    if ctx.TEAM_ROOT is None:
        return False
    control = ctx.ports.files.realpath(ctx.TEAM_ROOT / "team" / "guard-allow.toml")
    p = os.fspath(p)
    if ctx.ports.files.exists(p) and ctx.ports.files.exists(control) and ctx.ports.files.same_file(p, control):
        return True
    return p.casefold() == control.casefold()
