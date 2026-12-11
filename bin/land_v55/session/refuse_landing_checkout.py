"""refuse_landing_checkout: ensure_worktree's refusal to put a worktree on a branch codeteam-land moves.

A landing team's integration and landing branches are moved by codeteam-land, which refuses every queue-run while a
worktree other than a lab's base checkout holds either of them, so no worktree this makes in the team's own repository
may be on one (a lab's base checkout is never made here).
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _LandingTeam(Protocol):
    """What refuse_landing_checkout reads of a team (bin/codeteam's Team)."""
    repo: Path
    integration: str


def refuse_landing_checkout(t: _LandingTeam, branch: str, repo: Path) -> None:
    """Exit when a landing team's worktree of its own repository would be on integration or the landing branch."""
    if host.landing(t) and repo == t.repo and branch in (t.integration, host.landing_branch(t)):
        host.sys.exit(f"refusing a worktree on '{branch}': codeteam-land moves that branch and refuses every "
                      "queue-run while a worktree holds it")
