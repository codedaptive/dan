from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_at_commit(team: Team, commit: str, cfg: Path, what: str | None) -> str | None:
    """The first of v55_zones with a folder under zwt/ whose squash out is at commit (zone_squash_commit); else die
    (exit 5) with `<what>: no zone's squash out is at <commit>`, or, with what None, None."""
    # Only zones with a folder are asked: squash_out runs jj in the zone's folder.
    zone = next((z for z in host.v55_zones(team)
                 if (team.root / "zwt" / z).is_dir() and host.zone_squash_commit(team, z, cfg) == commit), None)
    if zone is None and what is not None:
        host.die(f"{what}: no zone's squash out is at {commit}")
    return zone
