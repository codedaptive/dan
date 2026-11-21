from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def require_clean(wt):
    if host.is_dirty(wt):
        host.sys.exit(f"{wt} has uncommitted changes; commit them first")
