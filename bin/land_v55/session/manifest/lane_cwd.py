from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_cwd(t, name, rec) -> Path:
    """The folder a lane's coordinator starts in. On a v5.5 team a zone-folder lane starts in its zone folder
    (zwt/<lane>) so CodeGraph serves the zone, once that folder is ready: a jj workspace (.jj) that is also a
    linked git worktree (a .git file, which CodeGraph's root test needs) and holds codeteam's .claude (else the
    session would run without codeteam's hooks and agents). Launch never creates it: land makes it at work order
    cut. Render's relink_claude provisions an existing one, and cmd_launch renders before it launches, so it is
    ready from that launch (never when it holds the repo's own .claude, which relink_claude leaves alone). Until
    then the session starts in the lane folder and says so on stderr. A v5.4 landing team has no zone folders: its
    zone-folder lanes start in the lane folder. Other lanes start in their workdir or their worktree."""
    if host._zone_folder_lane(t, rec):
        zone = t.root / "zwt" / name
        if not host.land_v55(t):
            return t.lane_dir(name)
        if (zone / ".jj").is_dir() and (zone / ".git").is_file() and host.ours(zone / ".claude"):
            return zone
        print(f"lane {name}: zone folder {zone} is not ready; the session starts in {t.lane_dir(name)} instead",
              file=host.sys.stderr)
        return t.lane_dir(name)
    if rec.get("workdir"):
        return host.Path(rec["workdir"]).expanduser()
    wt = host.lane_wt(t, name, rec)
    return wt if rec["path"] == "." else wt / rec["path"]
