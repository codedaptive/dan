import re


from dan.hooks.zone_guard.lane_tree_re import lane_tree_re


def lane_copy(ctx, p):
    """True for the lane folder and descendants, TEAM_ROOT/wo/<lane>/<name>,
    TEAM_ROOT/zwt/<lane> and their descendants, and paths under TEAM_ROOT containing
    /.claude/worktrees/. SWT must
    be the standing workcrews/<lane>/<swt> worktree even for a subagent in a
    work-order tree, so TEAM_ROOT is the team folder."""
    if not ctx.LANE_DIR:
        return False
    lane = str(ctx.LANE_DIR)
    if p == lane or p.startswith(lane + "/"):
        return True
    if ctx.LANE and ctx.TEAM_ROOT and re.match(lane_tree_re(ctx), p):
        return True
    return bool(ctx.TEAM_ROOT) and p.startswith(str(ctx.TEAM_ROOT) + "/") and "/.claude/worktrees/" in p
