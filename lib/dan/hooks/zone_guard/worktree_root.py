import re
from pathlib import Path


from dan.hooks.zone_guard.lane_tree_re import lane_tree_re


def worktree_root(ctx, p):
    """The nearest folder at or above p with a .git entry, stopping before LANE_DIR or
    TEAM_ROOT if encountered; otherwise recognize a standing, request, work-order
    (wo/<lane>/<name>), zone-folder (zwt/<lane>) or .claude/worktrees tree by position,
    even if absent, or return None. SWT must be the
    standing workcrews/<lane>/<swt> worktree, including for a subagent in a work-order
    tree, so TEAM_ROOT is the team folder."""
    cur = Path(p)
    for a in [cur, *cur.parents]:
        if ctx.LANE_DIR and str(a) in (str(ctx.LANE_DIR), str(ctx.TEAM_ROOT)):
            break
        if ctx.ports.files.exists(a / '.git'):
            return a
    if ctx.LANE_DIR:
        m = re.match(re.escape(str(ctx.LANE_DIR)) + r"/(requests/[^/]+|" + re.escape(Path(ctx.SWT).name) + r")(/|$)", str(p))
        if m:
            return ctx.LANE_DIR / m.group(1)
        m = re.match(lane_tree_re(ctx), str(p)) if ctx.LANE else None
        if m:
            return Path(m.group(1))
    m = re.match(r"(.*/\.claude/worktrees/[^/]+)(/|$)", str(p))
    return Path(m.group(1)) if m else None
