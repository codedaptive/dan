from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.git_common_dir import git_common_dir
from dan.hooks.zone_guard.live_checkout import live_checkout
from dan.hooks.zone_guard.team_repository_folder import team_repository_folder
from dan.hooks.zone_guard.worktree_root import worktree_root


def team_repository(ctx: Session, folder: str | Path) -> bool:
    """Whether `folder` is in the live checkout (CT_HOME) or in a worktree whose git common dir is the team
    repository's (the manifest's repo, else the session's SWT). Return False if Git cannot identify either."""
    if live_checkout(ctx, folder):
        return True
    root, repo = worktree_root(ctx, folder), team_repository_folder(ctx)
    if root is None or repo is None:
        return False
    mine = git_common_dir(ctx, root)
    return mine is not None and mine == git_common_dir(ctx, repo)
