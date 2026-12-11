"""The worktree's absolute git folder."""
from pathlib import Path

from zone_tool.git import git


def git_dir(root):
    return Path(git("rev-parse", "--absolute-git-dir", cwd=root).strip())
