"""init_worktrees: the worktrees cmd_init would create, as (path, branch), for its dry run.

In cmd_init's order: the tier checkouts after design (none for a lab), each lane's standing worktree (under [land]
v55 a zone-folder lane has none), then each pin (at its recorded path, else its default). A path that already exists
is reused, not created, so it is left out.
"""
from __future__ import annotations

from pathlib import Path
from typing import Mapping, Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _InitTeam(Protocol):
    """What init_worktrees reads of a team (bin/codeteam's Team)."""
    pins: Mapping

    @property
    def lab(self) -> bool: ...

    def tier_wt(self, tier: str) -> Path: ...

    def tier_branch(self, tier: str) -> str: ...

    def pin_path(self, name: str) -> Path: ...

    def pin_branch(self) -> str: ...


def init_worktrees(t: _InitTeam, team: Mapping, chosen: Mapping, v55: object) -> list[tuple[Path, str]]:
    """Each worktree cmd_init would create, with its branch; the lanes are the recorded ones with chosen merged in,
    since the dry run returns before cmd_init records them. The lane and pin lists mirror cmd_init's loops, which
    interleave other steps per worktree, so a change to which worktrees cmd_init creates changes this list too."""
    tiers = [(t.tier_wt(x), t.tier_branch(x)) for x in host.init_tiers(t, v55)[1:]]
    lanes = [(host.lane_wt(t, n, r), host.lane_branch(t, n, r)) for n, r in {**team["lanes"], **chosen}.items()
             if not v55 or v55.standing_worktree(r)]
    pins = [(host.Path(rec["path"]) if (rec := team.get("pins", {}).get(name)) else t.pin_path(name), t.pin_branch())
            for name in t.pins]
    return [(path, branch) for path, branch in [*tiers, *lanes, *pins] if not host.os.path.exists(path)]
