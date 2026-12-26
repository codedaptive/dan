"""stalled_work_orders: open work orders with work in them that nobody has touched for a while."""
from pathlib import Path

from dan.model.patrol import PATROL_IDLE_MIN
from dan.model.scheduler import READY
from dan.patrol.own_work_time import own_work_time
from dan.policy.own_since import own_since
from dan.team.entries import directory

from .covered_tree import covered_tree
from .work_order_records import work_order_records

STALL_MIN = 60          # a work order tree with work in it, untouched this long, with its coordinator asleep or idle


def stalled_work_orders(ports, land_dir, status, st, pending, now, idle_min=PATROL_IDLE_MIN, stall_min=STALL_MIN, landing=frozenset(),
                        held=frozenset(), records=None, staged=frozenset(), ledgered=None):
    """Branch flow v5 (Bob, 2026-11-09: forge sat all day with eventlog's rework untouched since 07:30, its coordinator
    asleep and the orchestrator idle, and nothing said so). One line per open work order that holds work (a commit of
    its own past own_since), is not queued for landing, is not held on purpose (`codeteam-land wo-hold`, moot #3921),
    has not changed for stall_min minutes, and whose zone's coordinator is asleep, or idle idle_min minutes, with no
    mail waiting that wakes (neither ride-along nor no-wake). The line carries no changing number, so it is new once.
    A work order a live land names (`landing`, from running_lands) is not stalled: Stage 2 changes nothing in its tree
    for the whole run (Orc-Moot #4070). When `landing` is None the list is unknown and no line is given.
    Nor is one whose zone is in `held`, the lanes the user holds (team/held/<lane>): that stops the whole lane,
    where wo-hold stops one work order. records: the open work-order records already read this round
    (work_order_records); None reads them from land_dir. Nor is one whose tree is in `staged` (staged_trees):
    a ledger row whose stage starts with a WAIT_STAGE word (waits, held, handed ...) stages it, and v1's lane_work skips
    such a row too. Nor is one covered_tree finds covered, given `ledgered` (ledgered_trees); None covers no tree."""
    if landing is None:
        return []
    out = []
    for rec in work_order_records(ports.files, land_dir) if records is None else records:
        tree, zone, wo = Path(rec["tree"]), rec["zone"], rec["wo"]
        if (rec.get("queued") or rec.get("held") or zone in held or wo in landing or tree in staged or not directory(ports.files, tree)
                or zone == "orc" or wo.startswith(("docs-", "revert-"))):
            continue
        s = status.get(zone, "absent")
        quiet = (now - (st.get(zone, {}).get("state_since") or now)) / 60
        if pending.get(zone) or not (s == "absent" or (s in READY and quiet >= idle_min)):
            continue
        last = own_work_time(ports.git, tree, own_since(rec, zone))
        if last is None:
            continue
        if now - last >= stall_min * 60 and not covered_tree(ports, rec, ledgered):
            out.append(f"{zone}: STALLED WORK ORDER {wo}, work in its tree ({tree}) and nothing changed for over "
                       f"{stall_min} min; its coordinator is {'asleep' if s == 'absent' else 'idle'} with no mail. "
                       "Send the lane its next step.")
    return out
