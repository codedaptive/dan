from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_squash(team: Team, zone: str, cfg: Path) -> str | None:
    """The change ID of the zone's squash out onto base (settled S-2), or None; asked in team.repo, so no zone folder's
    working copy is snapshotted while a ZIT or a join runs there."""
    return host.codeteam_jj.squash_out(team.repo, team.repo, team.m.get("base", "main"), f"zone/{zone}", config=cfg)
