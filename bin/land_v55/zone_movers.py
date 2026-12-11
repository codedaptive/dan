from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_movers(team: Team, zones: list[str], folders: dict[str, Path]) -> dict[str, Path]:
    """The zones of `zones` a publish's moves take, each mapped to its zwt folder: `folders` (the caller's one snapshot
    of the zones with that folder), plus each other zone with a zone/<zone> branch (zone_branch_exists). A folderless
    zone's path does not exist: its branch moves and no folder is made."""
    return folders | {z: team.root / "zwt" / z for z in zones
                      if z not in folders and host.zone_branch_exists(team, z)}
