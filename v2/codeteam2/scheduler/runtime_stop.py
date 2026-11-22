"""Runtime.stop: /exit to a session."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..team import Session
from .constants import READY


def stop(self, s: Session, st, reason="asked"):
    """/exit, unless someone is typing into it or its pane shows a subagent's view (where /exit would reach
    that agent, not the session): then False, with no key sent (the walk back to main is deliver's). With the
    keyboard in the background-tasks list it sends Esc back to the input box only when the session's recorded
    herdr status is idle or done (Esc would interrupt a turn), otherwise no key; either way False. plan
    passes over a lane recorded in a subagent's view or with a draft until the tick clears the record (its screen
    read, or the session no longer running; DECISIONS 104).
    reason: "asked" (sleep --force, down, halt) stops background work too; "sleep", "idle", "swap" and "agents"
    (the missing-agent check's resume) leave a session whose background work runs (see confirm_exit)."""
    if self.screen_hold(s, st, esc_ok=st.get(s.key, {}).get("status") in READY):
        return False
    try:
        self.herdr.agent_prompt(s.agent, "/exit")
        st.setdefault(s.key, {}).update({"stopping_at": _pkg.ts(), "exit_confirmed": False, "stop_reason": reason})
        self.log(f"stop {s.display} (/exit, {reason})")
        return True
    except HerdrError as e:
        self.log(f"stop {s.display}: {e}")
        return False
