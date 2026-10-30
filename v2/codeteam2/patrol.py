"""codeteam v1's patrol, run by the v2 loop: what the orchestrator would otherwise learn only by asking.

The checks are v1's (its lane ledgers through `lane_work`, its branch rule through `branch_leftovers`);
only the source of a session's state changes, from v1's guesses to herdr's. Findings are recorded in
team/v2/patrol.json, shown by `codeteam2 status` and the board, and the new ones ride along with the
orchestrator's next prompt instead of waking it (spend analysis, 2026-10-25: Opus request leads
waited 276 h in total; report stalls without waking the orchestrator each time).
"""
import json
import time
from pathlib import Path

READY = ("idle", "done")

TEXT = ("PATROL (codeteam, riding along): act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
        "its next queued request. DEAD LEAD: tell the lane its lead is gone and to start a new one from the lead's "
        "worktree and the order. SERIAL: tell the lane which queued requests touch different files and can run as "
        "parallel leads. BRANCHES: find whose they are; finished work's branches go (here and on GitHub), live "
        "work's get pushed. Lines: ")


def findings(team, status, st, store, now=None):
    """The patrol lines for a v2 team. status: key -> herdr state; st: the loop's state per session."""
    from .team import v1
    now = now or time.time()
    t, tj = team.t, team.team_json()
    pending = {}
    for m in store.pending(held=True):
        pending[m["target"]] = pending.get(m["target"], 0) + 1
    idle_min = v1.PATROL_IDLE_MIN
    flags = []
    for n, r in sorted(tj["lanes"].items()):
        rows, active, dead, parked, queued = v1.lane_work(t, n, r, now)
        if not rows:
            continue
        s = status.get(n, "absent")
        awake = s != "absent"
        quiet = (now - (st.get(n, {}).get("state_since") or now)) / 60 if s in READY else 0
        if awake and quiet >= idle_min and not active and (queued or dead) and not pending.get(n):
            flags.append(f"{n}: IDLE WITH WORK, idle {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})")
        for d in dead:
            flags.append(f"{n}: DEAD LEAD on {d}, its worktree untouched {v1.PATROL_DEAD_MIN}+ min and nothing running in it")
        if awake and len(queued) >= 2 and len(active) <= 1 and quiet < idle_min:
            flags.append(f"{n}: SERIAL, {len(active)} lead running and {len(queued)} queued ({', '.join(queued[:4])})")
        if parked:
            flags.append(f"{n}: {parked} ledger row(s) past queued with no live lead for a day or more; close or requeue them")
        if not awake and queued and not pending.get(n):
            flags.append(f"{n}: ASLEEP WITH WORK, {len(queued)} queued and no mail to wake it")
    try:
        el, er, um, *_ = v1.branch_leftovers(t, tj)
        if el or er or um:
            flags.append(f"BRANCHES: {len(el)} here and {len(er)} on GitHub outside the rule, {len(um)} not mirrored "
                         f"(codeteam branch-audit lists them): " + ", ".join((el + er + um)[:6]))
    except Exception:      # the branch audit needs git and the network; a patrol never fails on it
        pass
    return flags


def record(path, lines, now=None):
    """Save the current findings; return the ones not seen in the last patrol."""
    path = Path(path)
    try:
        prev = set(json.loads(path.read_text()).get("lines", []))
    except (OSError, ValueError):
        prev = set()
    path.write_text(json.dumps({"at": now or time.time(), "lines": lines}, indent=1))
    return [x for x in lines if x not in prev]


def latest(path):
    """(epoch, lines) of the last patrol, or (None, [])."""
    try:
        d = json.loads(Path(path).read_text())
        return d.get("at"), d.get("lines", [])
    except (OSError, ValueError):
        return None, []
