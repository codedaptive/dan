from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folderless_failures(zones: list[str], with_folder: set[str], previous: dict) -> dict:
    """The previous MOVES_FILE values of the zones in `zones` that are not in `with_folder` (the bare names of the
    zones that had a zwt/<zone> folder in the caller's one snapshot; the disk is not read here) whose value is a
    failure, a string starting "failed" ("failed: <error>" or "failed-after-publish"), kept as they are. Each was
    reported when it was first recorded: a "failed: <error>" by move_zones_onto's print and NOTE, a
    "failed-after-publish" by publish_landing's exit message; so nothing is printed or sent here. Such a zone leaves
    the record when a pass finds its folder and it moves, or when a pass's zones omit it."""
    return {z: previous[z] for z in zones
            if z not in with_folder and isinstance(previous.get(z), str) and previous[z].startswith("failed")}
