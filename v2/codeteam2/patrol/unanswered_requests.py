"""The patrol's NOT TAKEN UP line: a lane that got a REQUEST and never took it up."""
import re
from datetime import datetime

from ..lane_lines import READY

DAY_S = 24 * 3600


def unanswered_requests(lane, names, rows, state, state_since, has_work, now, idle_min) -> list[str]:
    """The NOT TAKEN UP line for lane, or []. A REQUEST can be delivered to a lane that answers nothing, writes no
    ledger row, starts no lead and then idles or exits (Coord-folders, 2026-11-22): no other line names it, since
    lane_lines needs a ledger row and ABSENT WITH MAIL needs mail still waiting.

    It names the oldest (lowest id) REQUEST whose target is lane and recipient not "all" (an orchestrator broadcast
    asks nothing of this lane), delivered more than idle_min minutes and under a day ago, while the lane is absent or
    idle/done for idle_min minutes or more, has no work (has_work: a ledger row or an open work-order record), and no
    later row sent as one of names (case-insensitive) carries `#<id>`. The text holds no counts, so the line stays the
    same while the oldest stands and wakes the orchestrator once (D520).

    names: the names the lane's session sends as (key, display, agent); rows: message mappings, each id once, any
    order; state: herdr state, "absent" when not running; state_since: epoch seconds the state began, or None."""
    if has_work or not _quiet(state, state_since, now, idle_min):
        return []
    senders = {n.lower() for n in names}
    replies = [(r["id"], r["body"]) for r in rows if r["sender"].lower() in senders]
    for r in sorted(rows, key=lambda r: r["id"]):
        if _waiting(r, lane, now, idle_min) and not _named(r["id"], replies):
            when = r["delivered_at"][:16].replace("T", " ")
            return [f"{lane}: REQUEST #{r['id']} NOT TAKEN UP, delivered {when}, no ledger row, no lead, no reply"]
    return []


def _quiet(state, state_since, now, idle_min) -> bool:
    if state == "absent":
        return True
    return state in READY and state_since is not None and now - state_since >= idle_min * 60


def _waiting(r, lane, now, idle_min) -> bool:
    if r["kind"] != "REQUEST" or r["target"] != lane or r["recipient"] == "all" or r["state"] != "delivered" \
            or not r["delivered_at"]:
        return False
    return idle_min * 60 < now - datetime.fromisoformat(r["delivered_at"]).timestamp() < DAY_S


def _named(mid, replies) -> bool:
    mention = re.compile(rf"#{mid}(?!\d)")
    return any(rid > mid and mention.search(body) for rid, body in replies)
