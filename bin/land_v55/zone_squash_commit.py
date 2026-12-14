from __future__ import annotations

host: object


def zone_squash_commit(team: Team, zone: str) -> str | None:
    """The current commit ID of the zone's squash out (zone_squash's change, resolved), or None when the zone has none
    or its change does not resolve, so one such zone never stops the others. For a `docs:<request>` key, the commit of
    its request squash ref (request_squash_ref), or None once the ref is gone."""
    if zone.startswith("docs:"):
        ref = host.request_squash_ref(team, zone)
        return None if ref is None else ref[1]
    return host.squash_commit(team, host.zone_squash(team, zone))
