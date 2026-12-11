from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def paused_move(team: Team, key: str, move: codeteam_jj.ZoneMove, folder: Path | None) -> codeteam_jj.ZoneMove:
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
    if move.status != "conflicted" or not (paused := host.paused_replay(folder)):
        return move
    if paused["files"] and all(host.receipt_path(path) for path in paused["files"]):
        zone = key.removeprefix("zone/")
        try:
            with host.codeteam_jj.zit_lock(team.repo, key, lock=host.try_exclusive), \
                    host.landing_hold_lock(team, zone):
                if zone in host.held_zones(team):
                    return host.codeteam_jj.ZoneMove("later", {}, None, None, None)
                if host.codeteam_jj.settle_receipts(team.repo, folder, paused["onto"], run=None,
                                                    actor=host.codeteam_jj.ACTOR):
                    return host.codeteam_jj.ZoneMove("settled", {}, None, None, None)
        except BlockingIOError:
            return host.codeteam_jj.ZoneMove("later", {}, None, None, None)
        paused = host.paused_replay(folder) or paused
    return host.codeteam_jj.ZoneMove("conflicted", {paused["commit"]: tuple(paused["files"])}, None, None, None)
