from pathlib import Path

from dan.model.handoff_path import OLD_HANDOFF_PATH
from dan.model.handoffs_dir import HANDOFFS_DIR


def memory_path(
    path: str, *, team_home: Path | None, devlop: Path | None, own_home: Path | None, seat: str,
) -> tuple[str, str] | None:
    target = Path(path.casefold())
    root = Path(str(devlop).casefold()) if devlop is not None else None
    if target.parts[-3:-1] == OLD_HANDOFF_PATH.parts[:-1] and target.name.startswith(OLD_HANDOFF_PATH.name):
        if own_home is not None and target.parents[2] == Path(str(own_home).casefold()):
            return "handoff", seat
        return "old-handoff", Path(path).parents[2].name
    if team_home is None or root is None:
        return None
    return _team_path(path, target, Path(str(team_home).casefold()), root)


def _team_path(path, target, home, root):
    if target.parent == home / HANDOFFS_DIR and target.suffix == ".md":
        return "handoff", Path(path).stem
    if not target.is_relative_to(root):
        return None
    match target.relative_to(root).parts:
        case (team, "team", "ledger", *_) if Path(team).match("team-?*"):
            if root / team / "team" != home:
                return "ledger", Path(path).parts[len(root.parts)]
    return None
