from pathlib import Path

from dan.paths.state_root import state_root
from dan.ports.files import Files
from dan.runtime.team import TEAM_LINKS


def adopt_old_team_links(files: Files, home: Path) -> None:
    old = home / "devlop" / TEAM_LINKS
    if not files.is_dir(old) or files.is_link(old):
        return
    new = state_root(home) / TEAM_LINKS
    files.ensure_folder(new)
    for name in files.list_folder(old):
        target = new / name
        if files.exists(target) or files.is_link(target):
            continue
        try:
            files.move_atomic(old / name, target)
        except OSError:
            continue
    if not files.list_folder(old):
        files.remove_tree(old)
