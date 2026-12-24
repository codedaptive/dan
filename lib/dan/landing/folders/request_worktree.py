from pathlib import Path

from dan.landing.folders.wrong_branch import WrongBranch
from dan.model.errors import GitError, JjError
from dan.model.git import Worktree
from dan.ports.landing import LandingPorts


def request_worktree(ports: LandingPorts, repo: Path, tree: Path, zone: str, workspace: str) -> Worktree | None:
    path = ports.files.resolve(tree)
    try:
        trees = ports.git_history.worktrees(str(repo))
    except GitError as error:
        raise JjError(f'{tree}: cannot list worktrees: {error}') from error
    expected = f'refs/heads/req/{zone}/{workspace}'
    for worktree in trees:
        if ports.files.resolve(Path(worktree.path)) != path:
            continue
        if worktree.branch != expected:
            raise WrongBranch(tree, worktree.branch, expected)
        return worktree
    return None
