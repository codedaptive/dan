"""clean_idle_lane: the build output of a lane's zone folder removed after the lane was ended for idleness."""
from pathlib import Path
from types import SimpleNamespace

from dan.manifest.landing import landing
from dan.model.team import Session
from dan.team.constants import CT_HOME
from dan.team.own_work_tree import own_work_tree

from .start_zone_clean import start_zone_clean


def clean_idle_lane(ports, team, session: Session, log) -> None:
    """Starts zone-clean in the lane's zone folder: `<root>/zwt/<key>` when the team lands ([land] enabled), else the
    lane's standing worktree (work order folders are never this lane's). A staff session is left alone. A folder
    that does not exist, is not its own work tree's top level, or has a process working in it is skipped with one
    log line. Nothing raises: an error is logged, so the tick goes on."""
    if session.kind != "lane":
        return
    try:
        folder = _zone_folder(team, session.key)
        why = _skip_reason(ports, folder)
        if why:
            log(f"clean {session.display}: {folder} skipped ({why})")
        elif start_zone_clean(ports, folder, CT_HOME):
            log(f"clean {session.display}: zone-clean started in {folder} after its idle exit")
    except Exception as e:
        log(f"clean {session.display}: {type(e).__name__}: {e}")


def _zone_folder(team, key: str) -> Path:
    if landing(SimpleNamespace(m=team.data.manifest)):
        return team.data.root / "zwt" / key
    return team.ports.seats.lane_paths(key, team.team_json()["lanes"][key]).worktree


def _skip_reason(ports, folder: Path) -> str | None:
    if not ports.files.is_dir(folder):
        return "no such folder"
    if not own_work_tree(ports.git, ports.files, folder):
        return "not its own work tree"
    if ports.ledger.someone_inside(folder):
        return "a process is working there"
    return None
