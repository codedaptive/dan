"""Preserve Git's search order while making installed git-lfs tools reachable."""
from collections.abc import Callable
from pathlib import Path


def session_git_path(path: str, is_dir: Callable[[str], bool]) -> str:
    """Add missing directories immediately after Homebrew, or prepend them when it is absent."""
    brew = "/opt/homebrew/bin"
    parts = path.split(":")
    missing = [directory for directory in (brew, "/usr/local/bin") if directory not in parts and is_dir(directory)]
    at = parts.index(brew) + 1 if brew in parts else 0
    return ":".join(parts[:at] + missing + parts[at:])


def git_dir(files, worktree):
    """A worktree's git folder, without running git: its .git folder, or the folder a .git file names."""
    dot = Path(worktree) / ".git"
    if files.is_dir(dot):
        return str(dot)
    try:
        line = files.read_text(dot).splitlines()[0]
    except (OSError, IndexError):
        return None
    if not line.startswith("gitdir:"):
        return None
    return str(files.resolve(Path(worktree) / line.split(":", 1)[1].strip()))


def checkout_name(url, common):
    """Prefer origin over a renamed clone, sharing names across linked worktrees."""
    if url:
        return url.rstrip("/").split("/")[-1].split(":")[-1].removesuffix(".git")
    return common.parent.name if common.name == ".git" else common.name.removesuffix(".git")
