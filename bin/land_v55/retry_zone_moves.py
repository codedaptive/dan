from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retry_zone_moves(team: Team) -> None:
    """The zones a publish's moves put off (a zone whose squash a waiting landing holds included), left conflicted, saw
    ccwuji refuse or failed to move, or every zone that moves when those moves raised: each listed zone that has a
    folder or a zone/<zone> branch is tried onto base again (one put off, conflicted, refused or failed again stays
    listed; one already at base (zone_at_base), with no squash out, not published, marked or held, leaves the record
    untried), except a refused one whose refused_key is unchanged, which stays listed untried and unreported (while the
    published zone is such a one, so do the zones it would be moved with; those the record marks published still
    move alone), and a listed zone with neither whose value is a failure, a
    conflicted or refused move or marks a published zone not yet moved stays listed, unmoved, until one returns or a
    publish's zones omit it (a put-off one with neither leaves the record); called by each queue-run pass before it
    takes the landing lock, when retry_gates_open (no restart pending, integration and base on their recorded
    positions), so a pass retries while another process holds that lock. The published zone named to move_zones_onto is
    the zone of PUBLISHED_FILE's last row, or None when it has no rows; each other zone the record marks published (a
    batch's member zones included) moves alone as published (move_zones_onto). No MOVES_FILE: nothing is moved. The
    zones are the record's keys as moves_record reads them, so a record that is not a JSON object retries with no zones:
    a pass whose checks pass removes it, and one where the library refuses leaves it for the next pass."""
    path = team.dir / host.MOVES_FILE
    if not team.v55 or not path.is_file():
        return
    try:
        rows = host.published_rows(team)
        host.move_zones_onto(team, team.m.get("base", "main"), list(host.moves_record(path)),
                             published=rows[-1]["zone"] if rows else None)
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        # The runner keeps going; the zones stay listed for the next pass.
        print(f"v55 zone moves not retried: {e}", file=host.sys.stderr)
