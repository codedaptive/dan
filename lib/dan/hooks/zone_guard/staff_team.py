from pathlib import Path

from dan.hooks.zone_guard.named_team_root import named_team_root


def staff_team(ctx) -> Path | None:
    """The team root the manifest names, resolved; None when it names none, names one that is not absolute, or cannot
    be read."""
    root = named_team_root(ctx)
    if root is None or not root.is_absolute():
        return None
    try:
        return ctx.resolved(root)
    except (OSError, ValueError, RuntimeError):
        return None
