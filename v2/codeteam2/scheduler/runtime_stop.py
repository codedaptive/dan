"""Runtime.stop: /exit to a session, and the answer to Claude's question when background work runs."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (test_v2.py, integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..team import Session


BG_HOLD_S = 600              # a session whose /exit was cancelled for its background work is not ended again for
                             # this long (D436, Orc-Tessera #4220: a lane's own land runs in the background, and an
                             # hour's hold kept its slot long after the land ended while lanes with mail waited)


def stop(self, s: Session, st, reason="asked"):
    """/exit, unless someone is typing into it or its pane shows a subagent's view (where /exit would reach
    that agent, not the session): then False. plan passes over a lane recorded in a subagent's view or with a
    draft until the tick clears the record (its screen read, or the session no longer running; DECISIONS 104).
    reason: "asked" (sleep --force, down, halt) stops background work too; "sleep", "idle", "swap" and "agents"
    (the missing-agent check's resume) leave a session whose background work runs (see confirm_exit)."""
    if self.screen_hold(s, st, esc_ok=True):
        return False
    try:
        self.herdr.agent_prompt(s.agent, "/exit")
        st.setdefault(s.key, {}).update({"stopping_at": _pkg.ts(), "exit_confirmed": False, "stop_reason": reason})
        self.log(f"stop {s.display} (/exit, {reason})")
        return True
    except HerdrError as e:
        self.log(f"stop {s.display}: {e}")
        return False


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
