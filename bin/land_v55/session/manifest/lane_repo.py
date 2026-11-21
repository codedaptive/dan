from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_repo(t, rec) -> Path:
    return host.Path(rec["repo"]).expanduser() if rec.get("repo") else t.repo
