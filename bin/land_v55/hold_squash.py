"""hold_squash: hold a v5.5 squash out of every batch until it is released (land-hold CHANGE --because WHY)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_squash(team: Team, change: str, because: str) -> None:
    """Record a hold on the squash change resolves to, under its change ID in HOLDS_FILE, with the zone whose squash
    out it is (zone_at_commit, which exits 5 when no zone's is), who held it (CODETEAM_SESSION, else "?"), when and
    why; batch_queue then leaves that zone, and any landing set holding it, out of the batch. An unknown name
    (unknown_revision) names neither a queue entry nor a squash: `<change> is not queued`, exit 5, as for any other
    team. Any other library fault goes to jj_failures: `land-hold <change>: <error>`, exit 1."""
    cfg = host.jj_config(team)
    what = f"land-hold {change}"
    with host.jj_failures(what):
        try:
            change_id, commit = host.codeteam_jj.resolve_revision(team.repo, change, config=cfg)
        except host.codeteam_jj.JjError as e:
            if not host.unknown_revision(e):
                raise
            host.die(f"{change} is not queued")
        zone = host.zone_at_commit(team, commit, cfg, what)
    holds = host.squash_holds(team)
    holds[change_id] = {"zone": zone, "by": host.os.environ.get("CODETEAM_SESSION", "?"), "at": host.now(),
                        "because": because}
    host.save_record(team.dir / host.HOLDS_FILE, holds)
    print(f"{change_id}: held ({because})")
