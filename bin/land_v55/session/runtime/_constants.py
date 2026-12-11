"""bin/codeteam's module-level values of its runtime section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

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
PATROL_IDLE_MIN = 20       # a coordinator quiet this long with open work is idle with work
PATROL_DEAD_MIN = 60       # read by v2's loop (open_work_order_leads, lane_lines), not by v1's patrol

# On every team, a ledger row whose stage starts with one of these words waits on something outside the lane (a
# decision, a promote, a landing). Nothing clears such a wait by itself (it is not a push-up await), and what ends it
# reaches the lane as mail, which stages the row again; the patrol judges no lead on such a row (Orc-Moot #3978,
# 2026-11-12: a 'blocked-guard' row waiting for Bob showed as DEAD LEAD, and so IDLE WITH WORK, every patrol
# round). A row whose lead has handed back ('handed-back', 'accepted') waits on its coordinator, not on a lead
# (Orc-Moot #3996: a --with set member waiting for the rest of its set); a coordinator idle on it is STALLED WORK
# ORDER's to report; STALLED WORK ORDER skips a row staged this way (staged_trees), and STALLED WAIT reports an idle
# target named by a waiter only when its tree is not staged, held or queued. A stage starting 'waits for' starts with
# 'waits', so _row_waits skips it by this pattern.
WAIT_STAGE = host.re.compile(r"(blocked|waits|waiting|held|handed|accepted)\b", host.re.I)
SWAP_IDLE_MIN = float(host.os.environ.get("CT_SWAP_IDLE_MIN", PATROL_IDLE_MIN))
