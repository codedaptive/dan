"""The patrol's NOT TAKEN UP line: a lane that got a REQUEST and shows no sign of having taken it up.

A REQUEST counts as taken up by any of: a ledger row or an open work-order tree of the lane (has_work); a later
message from the lane; a later orchestrator message naming its `#id` (an answer saying done or cancelled); a commit
after its delivery that lands the lane's zone (v5.4 `Zone: <lane>` trailer) or publishes it (v5.5
`land <change> (<lane>)` or `land <change> (<lane>/rwt-<request>)` subject). v5.5 coordinators write no ledger
rows and rarely cite `#id`, so finished work shows only in a landing, a publish or a later message."""
import re
from datetime import datetime

from dan.landing.shared.land_subject import land_subject
from dan.policy.at_input import AT_INPUT

DAY_S = 24 * 3600


def unanswered_requests(lane, names, rows, state, state_since, has_work, now, idle_min, orc_names=(),
                        commits=()) -> list[str]:
    """The NOT TAKEN UP line for lane, or []. A REQUEST can be delivered to a lane that answers nothing, writes no
    ledger row, starts no lead and then idles or exits (Coord-folders, 2026-11-22): no other line names it, since
    lane_lines needs a ledger row and ABSENT WITH MAIL needs mail still waiting.

    It names the oldest (lowest id) REQUEST whose target is lane, delivered more than idle_min minutes and under a
    day ago, while the lane is absent or idle/done for idle_min minutes or more and has no work (has_work: a ledger
    row or an open work-order tree), that none of these took up:
    - a row with a higher id sent as one of names (case-insensitive): any later lane message;
    - a row with a higher id sent as one of orc_names (case-insensitive) whose body carries `#<id>`;
    - a commit later than the REQUEST's delivery with a line exactly `Zone: <lane>` (v5.4 landing trailer) or the
      first line `land <change> (<lane>)` or `land <change> (<lane>/rwt-<request>)` (v5.5 publish subject).
    A broadcast (recipient "all") is not counted: it names no one lane. The text holds no counts, so the line stays
    the same while the oldest stands and wakes the orchestrator once.

    names: the names the lane's session sends as (key, display, agent); orc_names: the names the orchestrator sends
    as; rows: message mappings, each id once, any order, the orchestrator's among them; state: herdr state, "absent"
    when not running; state_since: epoch seconds the state began, or None; commits: (epoch seconds, full message)
    pairs from the team's base and landing branches."""
    if has_work or not _quiet(state, state_since, now, idle_min):
        return []
    lane_names = {n.lower() for n in names}
    orc = {n.lower() for n in orc_names}
    last_lane = max((r["id"] for r in rows if r["sender"].lower() in lane_names), default=0)
    answers = [(r["id"], r["body"]) for r in rows if r["sender"].lower() in orc]
    last_landed = max((ts for ts, msg in commits if _lands(msg, lane)), default=0)
    for r in sorted(rows, key=lambda r: r["id"]):
        if not _waiting(r, lane, now, idle_min) or last_lane > r["id"] or _named(r["id"], answers) \
                or last_landed > _delivered(r):
            continue
        when = r["delivered_at"][:16].replace("T", " ")
        return [f"{lane}: REQUEST #{r['id']} NOT TAKEN UP, delivered {when}, no ledger row, no lead, no landing, "
                "no lane message, no orchestrator answer"]
    return []


def _quiet(state, state_since, now, idle_min) -> bool:
    if state == "absent":
        return True
    return state in AT_INPUT and state_since is not None and now - state_since >= idle_min * 60


def _waiting(r, lane, now, idle_min) -> bool:
    if r["kind"] != "REQUEST" or r["target"] != lane or r["recipient"] == "all" or r["state"] != "delivered" \
            or not r["delivered_at"]:
        return False
    return idle_min * 60 < now - _delivered(r) < DAY_S


def _delivered(r) -> float:
    return datetime.fromisoformat(r["delivered_at"]).timestamp()


def _named(mid, answers) -> bool:
    mention = re.compile(rf"#{mid}(?!\d)")
    return any(rid > mid and mention.search(body) for rid, body in answers)


def _lands(message, lane) -> bool:
    lines = message.splitlines()
    landed = land_subject(lines[0]) if lines else None
    return f"Zone: {lane}" in lines or (landed is not None and landed[1] == lane)
