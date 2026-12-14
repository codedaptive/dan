"""git_dir: a worktree's git folder, found without running git."""
from pathlib import Path


def git_dir(ports, worktree):
    """A worktree's git folder, without running git: its .git folder, or the folder a .git file names."""
    dot = Path(worktree) / ".git"
    if ports.files.is_dir(dot):
        return str(dot)
    try:
        line = ports.files.read_text(dot).splitlines()[0]
    except (OSError, IndexError):
        return None
    if not line.startswith("gitdir:"):
        return None
    return str(ports.files.resolve(Path(worktree) / line.split(":", 1)[1].strip()))
