from __future__ import annotations

host: object


def queue_zone_moves(team: Team, zone: str, change: str, step: str) -> None:
    queued = getattr(team, "zone_moves_after_lock", None)
    if queued is None:
        host.move_published_zones(team, zone, change, step)
    else:
        queued.append((zone, change, step))
