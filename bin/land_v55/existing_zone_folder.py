from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def existing_zone_folder(team: Team, command: str, zone: str) -> Path:
    folder = team.root / "zwt" / zone
    if not folder.is_dir():
        host.die(f"{command} {zone}: no zone folder at {folder}")
    return folder
