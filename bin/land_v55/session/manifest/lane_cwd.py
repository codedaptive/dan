from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_cwd(t, name, rec) -> Path:
    """The folder a lane's coordinator starts in. On a v5.5 team a zone-folder lane starts in its zone folder
    (zwt/<lane>) so CodeGraph serves the zone, once that folder is ready (zone_fallback says when it is not).
    Launch never creates it: land makes it at work order cut. Render's relink_claude provisions an existing one,
    and cmd_launch renders before it launches, so it is ready from that launch (never when it holds the repo's own
    .claude, which relink_claude leaves alone). Until then the session starts in the lane folder, and cmd_launch
    says so on stderr when it launches. A v5.4 landing team has no zone folders: its zone-folder lanes start in the
    lane folder. Other lanes start in their workdir or their worktree. Prints nothing."""
    if host._zone_folder_lane(t, rec):
        if not host.land_v55(t) or host.zone_fallback(t, name, rec):
            return t.lane_dir(name)
        return t.root / "zwt" / name
    if rec.get("workdir"):
        return host.Path(rec["workdir"]).expanduser()
    wt = host.lane_wt(t, name, rec)
    return wt if rec["path"] == "." else wt / rec["path"]
