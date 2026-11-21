from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def head_branch(wt) -> str:
    """The branch a worktree is on, or "" when it is detached."""
    r = host.git(wt, "symbolic-ref", "-q", "--short", "HEAD", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""
