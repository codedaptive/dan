"""bin/codeteam's module-level values of its runtime section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

from dan.model.patrol import PATROL_DEAD_MIN, PATROL_IDLE_MIN, WAIT_STAGE

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('_RT', 'IDLE_SENDER', 'COMPACT_AFTER_H', 'EXIT_AFTER_H', 'LAUNCH_GRACE_MIN', 'PATROL_IDLE_MIN',
           'PATROL_DEAD_MIN', 'WAIT_STAGE', 'SWAP_IDLE_MIN',)


# Hourly idle tick, minutely wake, worktree sweep, PID registry. Spends no
# tokens: cron runs them. Process helpers come from bin/codeteam-rt.
_RT = None
IDLE_SENDER = "codeteam"
COMPACT_AFTER_H = float(host.os.environ.get("CT_COMPACT_HOURS", "3"))
EXIT_AFTER_H = float(host.os.environ.get("CT_EXIT_HOURS", "1"))
LAUNCH_GRACE_MIN = 10
SWAP_IDLE_MIN = float(host.os.environ.get("CT_SWAP_IDLE_MIN", PATROL_IDLE_MIN))
