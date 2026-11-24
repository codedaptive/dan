from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_squash_commit(team: Team, zone: str, cfg: Path) -> str | None:
    """The current commit ID of the zone's squash out (zone_squash's change, resolved), or None when the zone has none
    or its change does not resolve to one commit (a divergent squash), so one divergent zone never stops the others."""
    change_id = host.zone_squash(team, zone, cfg)
    if change_id is None:
        return None
    try:
        return host.codeteam_jj.resolve_revision(team.repo, change_id, config=cfg)[1]
    except host.codeteam_jj.JjError:
        return None
