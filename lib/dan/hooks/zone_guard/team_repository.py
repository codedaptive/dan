from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.git_common_dir import git_common_dir
from dan.hooks.zone_guard.team_repository_folder import team_repository_folder
from dan.hooks.zone_guard.worktree_root import worktree_root


def _live(ctx, folder) -> bool:
    live = ctx.ports.files.realpath(ctx.CT_HOME).casefold()
    folded = str(ctx.ports.files.realpath(folder)).casefold()
    return folded == live or folded.startswith(live + "/")


def team_repository(ctx: Session, folder: str | Path, *, unknown: bool = False) -> bool:
    """Whether `folder` is in the live checkout (CT_HOME) or in a worktree whose git common dir is the team
    repository's (the manifest's repo, else the session's SWT). Return `unknown` if Git cannot identify either."""
    if _live(ctx, folder):
        return True
    root, repo = worktree_root(ctx, folder), team_repository_folder(ctx)
    if root is None or repo is None:
        return unknown
    mine = git_common_dir(ctx, root)
    if mine is None:
        return unknown
    team = git_common_dir(ctx, repo)
    return unknown if team is None else mine == team
