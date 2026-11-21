from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retry_zone_moves(team: Team) -> None:
    """The zones a publish's moves put off or failed to move, or every zone with a folder when those moves raised: each
    listed zone that has a folder is tried onto base again (one put off or failed again stays listed), and a listed
    zone with no folder whose value is a failure stays listed, unmoved, until its folder returns or a publish's zones
    omit it (a put-off one with no folder leaves the record); called by each queue-run pass under the lock that gets
    past the restart and position checks. No MOVES_FILE: nothing is moved. The zones are the record's keys as
    moves_record reads them, so a record that is not a JSON object retries with no zones: a pass whose jj checks pass
    removes it, and one where jj refuses leaves it for the next pass."""
    path = team.dir / host.MOVES_FILE
    if not team.v55 or not path.is_file():
        return
    try:
        host.move_zones_onto(team, team.m.get("base", "main"), list(host.moves_record(path)), host.jj_config(team))
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        # The runner keeps going; the zones stay listed for the next pass.
        print(f"v55 zone moves not retried: {e}", file=host.sys.stderr)
