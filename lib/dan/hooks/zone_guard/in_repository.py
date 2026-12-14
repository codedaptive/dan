from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.worktree_root import worktree_root


def _common_dir(ctx, folder):
    """folder's git common dir, absolute and resolved; None on a git error."""
    # Only this folder's own git, never a parent's; the caller's GIT_* would point git elsewhere.
    from dan.model.errors import GitError
    try:
        return ctx.ports.files.realpath(ctx.ports.guarded.git_dir(str(folder), common=True))
    except GitError:
        return None


def in_repository(ctx, p):
    """Whether the resolved path p is inside any worktree of this repository: production's checkout
    HOME/devlop/codeteam (live for every team, whatever its git), one of this lane's copies, or a worktree
    (worktree_root) under the team root (a folder with a .git entry, or by position this lane's own
    wo/<lane>/<name>, zwt/<lane> or requests/<name> tree, or any .claude/worktrees/<name> tree) or sharing the lane worktree's git
    common dir. A folder outside the team that is its own git repository (a vendored tool's checkout) is not in it
    (Orc #14213). Production is matched case-folded: on a case-insensitive disk HOME/devlop/CODETEAM is the same
    checkout (Orc #14673)."""
    production = ctx.ports.files.realpath(ctx.HOME / "devlop" / "codeteam").casefold()
    folded = str(p).casefold()
    if folded == production or folded.startswith(production + "/"):
        return True
    if lane_copy(ctx, p):
        return True
    wt = worktree_root(ctx, p)
    if wt is None:
        return False
    if ctx.TEAM_ROOT and str(wt).startswith(str(ctx.TEAM_ROOT) + "/"):
        return True
    if not ctx.SWT:
        return False
    mine = _common_dir(ctx, wt)
    return mine is not None and mine == _common_dir(ctx, ctx.SWT)
