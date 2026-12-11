import re

from zone_guard.config import LANE, LANE_DIR, TEAM_ROOT
from zone_guard.lane_tree_re import lane_tree_re


def lane_copy(p):
    """True for the lane folder and descendants, TEAM_ROOT/wo/<lane>/<name>,
    TEAM_ROOT/zwt/<lane> and their descendants, and paths under TEAM_ROOT containing
    /.claude/worktrees/. SWT must
    be the standing workcrews/<lane>/<swt> worktree even for a subagent in a
    work-order tree, so TEAM_ROOT is the team folder."""
    if not LANE_DIR:
        return False
    lane = str(LANE_DIR)
    if p == lane or p.startswith(lane + "/"):
        return True
    if LANE and TEAM_ROOT and re.match(lane_tree_re(), p):
        return True
    return bool(TEAM_ROOT) and p.startswith(str(TEAM_ROOT) + "/") and "/.claude/worktrees/" in p
