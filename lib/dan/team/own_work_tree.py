"""own_work_tree: whether a folder is its own git work tree's top level."""
from pathlib import Path

from dan.model.errors import GitError


def own_work_tree(git, files, folder: Path) -> bool:
    """zone.mk cleans under `git rev-parse --show-toplevel`, so a folder inside an enclosing repo would clean that
    repo's top level: only a folder that is its own work tree's top level is cleaned (resolved, as macOS's /var is
    /private/var). codeteam2 halt and the clean after an idle exit both ask."""
    try:
        top = git.root(str(folder))
    except GitError:
        return False
    return files.resolve(top.strip()) == files.resolve(folder)
