from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def refresh_live_cwds() -> None:
    """Forget the cached listing of process working directories, so the next _someone_inside lists them
    again; for a long-lived caller that checks once each round."""
    host._CWDS = None
