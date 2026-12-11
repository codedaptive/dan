from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def refresh_moved_zone(team: Team, notes: dict, zone: str, folder: Path, before: object, mark: str) -> str | None:
    """Widen zone's folder to its paths at the zone's commit (widen_zone_folder, waiting out a busy ccwuji lock):
    None when the widen ran, else the record value that keeps the zone for the next pass, mark before it. A widen
    skipped because the zone's ZIT lock is held (by zit, a join, a squash or another move) keeps it as "later", and
    this function prints nothing and adds nothing to notes for it; a failed one keeps it as "failed: zone folder not
    refreshed", printed and added to notes (note_move) when `before` is not that value."""
    ran = host.widen_zone_folder(team, zone, folder, wait=True)
    if ran:
        return None
    if ran is None:
        return f"{mark}later"
    value = f"{mark}failed: zone folder not refreshed"
    host.note_move(notes, before, value, f"zone/{zone}: failed: zone folder not refreshed",
                   "failed: zone folder not refreshed", zone)
    return value
