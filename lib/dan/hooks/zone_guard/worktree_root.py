import re
from pathlib import Path

from dan.hooks.zone_guard.placed_team import placed_team
from dan.hooks.zone_guard.tree_top import tree_top


def _lane_root(ctx, p: Path) -> Path | None:
    m = re.match(re.escape(str(ctx.LANE_DIR)) + r"/(requests/[^/]+|" + re.escape(Path(ctx.SWT).name) + r")(/|$)", str(p))
    if m:
        return ctx.LANE_DIR / m.group(1)
    return tree_top(p, ctx.TEAM_ROOT, ctx.LANE) if ctx.LANE else None


def worktree_root(ctx, p: str | Path, *, staff_position: bool = True) -> Path | None:
    cur = Path(p)
    for a in [cur, *cur.parents]:
        if ctx.LANE_DIR and a in (ctx.LANE_DIR, ctx.TEAM_ROOT):
            break
        if ctx.ports.files.exists(a / '.git'):
            return a
    root = None
    if ctx.LANE_DIR:
        root = _lane_root(ctx, cur)
    elif staff_position and (team := placed_team(ctx)):
        root = tree_top(cur, team)
    if root is not None:
        return root
    m = re.match(r"(.*/\.claude/worktrees/[^/]+)(/|$)", str(p), re.S)
    return Path(m.group(1)) if m else None
