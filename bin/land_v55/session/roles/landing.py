from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def landing(t):
    """The team lands with codeteam-land (branch flow v5.4 or v5.5; `land_v55` tells them apart)."""
    return bool((t.m.get("land") or {}).get("enabled"))
