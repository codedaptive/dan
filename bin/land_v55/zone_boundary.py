from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_boundary(rec: dict, zone: str, cfg: Path) -> str:
    """The zone commit a request's own commits sit on, to record as zone_boundary: zone, the zone commit read under
    the ZIT lock, unless zone is one of the request's own commits (a joined request's bookmark is its last commit),
    when the recorded boundary (zone_boundary, else base) is kept. With neither recorded, zone."""
    boundary = rec.get("zone_boundary") or rec.get("base")
    if boundary and host.codeteam_jj._log(rec["tree"], f"{zone} & ({boundary}..@-)", "commit_id", cfg, None):
        return boundary
    return zone
