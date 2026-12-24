from pathlib import Path

from dan.landing.folders.request_worktree import request_worktree
from dan.ports.landing import LandingPorts


def remove_owned_folder(ports: LandingPorts, repo: Path, tree: Path, zone: str, workspace: str) -> bool:
    if request_worktree(ports, repo, tree, zone, workspace) is None:
        return False
    ports.history.wuji.remove(repo, tree)
    return True
