from __future__ import annotations

host: object


def not_joined(result: host.codeteam_jj.JoinResult, tree: str, bookmark: str, zone_before: str, tip: str) -> bool:
    """Honor an explicit non-join and verify a reported join against the locked zone and request tip."""
    return result.status == "not-joined" or (
        result.status == "joined" and not host.zone_took_request(tree, bookmark, zone_before, tip))
