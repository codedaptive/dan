from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lab_lands(t) -> bool:
    """A lab that lands with codeteam-land: its integration and landing are its base, and Stage 7 moves nothing."""
    return host.landing(t) and t.lab
