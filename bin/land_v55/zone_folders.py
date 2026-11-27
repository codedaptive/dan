"""zone_folders: every zone folder of a team, in team order: each lane's standing worktree, then, under branch flow
v5.5, each folder in zwt/, sorted.

It is for bin/codeteam's side (v2's halt, session's sweep), loaded by path, so it reads no `host` and is not in
land_v55's FILES. It takes bin/codeteam's namespace as `codeteam` (v2's `v1` module, or session code's `host`)
because lane_wt and land_v55 are session functions that bin/codeteam binds into its namespace, not codeteam-land.
"""
from pathlib import Path


def zone_folders(codeteam, t, lanes: dict) -> list[Path]:
    """Each lane's standing worktree for name, rec in lanes, in order; then, when the team is on v5.5 and has a zwt/
    folder, its subfolders that are directories, sorted."""
    folders = [codeteam.lane_wt(t, name, rec) for name, rec in lanes.items()]
    if codeteam.land_v55(t) and (t.root / "zwt").is_dir():
        folders += sorted(d for d in (t.root / "zwt").iterdir() if d.is_dir())
    return folders
