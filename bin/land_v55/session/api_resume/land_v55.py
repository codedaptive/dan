from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_v55(t) -> bool:
    """Branch flow v5.5 is on: `[land] v55 = true`, a TOML boolean only (as codeteam-land reads it)."""
    return (t.m.get("land") or {}).get("v55") is True
