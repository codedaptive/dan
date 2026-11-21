from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def compaction_point(t, window):
    """Where a session compacts, for the zone guard's handoff point: the window, scaled by the team's
    CLAUDE_AUTOCOMPACT_PCT_OVERRIDE when its [env] sets one (Bob, 2026-10-30: compact at 52% of 1M)."""
    try:
        pct = float((getattr(t, "env", None) or {}).get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", ""))
    except ValueError:
        return window
    return int(window * pct / 100) if 0 < pct < 100 else window
