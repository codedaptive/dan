from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_cwd(t, name, rec) -> Path:
    if host._zone_folder_lane(t, rec):
        return t.lane_dir(name)      # v5: no standing worktree; work order trees come from integration
    if rec.get("workdir"):
        return host.Path(rec["workdir"]).expanduser()
    wt = host.lane_wt(t, name, rec)
    return wt if rec["path"] == "." else wt / rec["path"]
