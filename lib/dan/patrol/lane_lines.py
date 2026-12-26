"""The patrol's lines for one lane, from v1's reading of its ledger (`lane_states`), the lane's open work-order trees,
the lane's herdr state, and the lead of each judged ledger row (judged_rows), judged by its own records
(lead_state, SPEC-api-retry-wait-2026-12-02 §4.6)."""
from pathlib import Path

from dan.model.scheduler import READY
from dan.patrol.judged_rows import judged_rows
from dan.patrol.lead_state import ALIVE, lead_state, open_work_order_leads
from dan.policy.lane_session import lane_session
from dan.policy.ledger import tree_tokens
from dan.policy.wait_rows import wait_rows
from dan.policy.wait_rows_parked import wait_rows_parked
from dan.timefmt.epoch import iso_epoch
from dan.timefmt.stamp import Stamp, stamp


def lane_lines(ports, t, n, r, status, st, pending, now, idle_min, records=(), wake_mail=None,
               *, retired: frozenset[str] = frozenset()) -> list[str]:
    """Lane n's patrol lines, in order: IDLE WITH WORK, a line for the lead of each judged row, SERIAL, parked rows,
    ASLEEP WITH WORK, ABSENT WITH MAIL. t: v1's team; r: the lane's manifest entry; status: key -> herdr state; st: the
    loop's state per session; pending: key -> the count of its waiting mail that wakes (neither ride-along nor no-wake);
    idle_min: minutes idle before a lane with work is named; records: the team's open work-order records
    (work_order_records); wake_mail: key -> the store ts of its waiting mail that is neither ride-along nor no-wake
    (FLAG_NO_WAKE), oldest first. The lane's wait rows (wait_rows: those whose stage starts with a WAIT_STAGE word)
    are found once and never judged or counted as running, on any team. Every judged row (judged_rows: each dead row,
    and each non-queued ledger row with a tree or an `agent-` token that v1's skip rules do not skip; never a wait row)
    is judged, in ledger order, by its lead's own records (lead_state on the lane's session with the row's trees and
    tokens, §4.6), never by a quiet folder or the processes in it: DEAD LEAD only when they show it ended; BLOCKED LEAD,
    LEAD IN RETRY WAIT or QUIET LEAD when it is alive or not shown ended; HANDED BACK LEAD when it handed back; LEAD NOT
    FOUND when no helper of the lane's current session is named by the row's `agent-` token or names its folder in a
    prompt. A judged row whose lead ids come only from its stage (stage_only_row: no tree token) gets a line only when
    its lead is found, so never LEAD NOT FOUND, whether or not v1 lists it; a listed active one still counts as running.
    Running leads, which IDLE WITH WORK and SERIAL judge, are the active rows other than wait rows whose lead is
    not found, the judged rows whose lead is blocked, in the retry wait or quiet, and the lane's open work orders whose
    lead is at work and whose tree no judged row and no wait row names (open_work_order_leads, which measures the
    tree only when no lead is found; a row's trees are ports.ledger.lead_paths of its tree tokens); only a dead lead counts as
    dead work for IDLE WITH WORK. Those work orders are counted, and their rows left out of the queue, only for an awake
    lane given records. The parked line counts v1's parked rows less the wait rows among them (wait_rows_parked) and
    the judged rows in neither v1 list whose lead is blocked, in the retry wait or quiet, and is left out at 0. ABSENT
    WITH MAIL (an absent lane whose oldest such mail has waited over idle_min) is the one line here a lane with no
    ledger rows can get. v1.lane_states splits the rows by the leads of the lane's current session transcript
    (st[n]["transcript"], the record lead_state reads); with no transcript it gets "", so v1 reads no registry and each
    judged row reads LEAD NOT FOUND, except a stage-only row, which gets no line. The queue, which IDLE WITH
    WORK, SERIAL and ASLEEP WITH WORK name, leaves out retired names, a queued row whose work order the landing tool
    holds (ports.ledger.landing_holds on <root>/wo/<lane>/<row>) and, for an awake lane given records, a row
    named by open_work_order_leads."""
    lane = ports.ledger.lane_states(t, n, r, now, lane_session(st, n))
    rows, active, dead = lane.rows, lane.active, lane.dead
    stuck = _absent_with_mail(n, status, (wake_mail or {}).get(n), now, idle_min)
    if not rows:
        return stuck
    queued = [name for name in lane.queued
              if name not in retired and not ports.ledger.landing_holds(t, Path(t.root) / "wo" / n / name)]
    awake, quiet = _state(n, status, st, now)
    mailed = bool(pending.get(n))
    waiting = wait_rows(rows)
    judged = judged_rows(ports, t, n, rows, active, dead, waiting)
    leads = {m: lead for m, (ts, ids, found_only) in judged.items()
             if (lead := lead_state(ports.files, st.get(n, {}), ts, ids)) or not found_only}
    gone = [m for m, lead in leads.items() if lead and lead["state"] == "dead"]
    running = _running(waiting, active, leads)
    if records and awake:
        skip = {ports.files.resolve(p) for ts, *_ in judged.values() for p in ts} | _wait_trees(ports, t, n, rows, waiting)
        at_work = open_work_order_leads(ports, t, n, records, skip, now, st.get(n, {}))
        running += len(at_work)
        queued = [name for name in queued if name not in at_work]
    out = _idle(n, awake, quiet, idle_min, running, gone, queued, mailed)
    out += [_lead_line(n, m, lead) for m, lead in leads.items()]
    out += _serial(n, awake, quiet, idle_min, running, queued)
    parked = lane.parked - wait_rows_parked(waiting, active, dead, lane.states) - sum(
        1 for m, lead in leads.items() if m not in active and m not in dead and lead and lead["state"] in ALIVE)
    if parked > 0:
        out.append(_parked(n, parked))
    out += _asleep(n, awake, queued, mailed)
    return out + stuck


