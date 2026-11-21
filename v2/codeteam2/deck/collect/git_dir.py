"""git_dir: a worktree's git folder, found without running git."""
from pathlib import Path


def git_dir(worktree):
    """A worktree's git folder, without running git: its .git folder, or the folder a .git file names."""
    dot = Path(worktree) / ".git"
    if dot.is_dir():
        return str(dot)
    try:
        line = dot.read_text().splitlines()[0]
    except (OSError, IndexError):
        return None
    if not line.startswith("gitdir:"):
        return None
    return str((Path(worktree) / line.split(":", 1)[1].strip()).resolve())
