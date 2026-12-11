from __future__ import annotations

from typing import Mapping, Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _LaneTeam(Protocol):
    """What lane_start reads of a team (bin/codeteam's Team)."""
    integration: str

    @property
    def lab(self) -> bool: ...

    @property
    def target(self) -> str: ...


def lane_start(t: _LaneTeam, rec: Mapping) -> str:
    """Where cmd_init cuts a lane's worktree. A ref lane keeps its ref. Under [land] v55 the branch line has no
    exchange (S-39/S-42), so a lane is cut from integration; a lab has no integration branch and takes its push-up
    target, the base. Off v55 a lane is cut from its push-up target (Team.target: exchange, or a lab's base)."""
    if rec.get("ref"):
        return rec["ref"]
    if host.land_v55(t) and not t.lab:
        return t.integration
    return t.target
