from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folderless_failures(zones: list[str], movers: set[str], previous: dict) -> dict:
    """The previous MOVES_FILE values of the zones in `zones` that are not in `movers` (the bare names of the zones that
    had a zwt/<zone> folder or a zone/<zone> branch in the caller's one snapshot, zone_movers; the disk is not read
    here) whose value is a failure, a string starting "failed" ("failed: <error>" or "failed-after-publish"), a move
    with conflicts to resolve (starting "conflicted"), a move ccwuji refused (starting "refused"), or marks a published
    zone not yet moved (starting PUBLISHED_MARK), kept as they are. Each was reported when it was first recorded: by
    move_zones_onto (its print, with a line in the run's one NOTE for a put-off, failed or refused move or a REQUEST for a conflict) or by
    move_published_zones's exit message; so nothing is printed or sent here. Such a zone leaves the record when a pass
    finds its folder or branch and it moves, or when a pass's zones omit it."""
    return {z: previous[z] for z in zones
            if z not in movers and isinstance(previous.get(z), str)
            and previous[z].startswith(("failed", "conflicted", "refused", host.PUBLISHED_MARK))}
