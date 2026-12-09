"""hold_squash: hold a v5.5 squash out of every batch, and refuse a land-change that names it, until it is released
(land-hold CHANGE --because WHY)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_squash(team: Team, change: str, because: str) -> None:
    """Record a hold on the squash change resolves to: hold_target finds its change ID and zone (exit 5 on an unknown
    name or one that is no zone's squash out, exit 1 on another library fault), then save_hold records it with who,
    when and why. batch_queue then leaves that zone, and any landing set holding it, out of the batch, and land-change
    refuses the change by name."""
    host.save_hold(team, *host.hold_target(team, change, what=f"land-hold {change}"), because)
