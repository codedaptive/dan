from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_wt(t, name, rec) -> Path:
    """<repo>-<parent>-<lane>, inside workcrews/<lane>/."""
    if rec.get("ref"):
        return t.lane_dir(name) / f"{host.repo_name_of(host.lane_repo(t, rec))}-{host.short(rec['ref'])}-{name}"
    return t.lane_dir(name) / f"{t.repo_name}-{host.short(t.target)}-{name}"
