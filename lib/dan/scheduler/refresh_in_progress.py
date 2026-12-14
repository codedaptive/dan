"""Whether a refresh the loop queued for a session is still in progress (SPEC-v2-idle-2026-11-28 §5.2, §5.4)."""
import datetime as dt

from .last_turn_end import last_turn_end


def refresh_in_progress(rt, rec) -> bool:
    """True from when queue_refresh queued a compact-mode refresh's commands (rec["refresh_mids"]; clear mode's
    refreshes record none) until its last command's turn has ended: while any of them is still queued in rt.store,
    or, once the last one is delivered, until the session's transcript shows a turn end later than that delivery.
    A held command does not count, so mail is not stranded behind it.
    No refresh_mids, a last command that is gone, dropped or held, or no transcript: False.
    Read by the tick's delivery (mail waits behind the refresh) and by compact-now (it queues nothing)."""
    rows = [rt.store.get(mid) for mid in rec.get("refresh_mids") or ()]
    if not rows:
        return False
    if any(r and r["state"] == "queued" for r in rows):
        return True
    last = rows[-1]
    if not last or last["state"] != "delivered" or not last["delivered_at"]:
        return False
    p = rt.transcript(rec)
    if not p:
        return False
    return (last_turn_end(rt.files, p) or 0) <= dt.datetime.fromisoformat(last["delivered_at"]).timestamp()
