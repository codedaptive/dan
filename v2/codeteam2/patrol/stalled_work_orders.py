"""stalled_work_orders: open work orders with work in them that nobody has touched for a while."""
import functools
from pathlib import Path

from .. import patrol as _patrol
from ..bounce_waits import bounce_waits
from ..lane_lines import READY
from ..own_since import own_since
from ..own_work_time import own_work_time

STALL_MIN = 60          # a work order tree with work in it, untouched this long, with its coordinator asleep or idle


def stalled_work_orders(land_dir, status, st, pending, now, idle_min=20, stall_min=STALL_MIN, landing=frozenset(),
                        lab=False, held=frozenset(), records=None):
    """Branch flow v5 (Bob, 2026-11-09: forge sat all day with eventlog's rework untouched since 07:30, its coordinator
    asleep and the orchestrator idle, and nothing said so). One line per open work order that holds work (a commit of
    its own past own_since), is not queued for landing, is not held on purpose (`codeteam-land wo-hold`, moot #3921),
    has not changed for stall_min minutes, and whose zone's coordinator is asleep, or idle idle_min minutes, with no
    mail waiting. The line carries no changing number, so it is new once. A work order sent back by a landing conflict
    and waiting for the next promote (bounce_waits, judged against its own commit time; a lab never promotes, so there
    it is judged at once) is not stalled. A work order a live land names (`landing`, from running_lands) is not
    stalled: Stage 2 changes nothing in its tree for the whole run (Orc-Moot #4070, D387). Nor is one whose zone is in
    `held`, the lanes the user holds (team/held/<lane>, D580): that stops the whole lane, where wo-hold stops one work
    order. records: the open work-order records already read this round (work_order_records, D590); None reads them
    from land_dir."""
    out = []
    # last_promote and work_order_records are read off the package at call time, so a patch.object(patrol, ...) of
    # either (test_patrol_stalled_waits.py patches both) reaches this function too.
    promoted = functools.cache(lambda: _patrol.last_promote(land_dir))     # read once, and only for a bounced work order
    for rec in _patrol.work_order_records(land_dir) if records is None else records:
        tree, zone, wo = Path(rec["tree"]), rec["zone"], rec["wo"]
        if (rec.get("queued") or rec.get("held") or zone in held or wo in landing or not tree.is_dir()
                or zone == "orc" or wo.startswith(("docs-", "revert-"))):
            continue
        s = status.get(zone, "absent")
        quiet = (now - (st.get(zone, {}).get("state_since") or now)) / 60
        if pending.get(zone) or not (s == "absent" or (s in READY and quiet >= idle_min)):
            continue
        last = own_work_time(tree, own_since(rec, zone))
        if last is None:
            continue
        if bounce_waits(land_dir, wo, last, lab, promoted):
            continue
        if now - last >= stall_min * 60:
            out.append(f"{zone}: STALLED WORK ORDER {wo}, work in its tree ({tree}) and nothing changed for over "
                       f"{stall_min} min; its coordinator is {'asleep' if s == 'absent' else 'idle'} with no mail. "
                       "Send the lane its next step.")
    return out
