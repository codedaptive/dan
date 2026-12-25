from pathlib import Path

from dan.hooks.zone_guard.named_team_root import named_team_root


def placed_team(ctx) -> Path | None:
    root = named_team_root(ctx)
    if root is None:
        return None
    try:
        return ctx.resolved(root)
    except (OSError, ValueError, RuntimeError):
        return None
