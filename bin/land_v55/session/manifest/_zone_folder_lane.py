from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _zone_folder_lane(t, rec) -> bool:
    return host.landing(t) and not rec.get("ref")
