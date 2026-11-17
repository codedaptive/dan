"""v55_provision: cmd_init's [land] v55 checks and checkouts, as one plan cmd_init follows.

The base check. A colocated jj checkout's git HEAD is the working copy's parent, usually detached, so there is no
branch to compare with the base: init checks it with jj_base_problem (HEAD is the base bookmark or an ancestor of it)
instead of head_branch. A v55 team's checkout without .jj gets no check here and cmd_init compares the branch as
always.

The checkouts. The branch line has no exchange branch, and integration has a branch but no checkout: Team.assistant_cwd
sends integration's sessions to their session folders. Only design has a tier checkout. A zone-folder lane has no
standing worktree, only work order trees. A lane that does get a standing worktree is cut from integration (its ref
for a ref lane; a lab, with no integration branch, from the base). cmd_init's root_links still go in its lane folder
and requests/, and none beside an exchange or integration checkout.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _V55Team(Protocol):
    """What v55_provision and its _Plan read of a team (bin/codeteam's Team); a superset of jj_base_problem's _RepoBase."""
    repo: Path
    base: str
    integration: str

    @property
    def lab(self) -> bool: ...


class _Plan:
    """What cmd_init does differently for a v55 team; truthy, so cmd_init can test the plan itself."""

    tiers = ["design"]

    def __init__(self, t: _V55Team, base_checked: bool) -> None:
        self._t = t
        self.base_checked = base_checked

    def branch_line(self, team) -> None:
        """Integration's branch from the base and its backup; a lab has no branch line."""
        if self._t.lab:
            return
        host.ensure_branch(self._t, team, self._t.integration, self._t.base)
        host.backup(self._t, self._t.integration)

    def standing_worktree(self, rec) -> bool:
        """Whether the lane gets a standing worktree: every lane but a zone-folder lane."""
        return not host._zone_folder_lane(self._t, rec)

    def lane_start(self, rec) -> str:
        """Where a lane's worktree is cut: its ref, else a lab's base, else integration (v5.5 has no exchange:
        S-39/S-42)."""
        if rec.get("ref"):
            return rec["ref"]
        return self._t.base if self._t.lab else self._t.integration


def v55_provision(t: _V55Team) -> _Plan | None:
    """None when [land] v55 is off. Else checks a jj checkout's base (exits with the problem) and returns the plan."""
    if not host.land_v55(t):
        return None
    jj = (t.repo / ".jj").is_dir()
    if jj and (problem := host.jj_base_problem(t)):
        host.sys.exit(problem)
    return _Plan(t, base_checked=jj)
