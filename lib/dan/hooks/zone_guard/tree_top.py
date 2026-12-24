from pathlib import Path


def tree_top(p: Path, team: Path, lane: str | None = None) -> Path | None:
    if not p.is_relative_to(team):
        return None
    parts = p.relative_to(team).parts
    if len(parts) < 2 or (lane is not None and parts[1] != lane):
        return None
    if parts[0] == "zwt":
        return team.joinpath(*parts[:2])
    if len(parts) < 3:
        return None
    if parts[0] == "wo" or (parts[0] == "workcrews" and parts[2] == f"repo-{parts[1]}"):
        return team.joinpath(*parts[:3])
    return None
