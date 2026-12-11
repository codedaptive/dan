from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def detached_worktrees(t, team):
    """Every worktree codeteam knows of that is not on a branch."""
    paths = [t.repo, *[host.Path(w["path"] if isinstance(w, dict) else w)
                       for w in team.get("created_worktrees", [])]]
    return [p_ for p_ in paths if p_.exists() and not host.head_branch(p_)]
