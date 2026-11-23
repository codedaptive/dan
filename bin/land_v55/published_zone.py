from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_zone(team: Team, C: str) -> str | None:
    """The zone whose squash the publish of C put on base, from PUBLISHED_FILE; None when C is not a publish or when
    several rows (a batch) share C, since the commit alone does not say which member's squash broke it."""
    zones = [row["zone"] for row in host.published_rows(team) if row["commit"] == C]
    return zones[0] if len(zones) == 1 else None
