"""jj_base_problem: v55_provision's check, for cmd_init, of a [land] v55 team's colocated jj checkout.

docs/design/SPEC-branch-flow-v5.5.md line 8: "Every folder starts from proven code: origin"; line 19: origin is the
team's base branch; line 10: origin is never rolled back, so any ancestor of the base is proven code too. In a
colocated jj repo git's HEAD is the working copy's parent (@-), usually detached (jj leaves it on the base branch
when @- is already that commit), so init asks for HEAD to be the base bookmark or an ancestor of it instead of
asking for a checked-out branch. It reads through git, never jj, so init writes nothing to a live repo's jj
operation log.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _RepoBase(Protocol):
    """What jj_base_problem reads of a team: its base checkout, its base branch's name and its parsed manifest (for
    history_words)."""
    repo: Path
    base: str
    m: dict


def jj_base_problem(t: _RepoBase) -> str:
    """"" when t.repo's HEAD is the base bookmark t.base or an ancestor of it; else one line saying what is wrong."""
    base = _commit(t.repo, f"refs/heads/{t.base}")
    if not base:
        return f"{t.repo}: there is no {t.base} bookmark; init needs the base bookmark {t.base}"
    start = host.history_words(t)["start_on_base"]
    head = _commit(t.repo, "HEAD")
    if not head:
        return f"{t.repo}: no commit is checked out; start the working copy on {t.base} ({start} {t.base})"
    if host.git(t.repo, "merge-base", "--is-ancestor", head, base, check=False).returncode == 0:
        return ""
    return (f"{t.repo}: HEAD {head[:8]} is not on the base {t.base} ({base[:8]}); "
            f"start the working copy on {t.base} ({start} {t.base})")


def _commit(repo, ref) -> str:
    """The full sha ref names, or "" when it names no commit."""
    r = host.git(repo, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""
