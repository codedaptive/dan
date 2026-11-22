from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def member_set(team: Team, change_id: str, zones: dict[str, str] | None, cfg: Path) -> tuple[str | None, str | None]:
    """A batch member's zone and the name of the landing set holding that zone (zone_set, SPEC v5.5 §17), or None
    for a zone in no set. The zone is the one `zones` ({change_id: zone}, batch_queue's queue) names when given:
    taken when the change was queued, it still finds the set of a member withdrawn since, so that member's set waits
    whole. Without `zones` it is the zone whose squash out the change is now (zone_for_squash); (None, None) when no
    zone's is."""
    if zones is not None:
        zone = zones[change_id]
    else:
        try:
            zone = host.zone_for_squash(team, change_id, cfg, f"land-change {change_id}")
        except SystemExit:
            return None, None
    held = host.zone_set(team, zone)
    return zone, None if held is None else held["name"]
