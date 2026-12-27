from dan.hooks.session import Session
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root


def lane_top(ctx: Session, gcwd: str | None) -> str | None:
    if gcwd is None:
        return None
    folder = resolve(ctx, gcwd, ctx.SWT)
    return str(worktree_root(ctx, folder) or folder)
