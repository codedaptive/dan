"""TEAM IDLE WITH WORK: the patrol line for a whole team stopped with open work (Bob, Q-stall-alarm (a), 2026-11-15;
Orc-Mortar #4448).

Mortar lost 7 hours (04:43-11:36) to a squash held for a ruling that never reached its designer while its orchestrator
was stuck. Every patrol line goes to the orchestrator, so when the orchestrator is the stuck one nobody else hears. This
line wakes the orchestrator and, through the scheduler, tells Bob as well. It is new once per episode: it names the time
of the team's last work, which stays the same until a session works again.
"""
import json
from pathlib import Path

from dan.policy.joined import joined
from dan.team.entries import entries
from dan.timefmt.stamp import Stamp, stamp

IDLE_MIN = 60                   # Bob's (a): no session of the team has worked for this long
QUIET = ("idle", "done", "absent")


def _open_work(files, land_dir, held=frozenset(), covered=None):
    """(work orders open, not queued and not held with wo-hold; queued landings held by land-hold), from the landing
    tool's records. Joined, landed and retired records are left out, as are the landing tool's own docs- and revert-
    work orders and orders in zones the user holds (team/held/<lane>): those lanes stop on purpose. A work order
    held with wo-hold is left out too: it waits on purpose. A held landing still counts: the landing tool runs it, not
    the lane. A wo record that cannot be parsed as an object counts as an open work order with no zone, and a queue
    entry like that is not a hold. An order whose record covered accepts is left out; None covers none."""
    land = Path(land_dir)
    orders = 0
    for f in sorted(entries(files, land / "wo", "*.json")):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = _object(files.read_bytes(f))
        except OSError:
            continue
        orders += _is_open(rec, f.stem, held) and not (covered is not None and covered(rec))
    holds = 0
    for f in sorted(entries(files, land / "queue", "*.json")):
        try:
            holds += bool(_object(files.read_bytes(f)).get("hold"))
        except OSError:
            continue
    return orders, holds


def _is_open(rec, name, held):
    """Whether a work-order record, from the file called name, is open work of a lane the user does not hold."""
    return (not joined(rec) and not rec.get("queued") and not rec.get("held") and rec.get("zone") not in held
            and not str(rec.get("wo", name)).startswith(("docs-", "revert-")))


def _object(data):
    """The JSON object in a record file's bytes, or an empty one when they cannot be decoded, are not JSON or are not
    an object."""
    try:
        rec = json.loads(data)
    except ValueError:
        return {}
    return rec if isinstance(rec, dict) else {}


def team_idle(files, status, st, now, land_dir, idle_min=IDLE_MIN, held=frozenset(), timed=frozenset(),
              covered=None):
    """The TEAM IDLE WITH WORK line, or None. status: session key -> herdr state; st: the loop's record per session.
    Idle means every session is idle, done or asleep, and the newest work of any of them (worked_at, which the loop
    sets while a session works or completes a turn; state_since for a session not seen working since that was added)
    is idle_min or more ago. Work means a work order open, not queued and not held with wo-hold, whose zone is not in
    held (the lanes the user holds), or a queued landing held. A blocked session is not idle: it has its own
    alert. Timed seats count neither for state nor for last work. An order whose record
    covered accepts is not open work."""
    status = {k: v for k, v in status.items() if k not in timed}
    if not status or any(s not in QUIET for s in status.values()):
        return None
    last = max((st.get(k, {}).get("worked_at") or st.get(k, {}).get("state_since") or 0) for k in status)
    if not last or now - last < idle_min * 60:
        return None
    if not any(_open_work(files, land_dir, held, covered)):
        return None
    since = stamp(last, Stamp.IDLE)
    return (f"TEAM IDLE WITH WORK: no session of this team has worked since {since} (over {idle_min} min) while a work "
            "order is open or a queued landing is held (codeteam-land queue; land/wo). Find what each waits on and "
            "send the next step; Bob is told too, once.")
