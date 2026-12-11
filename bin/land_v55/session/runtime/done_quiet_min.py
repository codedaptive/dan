from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def done_quiet_min(t, team, n, e, now):
    """Minutes a lane has been done and quiet, or None while it has anything to do:
    a running lead (a lead in the retry wait, blocked, quiet or not found among the
    coordinator's helpers as it runs now, a row with a tree and no lead token, or with
    neither and an order under a day old), a dead lead (a record of its end, at any age
    while its tree exists, else in the last day), queued work, unread mail,
    or activity in the last SWAP_IDLE_MIN minutes. Await-matching rows do not block sleep;
    once the other conditions are met, push-up's NOTE can wake the lane when the feature is ready."""
    if n not in team["lanes"] or e.get("state") != "awake" or e.get("pending_exit"):
        return None
    if not host._rt().alive(e.get("pid")) or host.waiting_files(t, n):
        return None
    _, active, dead, _, queued = host.lane_work(t, n, team["lanes"][n], now, e.get("transcript"))
    if active or dead or queued:
        return None
    quiet = min(x for x in [(now - host.last_activity(t, n, e)) / 60, host.transcript_quiet_min(e, now)]
                if x is not None)
    return quiet if quiet >= host.SWAP_IDLE_MIN else None
