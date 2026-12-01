from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def zone_fallback(t, name, rec) -> tuple[Path, Path] | None:
    """(zone folder, lane folder) when lane `name` (manifest record `rec`) is a zone-folder lane on a v5.5 team whose
    zone folder (zwt/<lane>) is not ready, so its session starts in the lane folder instead; else None. Ready means a
    jj workspace (.jj) that is also a linked git worktree (a .git file, which CodeGraph's root test needs) and holds
    codeteam's .claude (else the session would run without codeteam's hooks and agents). Prints nothing: a caller that
    launches the session says so itself, as cmd_launch does."""
    if not (host._zone_folder_lane(t, rec) and host.land_v55(t)):
        return None
    zone = t.root / "zwt" / name
    if (zone / ".jj").is_dir() and (zone / ".git").is_file() and host.ours(zone / ".claude"):
        return None
    return zone, t.lane_dir(name)
