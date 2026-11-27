from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def gone_workspace(team: Team, tree: Path) -> bool:
    """Whether tree is a folder whose request workspace is gone: a real directory (not a symlink) that is not a jj
    workspace of team.repo (jj_workspace_of) and has no .git entry, so neither jj nor git can remove it."""
    return (tree.is_dir() and not tree.is_symlink() and not host.jj_workspace_of(team, tree)
            and not host.os.path.lexists(tree / ".git"))
