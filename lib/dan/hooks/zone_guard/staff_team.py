from pathlib import Path

from dan.hooks.zone_guard.named_team_root import named_team_root
from dan.hooks.zone_guard.placed_team import placed_team


def staff_team(ctx) -> Path | None:
    """The team root the manifest names, resolved; None when it names none, names one that is not absolute, or cannot
    be read."""
    root = named_team_root(ctx)
    return placed_team(ctx) if root is not None and root.is_absolute() else None
