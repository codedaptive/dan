from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.git_common_dir import git_common_dir
from dan.hooks.zone_guard.live_checkout import live_checkout
from dan.hooks.zone_guard.team_repository_folder import team_repository_folder


def _nested_worktree(files, root: Path) -> bool:
    pending = [root]
    while pending:
        folder = pending.pop()
        if files.is_link(folder):
            continue
        for name in files.list_folder(folder):
            if name == ".git":
                if folder != root:
                    return True
                continue
            child = folder / name
            if files.is_dir(child):
                pending.append(child)
    return False


def _outside_team(ctx: Session, path: Path, team: str) -> bool:
    found = False
    for ancestor in (path, *path.parents):
        if not ctx.ports.files.exists(ancestor / ".git"):
            continue
        common = git_common_dir(ctx, ancestor)
        if common is None or common == team:
            return False
        found = True
    return found


def other_repository(ctx: Session, folder: str | Path, destructive: bool = False) -> bool:
    """Exempt only known non-team worktrees outside the live checkout, never a removal containing a worktree."""
    files = ctx.ports.files
    try:
        if live_checkout(ctx, folder):
            return False
        path = Path(files.realpath(folder))
        repo = team_repository_folder(ctx)
        if repo is None:
            return False
        team = git_common_dir(ctx, repo)
        if team is None or not _outside_team(ctx, path, team):
            return False
        return not (destructive and files.is_dir(path) and _nested_worktree(files, path))
    except OSError:
        return False
