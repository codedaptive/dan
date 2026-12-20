from dan.hooks.zone_guard.classify import classify

from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.protected import protected
from dan.hooks.zone_guard.worktree_root import worktree_root


def inside_walls(ctx, p):
    if not ctx.SWT:
        return protected(ctx, p) and worktree_root(ctx, p, staff_position=False) is not None
    return classify(ctx, p) == "zone" or guard_allowed(ctx, p, "run")
