"""init_tiers: the tiers cmd_init provisions, design first.

A v5.4 landing team and a v5.5 team have design's checkout only: codeteam-land moves integration and the landing
branch itself and refuses every queue-run while a worktree other than a lab's base checkout holds one of them (v5.5
has no exchange either). Every other team provisions each of its tiers (Team.tiers: a lab has design only).
"""
from __future__ import annotations

from typing import Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _TierTeam(Protocol):
    """What init_tiers reads of a team (bin/codeteam's Team)."""

    def tiers(self) -> list[str]: ...


def init_tiers(t: _TierTeam, v55: object) -> list[str]:
    """["design"] under [land] v55 (v55 is cmd_init's plan, truthy) or for a landing team; else t.tiers()."""
    if v55 or host.landing(t):
        return ["design"]
    return t.tiers()
