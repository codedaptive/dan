from __future__ import annotations

host: object


def zone_squash(team: Team, zone: str) -> str | None:
    """The change ID of the zone's squash out onto base (settled S-2), or None; asked in team.repo, so no zone folder's
    working copy is snapshotted while a ZIT or a join runs there. For a `docs:<request>` key, the change ID of its
    request squash (request_squash_ref), or None once its ref is gone."""
    if zone.startswith("docs:"):
        ref = host.request_squash_ref(team, zone)
        return None if ref is None else ref[2]
    return host.codeteam_jj.squash_out(team.repo, team.repo, team.m.get("base", "main"), f"zone/{zone}")
