from pathlib import Path

from dan.hooks.zone_guard.tree_top import tree_top


def lane_copy(ctx, p):
    """True for the lane folder (the SWT's parent) and its descendants, and for this lane's
    TEAM_ROOT/wo/<lane>/<name>, TEAM_ROOT/zwt/<lane> and TEAM_ROOT/workcrews/<lane>/repo-<lane>
    trees and their descendants. Another lane's tree, or any other .claude/worktrees tree, is not
    the lane's copy."""
    if not ctx.LANE_DIR:
        return False
    if ctx.LANE and ctx.TEAM_ROOT:
        top = tree_top(Path(p), ctx.TEAM_ROOT)
        if top is not None:
            return top == Path(ctx.SWT) or top.relative_to(ctx.TEAM_ROOT).parts[1] == ctx.LANE
    lane = str(ctx.LANE_DIR)
    return p == lane or p.startswith(lane + "/")
