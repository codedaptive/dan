from __future__ import annotations

from dan.model.errors import GitError
from dan.ports.git import GitWorktrees


def verified_codex_repo_root(git: GitWorktrees, repo: str, cwd: str) -> str | None:
    try:
        trees = git.worktrees(repo)
    except GitError:
        return None
    linked = (tree.path for tree in trees[1:] if not tree.prunable)
    return repo if cwd != repo and cwd in linked else None
