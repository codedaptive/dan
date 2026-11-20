"""up's and launch's start of one session, waiting first while another session's start holds it; none once the team is
halted."""
from collections.abc import Callable
import time

from . import scheduler
from .start_held import start_held
from .turn_since_start import TURN_STATUSES, turn_since_start

# How often up or launch looks again while a start holds it: a first turn shows within seconds, and each look is
# one read of the state file and one herdr observation.
UP_POLL_S = 1


def up_start(rt, ws, s, st: dict, resume: bool, now: Callable[[], float] | None = None,
             sleep: Callable[[float], None] | None = None) -> bool:
    """Start s with rt.start once no other session's start holds it (start_held). While held: poll every UP_POLL_S,
    reloading the state file (so a running loop's starts hold too) and marking the first turn of each start herdr
    shows working, blocked or past its start's completion count. start_held lets a start hold for at most
    START_STAGGER_S, which bounds the wait behind each one. now and sleep default to scheduler.ts and time.sleep,
    looked up at the call. Before the wait, after each poll and before the start it checks rt.team.halted() (the
    user's whole-team stop): once halted it logs one line, stops waiting and returns False without starting. True when
    the start was made."""
    now = now or scheduler.ts
    sleep = sleep or time.sleep
    logged = False
    while not (halted := rt.team.halted()) and (holder := start_held(st, s.key, now())):
        if not logged:
            # A start made by a running loop can be stamped a moment after now: it shows as 0 s ago.
            ago = max(0, int(now() - st[holder]["starting_at"]))
            rt.log(f"start {s.display} waits: {holder} started {ago}s ago and has not shown its first turn")
            logged = True
        sleep(UP_POLL_S)
        _reload(rt, st)
        _mark_first_turns(st, rt.observe(ws))
    if halted:
        rt.log(f"start {s.display} not made: the team is HALTED")
        return False
    return rt.start(s, st, resume=resume)


def _reload(rt, st: dict) -> None:
    # The reload replaces each record, dropping the first turns up marked but never saves: they gate only up's and
    # launch's own wait (tick works out the persisted first turn from herdr itself), so each is kept for the same
    # start, not a newer one.
    seen = {k: rec["starting_at"] for k, rec in st.items() if rec.get("first_turn_seen") and rec.get("starting_at")}
    st.update(rt.team.load_state())
    for k, at in seen.items():
        if st[k].get("starting_at") == at:
            st[k]["first_turn_seen"] = True


def _mark_first_turns(st: dict, obs: dict) -> None:
    # up starts only absent sessions, so a working or blocked status shows the first turn; tick marks the same on a
    # status change.
    for k, view in obs.items():
        rec = st.get(k)
        if not rec or not rec.get("starting_at") or rec.get("first_turn_seen"):
            continue
        if view[0] in TURN_STATUSES or turn_since_start(
                rec, view[3] if len(view) > 3 else None, view[4] if len(view) > 4 else None):
            rec["first_turn_seen"] = True
