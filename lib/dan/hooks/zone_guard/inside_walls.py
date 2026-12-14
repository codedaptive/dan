from dan.hooks.zone_guard.classify import classify

from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.protected import protected
from dan.hooks.zone_guard.worktree_root import worktree_root


def inside_walls(ctx, p):
    """Whether the package-manager check counts the resolved path p as inside the session's walls. A session with no
    lane worktree (the orchestrator, a designer, Kong) has no zone, so for it inside is a git worktree under ~/devlop
    or ~/dev_docs; a lane's inside is its zone and the paths the team's allow list lists for its runs (guard_allow)."""
    if not ctx.SWT:
        return protected(ctx, p) and worktree_root(ctx, p) is not None
    return classify(ctx, p) == "zone" or guard_allowed(ctx, p, "run")
