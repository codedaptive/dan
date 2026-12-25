from pathlib import Path

from dan.hooks.zone_guard.tree_top import tree_top


def lane_copy(ctx, p):
    """True for the lane folder and descendants, TEAM_ROOT/wo/<lane>/<name>,
    TEAM_ROOT/zwt/<lane> and their descendants, and paths under TEAM_ROOT containing
    /.claude/worktrees/. SWT must
    be the standing workcrews/<lane>/<swt> worktree even for a subagent in a
    work-order tree, so TEAM_ROOT is the team folder."""
    if not ctx.LANE_DIR:
        return False
    if ctx.LANE and ctx.TEAM_ROOT:
        top = tree_top(Path(p), ctx.TEAM_ROOT)
        if top is not None:
            return top == Path(ctx.SWT) or top.relative_to(ctx.TEAM_ROOT).parts[1] == ctx.LANE
    lane = str(ctx.LANE_DIR)
    if p == lane or p.startswith(lane + "/"):
        return True
    return bool(ctx.TEAM_ROOT) and p.startswith(str(ctx.TEAM_ROOT) + "/") and "/.claude/worktrees/" in p
