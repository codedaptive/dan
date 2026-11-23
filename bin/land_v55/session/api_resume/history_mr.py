from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_mr(t) -> bool:
    """The team keeps history with Mortar: `[land] history = "mr"`, read from the manifest here since shared's reader is
    not on this base; absent or any other value is jj, the default."""
    return (t.m.get("land") or {}).get("history") == "mr"
