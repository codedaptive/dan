from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.team_repository import team_repository


def other_repository(ctx: Session, folder: str | Path) -> bool:
    return not team_repository(ctx, folder, unknown=True)
