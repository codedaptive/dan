"""Runtime.confirm_exit: the answer to Claude's question when /exit meets background work."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..team import Session


BG_HOLD_S = 600              # a session whose /exit was cancelled for its background work is not ended again for
                             # this long (D436, Orc-Tessera #4220: a lane's own land runs in the background, and an
                             # hour's hold kept its slot long after the land ended while lanes with mail waited)


def confirm_exit(self, s: Session, st):
    """Claude asks before /exit when background work runs (a lane's mail watcher): the first
    choice is "Exit and stop tasks". Answer it only when that is the dialog on screen. A stop_reason of
    "asked" answers it (the work stops with the session); "sleep", "idle", "swap" and "agents" cancel the exit
    and leave the session alone for BG_HOLD_S."""
    st.setdefault(s.key, {})["exit_confirmed"] = True
    try:
        screen = self.herdr.agent_read(s.agent, lines=20)
    except HerdrError as e:
        self.log(f"confirm exit {s.display}: {e}")
        return
    if "Background work is running" in screen and "Exit and stop tasks" in screen:
        rec = st.setdefault(s.key, {})
        if rec.get("stop_reason") in ("sleep", "idle", "swap", "agents"):
            # Not a forced end: its background work (a run, a build, its own land) matters more.
            # Cancel the exit and leave it for BG_HOLD_S.
            self.herdr.agent_send_keys(s.agent, "esc")
            rec.update({"stopping_at": None, "bg_until": _pkg.ts() + BG_HOLD_S})
            self.log(f"exit {s.display} cancelled: background work is running; left alone for "
                     f"{BG_HOLD_S // 60} min")
            return
        self.herdr.agent_send_keys(s.agent, "enter")
        self.log(f"confirm exit {s.display}: background work stopped")
    else:
        self.log(f"confirm exit {s.display}: unexpected dialog left for a person")
