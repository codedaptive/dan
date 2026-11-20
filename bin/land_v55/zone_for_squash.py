from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_for_squash(team: Team, change_id: str, cfg: Path, what: str) -> str:
    """The first of v55_zones with a folder under zwt/ whose squash out is change_id; else die (exit 5) with
    `<what>: no zone's squash record holds <change_id>`."""
    # Only zones with a folder are asked: squash_out runs jj in the zone's folder.
    zone = next((z for z in host.v55_zones(team)
                 if (team.root / "zwt" / z).is_dir() and host.zone_squash(team, z, cfg) == change_id), None)
    if zone is None:
        host.die(f"{what}: no zone's squash record holds {change_id}")
    return zone
