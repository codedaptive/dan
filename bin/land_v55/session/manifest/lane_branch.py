from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_branch(t, name, rec) -> str:
    """lane/<lane>; a lane pinned to another repo's ref works on pin/<product>/<lane>."""
    return f"pin/{t.product}/{name}" if rec.get("ref") else t.prefix + name
