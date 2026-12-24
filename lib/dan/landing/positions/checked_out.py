from pathlib import Path

from dan.ports.landing import LandingPorts


def checked_out_in(ports: LandingPorts, repo: Path, ref: str) -> list[str]:
    return [tree.path for tree in ports.git_history.worktrees(str(repo)) if tree.branch == ref]