def _running(waiting, active, leads) -> int:
    """Running leads among the ledger rows: the active rows not in waiting (the wait rows) whose lead is not found,
    and the judged rows whose lead is ALIVE."""
    return sum(1 for m in dict.fromkeys(active) if m not in waiting and not leads.get(m)) \
        + sum(1 for lead in leads.values() if lead and lead["state"] in ALIVE)


def _wait_trees(ports, t, n, rows, waiting) -> set:
    """The resolved trees (ports.ledger.lead_paths of its tree tokens other than "-") of each ledger row named in waiting."""
    return {ports.files.resolve(p) for name, _, wts in rows
            if name in waiting and (ids := tree_tokens(wts))
            for p in ports.ledger.lead_paths(t, n, ids)}


def _lead_line(n, d, lead) -> str:
    """The patrol line for the lead of judged row d by its state (§4.6: every state named); lead None is not found."""
    if lead is None:
        return (f"{n}: LEAD NOT FOUND on {d}: no helper of the lane's current session is named by its agent- token or "
                f"names its folder")
    state = lead.get("state")
    if state == "dead":
        return (f"{n}: DEAD LEAD on {d}: helper {lead['id']} ({lead['description']}) last wrote at "
                f"{_hm(lead['last_at'])} ({lead['last_what']})")
    if state == "blocked":
        return f"{n}: BLOCKED LEAD on {d}: waits on {lead['waits_on']} since {_hm(lead['since'])}"
    if state == "retry wait":
        return f"{n}: LEAD IN RETRY WAIT on {d}: helper {lead['id']} waits out an API retry since {_hm(lead['since'])}"
    if state == "quiet":
        return f"{n}: QUIET LEAD on {d}: helper {lead['id']} last wrote at {_hm(lead['last_at'])} ({lead['last_what']})"
    return (f"{n}: HANDED BACK LEAD on {d}: helper {lead['id']} ({lead['description']}) handed back, last wrote at "
            f"{_hm(lead['last_at'])}")


def _hm(epoch) -> str:
    return "?" if epoch is None else stamp(epoch, Stamp.MINUTE)


def _state(n, status, st, now) -> tuple[bool, float]:
    s = status.get(n, "absent")
    quiet = (now - (st.get(n, {}).get("state_since") or now)) / 60 if s in READY else 0
    return s != "absent", quiet


def _idle(n, awake, quiet, idle_min, running, dead, queued, mailed) -> list[str]:
    if awake and quiet >= idle_min and not running and (queued or dead) and not mailed:
        return [f"{n}: IDLE WITH WORK, idle {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})"]
    return []


def _serial(n, awake, quiet, idle_min, running, queued) -> list[str]:
    if awake and quiet < idle_min and queued and running < len(queued):
        return [f"{n}: SERIAL, {running} lead running and {len(queued)} queued ({', '.join(queued[:4])}); start a "
                f"lead now for each of the {len(queued)} queued"]
    return []


def _parked(n, parked) -> str:
    # parked is v1's parked count less its parked wait rows (wait_rows_parked) and the rows in neither v1 list whose
    # lead is judged alive (lane_lines). The patrol never judges a wait row or counts one as running, on any team.
    return (f"{n}: {parked} ledger row(s) past queued with no live lead for a day or more; close or "
            f'requeue them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names '
            f"its tree)")


def _asleep(n, awake, queued, mailed) -> list[str]:
    if not awake and queued and not mailed:
        return [f"{n}: ASLEEP WITH WORK, {len(queued)} queued and no mail to wake it"]
    return []


def _absent_with_mail(n, status, waiting, now, idle_min) -> list[str]:
    if status.get(n, "absent") != "absent" or not waiting \
            or now - iso_epoch(waiting[0]) <= idle_min * 60:
        return []
    return [f"{n}: ABSENT WITH MAIL, waiting since {waiting[0][:16].replace('T', ' ')}, not started"]
