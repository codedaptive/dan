from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_squash_commit(team: Team, zone: str) -> str | None:
    """The current commit ID of the zone's squash out (zone_squash's change, resolved), or None when the zone has none
    or its change does not resolve, so one such zone never stops the others."""
    return host.squash_commit(team, host.zone_squash(team, zone))
