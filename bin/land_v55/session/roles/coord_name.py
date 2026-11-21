from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def coord_name(lane):
    """Lane sessions are coordinators; the team has one orchestrator."""
    return f"Coord-{lane}"
