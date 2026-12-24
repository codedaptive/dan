from __future__ import annotations

from contextlib import ExitStack

import dan.landing.moves.advance as moves_advance
import dan.landing.moves.records as moves_records
from dan.landing.land_files import (
    MOVES_FILE,
    POSITIONS_FILE,
)
from dan.landing.moves.locks import moves_run_lock
from dan.landing.moves.move_zone_name import move_zone_name
from dan.landing.positions.guard import current_positions, recorded_positions
from dan.landing.review.publications import published_rows
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def retry_gates_open(ports: LandingPorts, team: Team) -> bool:
    """Whether a queue-run pass retries the recorded zone moves (retry_zone_moves) before it takes the landing lock:
    a [land] v55 team, no restart pending, and integration and base where this tool recorded them (current_positions
    equal to POSITIONS_FILE's refs), or no POSITIONS_FILE yet. An unreadable record is a mismatch. It only reads: the
    notice, STOPPED_FILE and a first run's record stay with positions_hold under the lock, since writing them here
    could see a publish between its move of base and its record_positions and stop the queue for nothing."""
    if not team.v55 or ports.files.exists(team.dir / "restart" / "queue-run.json"):
        return False
    path = team.dir / POSITIONS_FILE
    return not ports.files.exists(path) or current_positions(ports, team) == recorded_positions(ports, path)


def retry_zone_moves(ports: LandingPorts, team: Team) -> None:
    """The zones a publish's moves put off (a zone whose squash a waiting landing holds included), left conflicted, saw
    ccwuji refuse or failed to move, or every zone that moves when those moves raised: each listed zone that has a
    folder or a zone/<zone> branch is tried onto base again (one put off, conflicted, refused or failed again stays
    listed; one already at base (zone_at_base), not published, marked or held, leaves the record
    untried), except a refused one whose refused_key is unchanged, which stays listed untried and unreported (while the
    published zone is such a one, so do the zones it would be moved with; those the record marks published still
    move alone), and a listed zone with neither whose value is a failure, a
    conflicted or refused move or marks a published zone not yet moved stays listed, unmoved, until one returns or a
    publish's zones omit it (a put-off one with neither leaves the record); called by each queue-run pass before it
    takes the landing lock, when retry_gates_open (no restart pending, integration and base on their recorded
    positions), so a pass retries while another process holds that lock. The published zone named to move_zones_onto is
    move_zone_name of the zone of PUBLISHED_FILE's last row (None for a `docs:<request>` key), or None when it has no
    rows; each other zone the record marks published (a
    batch's member zones included) moves alone as published (move_zones_onto). No MOVES_FILE: nothing is moved. The
    zones are the record's keys as moves_record reads them, so a record that is not a JSON object retries with no zones:
    a pass whose checks pass removes it, and one where the library refuses leaves it for the next pass."""
    path = team.dir / MOVES_FILE
    if not team.v55 or not is_file(path, ports=ports):
        return
    try:
        with ExitStack() as stack:
            try:
                stack.enter_context(moves_run_lock(ports, team, wait=False))
            except BlockingIOError:
                return
            rows = published_rows(ports, team)
            moves_advance.move_zones_onto(
                ports,
                team,
                team.m.get("base", "main"),
                list(moves_records.moves_record(ports, path)),
                published=move_zone_name(rows[-1]["zone"] if rows else None),
            )
    except (JjError, ValueError, OSError) as e:
        ports.emit(f"v55 zone moves not retried: {e}", file=ports.stderr())
