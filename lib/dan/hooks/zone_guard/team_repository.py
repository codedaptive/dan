from dan.hooks.zone_guard.git_common_dir import git_common_dir
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.hooks.zone_guard.worktree_root import worktree_root


def _live(ctx, folder) -> bool:
    live = ctx.ports.files.realpath(ctx.CT_HOME).casefold()
    folded = str(ctx.ports.files.realpath(folder)).casefold()
    return folded == live or folded.startswith(live + "/")


def _repository(ctx):
    repo = cached_manifest(ctx).get("repo")
    if isinstance(repo, str) and repo:
        return ctx.expanded(repo)
    return ctx.SWT or None


def team_repository(ctx, folder) -> bool:
    """Whether `folder` is in the live checkout (CT_HOME) or in a worktree whose git common dir is the team
    repository's (the manifest's repo, else the session's SWT)."""
    if _live(ctx, folder):
        return True
    root, repo = worktree_root(ctx, folder), _repository(ctx)
    if root is None or repo is None:
        return False
    mine = git_common_dir(ctx, root)
    return mine is not None and mine == git_common_dir(ctx, repo)
