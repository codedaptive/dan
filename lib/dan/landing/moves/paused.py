from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.moves.locks as moves_locks
import dan.landing.moves.records as moves_records
from dan.paths.landing import receipt_path
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def paused_replay(ports: LandingPorts, folder: Path | str | None) -> dict | None:
    """The zone folder's paused replay as `ccwuji status` answers it ({"commit", "onto", "files"}: the commit whose
    replay onto origin conflicted, the origin it was replayed onto, the files to resolve), or None when the folder is
    not paused, folder is None, or ccwuji refuses (codeteam_ccwuji raises JjError for a missing folder too). wait False:
    a held folders lock is a refusal, not a wait, whether or not the caller holds a ZIT lock."""
    if folder is None:
        return None
    try:
        answer = ports.history.codeteam_ccwuji(["status"], folder, actor=None, wait=False)
    except JjError:
        return None
    return answer.get("paused") if answer.get("outcome") == "paused" else None


def paused_move(ports: LandingPorts, team: Team, key: str, move: ZoneMove, folder: Path | None) -> ZoneMove:
    """The move move_zones_onto acts on for key's conflicted move when ccwuji reports its folder paused
    (paused_replay); move itself for any other status or a folder not paused. move_zones answers a paused zone as
    conflicted, its files named only on the pass that paused it, so they are read from the pause. SPEC v5.5 §11, "A
    conflict only on receipt files": where ccwuji pauses the step, the script settles it through ccwuji resolve, each
    receipt taking the version on the paused replay's onto or removed (settle_receipts, as the codeteam_jj ACTOR, as a
    zone folder's resolve needs). A settle that finishes moves the zone, so it runs as a move does (SPEC v5.5 §9):
    under the zone's ZIT lock, tried without waiting since this runs on the publish path, then its landing-hold lock,
    and only while no running landing holds its squash (held_zones); a busy lock or a held zone leaves the move
    "later", for the next pass. When every paused file is a receipt (receipt_path) and the settle finishes, the move is
    "settled": the zone moves at the next pass, where after-publish finds it on origin and squashes it again. A settle
    that stops, or any file not a receipt, gives a "conflicted" move of the paused commit and its files (paused_replay
    read again after a settle, which may stop at a later commit), for report_moved_zone."""
    if move.status != "conflicted" or not (paused := paused_replay(ports, folder)):
        return move
    if not jin2(team.m) and paused["files"] and all(receipt_path(path) for path in paused["files"]):
        zone = key.removeprefix("zone/")
        try:
            with (
                ports.history.zit_lock(team.repo, key, lock=partial(moves_locks.file_lock, ports, wait=False)),
                moves_locks.landing_hold_lock(ports, team, zone),
            ):
                if zone in moves_records.held_zones(ports, team):
                    return ZoneMove("later", {}, None, None, None)
                if ports.history.settle_receipts(team.repo, folder, paused["onto"], actor=ports.history.ACTOR):
                    return ZoneMove("settled", {}, None, None, None)
        except BlockingIOError:
            return ZoneMove("later", {}, None, None, None)
        paused = paused_replay(ports, folder) or paused
    return ZoneMove("conflicted", {paused["commit"]: tuple(paused["files"])}, None, None, None)
