from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_moves_record(path: Path, kept: dict, previous: dict, ours: dict | None = None) -> None:
    """Save kept as the MOVES_FILE record at path, merged with what another writer (a queue-run retry beside an
    after-publish call; the moves run outside the landing lock) recorded since `previous` was read. A zone whose
    current value differs from `previous` and from `ours` (what the caller itself saved since that read) keeps the
    current value when kept has none for it, or when the current value carries PUBLISHED_MARK and kept's does not, so
    a publish's mark survives a retry moving the same zone; otherwise kept decides. A zone of kept that is in
    `previous` or `ours` but gone from the current record, and that this call did not move (its value, PUBLISHED_MARK
    stripped, is "later", or it equals the zone's `previous` or `ours` value), is dropped: another writer moved it
    since. An empty result removes the record. An exclusive flock on MOVES_FILE + ".lock" beside the record covers
    only the re-read and the save, so no other save_moves_record call saves between them; the moves are not under
    it. Every MOVES_FILE writer goes through it: move_zones_onto (twice per call: before the moves and after them),
    move_published_zones's failure path, and mark_published_moves."""
    ours = ours or {}
    with host.file_lock(path.with_name(path.name + ".lock")):
        current = host.moves_record(path)
        for zone, value in current.items():
            mine = kept.get(zone)
            if value != previous.get(zone) and value != ours.get(zone) and (
                    mine is None or value.startswith(host.PUBLISHED_MARK) and not mine.startswith(host.PUBLISHED_MARK)):
                kept[zone] = value
        for zone in [z for z, value in kept.items()
                     if z not in current and _carried(value, previous.get(z), ours.get(z))]:
            del kept[zone]
        if kept:
            host.save_record(path, kept)
        else:
            path.unlink(missing_ok=True)


def _carried(value: str, before: str | None, own: str | None) -> bool:
    """Whether value is one this call did not move: the zone was in the record it read (before) or saved (own), and
    value, PUBLISHED_MARK stripped, is "later" or equals one of those."""
    return (before is not None or own is not None) and (
        value.removeprefix(host.PUBLISHED_MARK) == "later" or value in (before, own))
