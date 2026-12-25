from pathlib import Path

from dan.hooks.zone_guard.staff_team import staff_team


def hand_step_folder(ctx) -> Path | None:
    team = staff_team(ctx)
    return team / "team" / "hand-steps" if team and team.is_absolute() else None
