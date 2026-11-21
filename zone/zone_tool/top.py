"""The worktree's top folder."""
from pathlib import Path

from zone_tool.git import git


def top():
    return Path(git("rev-parse", "--show-toplevel").strip())
