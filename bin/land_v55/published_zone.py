from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_zone(team: Team, C: str) -> str | None:
    """The zone whose squash the publish of C put on base, from PUBLISHED_FILE (the first row at C, when a batch
    published it); None when C is not a publish."""
    return next((row["zone"] for row in host.published_rows(team) if row["commit"] == C), None)
