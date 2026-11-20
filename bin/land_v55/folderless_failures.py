from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folderless_failures(team: Team, zones: list[str], previous: dict) -> dict:
    """The previous MOVES_FILE values of the zones in `zones` with no zwt/<zone> folder whose value is a failure
    ("failed: <error>" or "failed-after-publish"), kept as they are. Each was reported when it was first recorded: a
    "failed: <error>" by move_zones_onto's print and NOTE, a "failed-after-publish" by publish_landing's exit message;
    so nothing is printed or sent here. Such a zone leaves the record when a pass finds its folder and it moves, or
    when a pass's zones omit it."""
    return {z: previous[z] for z in zones
            if not (team.root / "zwt" / z).is_dir() and previous.get(z, "").startswith("failed")}
