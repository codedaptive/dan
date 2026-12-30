"""Whether a refresh the loop queued for a session is still in progress (SPEC-v2-idle-2026-11-28 §5.2, §5.4)."""
import datetime as dt

from dan.model.mail import RUNTIME

from .constants import RESUME_LINE
from .last_mids import last_mids
from .last_turn_end import last_turn_end
from .turn_source import TurnSource


def _is_recovery(row) -> bool:
    return bool(row) and row["kind"] == RUNTIME and row["body"] == RESUME_LINE


def tracked_recovery(rt, rec) -> bool:
    """True when the last tracked command is the runtime's recovery line after a compaction."""
    mids = rec.get("refresh_mids")
    return bool(mids) and _is_recovery(rt.store.get(mids[-1]))


def refresh_in_progress(rt, rec) -> bool:
    """True while a tracked command is queued by the hook, compact-now or an idle refresh,
    or, once the last one is delivered, until the session's transcript shows a turn end later than that delivery.
    A tracked recovery line stays in progress whatever its state: nothing proves yet that its turn completed.
    Any other held command does not count, so mail is not stranded behind it.
    No refresh_mids, or a last command other than the recovery line that is gone, dropped, held or without a
    transcript: False.
    Read by the tick's delivery (mail waits behind the refresh) and by compact-now (it queues nothing)."""
    rows = [rt.store.get(mid) for mid in rec.get("refresh_mids") or ()]
    if not rows:
        return False
    last = rows[-1]
    if _is_recovery(last) or any(r and r["state"] == "queued" for r in rows):
        return True
    if not last or last["state"] != "delivered" or not last["delivered_at"]:
        return False
    p = rt.transcript(rec)
    if not p:
        return False
    ended_at = last_turn_end(rt.files, p)
    if ended_at is None:
        return not isinstance(p, TurnSource) or p.turn(rt.files) is not None
    delivered = dt.datetime.fromisoformat(last["delivered_at"]).timestamp()
    if last["id"] in last_mids(rec):
        delivered = rec.get("delivered_at") or delivered
    return ended_at <= delivered
