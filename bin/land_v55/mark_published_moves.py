from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def mark_published_moves(team: Team, zones: list[str]) -> None:
    """Mark each of these zones that moves (zone_movers: a zwt folder or a zone/<zone> branch) in MOVES_FILE as
    published and owed a move (PUBLISHED_MARK + "failed-after-publish"), keeping a value that already carries the mark;
    a zone that does not move is not marked, and with none to mark it writes nothing. Only the marks are saved, against
    an empty `previous`, so every other zone keeps the value save_moves_record re-reads from the record under its lock.
    A batch publish calls it once for all its member zones before its single move pass, so move_zones_onto moves each
    marked zone other than the one it is called for alone, named as the published zone, whether or not it has a folder;
    a command that dies first leaves the marks for retry_zone_moves."""
    folders = {z: team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    zones = list(host.zone_movers(team, zones, folders))
    if not zones:
        return
    path = team.dir / host.MOVES_FILE
    previous = host.moves_record(path)
    marks = {zone: previous[zone] if zone in host.unmoved_published(previous)
             else host.PUBLISHED_MARK + "failed-after-publish" for zone in zones}
    host.save_moves_record(path, marks, {})
