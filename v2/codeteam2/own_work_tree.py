"""own_work_tree: whether a folder is its own git work tree's top level."""
import subprocess
from pathlib import Path


def own_work_tree(folder: Path) -> bool:
    """zone.mk cleans under `git rev-parse --show-toplevel`, so a folder inside an enclosing repo would clean that
    repo's top level: only a folder that is its own work tree's top level is cleaned (resolved, as macOS's /var is
    /private/var). codeteam2 halt and the clean after an idle exit both ask."""
    top = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return top.returncode == 0 and Path(top.stdout.strip()).resolve() == folder.resolve()
