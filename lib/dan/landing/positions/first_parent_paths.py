from pathlib import Path

from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts


def first_parent_paths(ports: LandingPorts, repo: Path, commit: str) -> list[str]:
    """The paths commit changes against its first parent (every path of a root commit), renames as delete and add."""
    return git(
        ports, repo, "diff-tree", "--root", "--diff-merges=first-parent", "--no-commit-id",
        "-r", "--no-renames", "--name-only", commit,
    ).stdout.splitlines()
