"""v55_provision: cmd_init's [land] v55 checkout plan, which cmd_init follows.

The checkouts. The branch line has no exchange branch, and integration has a branch but no checkout: Team.assistant_cwd
sends integration's sessions to their session folders. Only design has a tier checkout. A zone-folder lane has no
standing worktree, only work order trees; cmd_init's root_links still go in its lane folder and requests/, and none
beside an exchange or integration checkout.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _V55Team(Protocol):
    """What v55_provision and its _Plan read of a team (bin/codeteam's Team)."""
    repo: Path
    base: str
    integration: str
    m: dict

    @property
    def lab(self) -> bool: ...


class _Plan:
    """What cmd_init does differently for a v55 team; truthy, so cmd_init can test the plan itself."""

    def __init__(self, t: _V55Team) -> None:
        self._t = t

    def branch_line(self, team) -> None:
        """Integration's branch from the base and its backup; a lab has no branch line."""
        if self._t.lab:
            return
        host.ensure_branch(self._t, team, self._t.integration, self._t.base)
        host.backup(self._t, self._t.integration)

    def standing_worktree(self, rec) -> bool:
        """Whether the lane gets a standing worktree: every lane but a zone-folder lane."""
        return not host._zone_folder_lane(self._t, rec)


def v55_provision(t: _V55Team) -> _Plan | None:
    """None when [land] v55 is off; else the plan."""
    if not host.land_v55(t):
        return None
    return _Plan(t)
