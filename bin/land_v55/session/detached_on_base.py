"""detached_on_base: whether a [land] v55 team's base checkout is detached on proven code, for cmd_init.

docs/design/SPEC-branch-flow-v5.5.md line 8: "Every folder starts from proven code: origin"; line 19: origin is the
team's base branch; line 10: origin is never rolled back, so any ancestor of the base is proven code too. G8 publishes
with `git checkout --detach <base>` (§9 step 8), so a v5.5 live checkout is usually detached at the base's commit;
init accepts that, or a detached HEAD on an ancestor of the base, as well as the base branch checked out.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _RepoBase(Protocol):
    """What detached_on_base reads of a team: its base checkout and its base branch's name."""
    repo: Path
    base: str


def detached_on_base(t: _RepoBase) -> bool:
    """True when t.repo's HEAD is detached on refs/heads/<t.base>'s commit or an ancestor of it; False otherwise,
    including when the base branch or HEAD names no commit."""
    if host.head_branch(t.repo) != "":
        return False
    base = _commit(t.repo, f"refs/heads/{t.base}")
    head = _commit(t.repo, "HEAD")
    return bool(base and head) and \
        host.git(t.repo, "merge-base", "--is-ancestor", head, base, check=False).returncode == 0


def _commit(repo: Path, ref: str) -> str:
    """The full sha ref names, or "" when it names no commit."""
    r = host.git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""
