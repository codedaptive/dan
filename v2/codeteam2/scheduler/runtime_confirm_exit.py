"""Runtime.confirm_exit: the answer to Claude's question when /exit meets background work."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..team import Session


BG_HOLD_S = 600              # a session whose /exit was cancelled or withheld for its background work is not ended again for
                             # this long (D436, Orc-Tessera #4220: a lane's own land runs in the background, and an
                             # hour's hold kept its slot long after the land ended while lanes with mail waited)


def _shows_dialog(screen: str) -> bool:
    return "Background work is running" in screen and "Exit and stop tasks" in screen


def confirm_exit(self, s: Session, st):
    """Claude asks before /exit when background work runs (a lane's mail watcher): the first choice is
    "Exit and stop tasks", the third "Stay". plan calls this for a session whose /exit is not yet confirmed,
    and once for each blocked episode, since another writer can overwrite the stop record. Answer only that
    dialog. A pending stop with stop_reason "asked" (a forced end) answers "Exit and stop tasks": the work
    stops with the session. Any other stop ("sleep", "idle", "swap", "agents"), or no pending stop at all,
    chooses Stay and leaves the session alone for BG_HOLD_S. With no pending stop on a halted team or one
    going down, nothing is sent: the halt answers the dialog itself."""
    rec = st.setdefault(s.key, {})
    # Marked before the read: a read that fails is not tried again in this blocked episode, as a pending
    # stop's exit_confirmed is not.
    rec["dialog_checked"] = rec.get("state_since")
    pending = bool(rec.get("stopping_at")) and not rec.get("exit_confirmed")
    if pending:
        rec["exit_confirmed"] = True
    elif getattr(self.team, "halted", lambda: False)() or (self.team.dir / "down").exists():
        return
    try:
        screen = self.herdr.agent_read(s.agent, lines=20)
    except HerdrError as e:
        self.log(f"confirm exit {s.display}: {e}")
        return
    if not _shows_dialog(screen):
        if pending:
            self.log(f"confirm exit {s.display}: unexpected dialog left for a person")
        return
    if pending and rec.get("stop_reason") == "asked":
        self.herdr.agent_send_keys(s.agent, "enter")
        self.log(f"confirm exit {s.display}: background work stopped")
        return
    # Not a forced end: its background work (a run, a build, its own land) matters more. The hold is
    # recorded before the follow-up read, so a read that fails still leaves the session alone.
    self.herdr.agent_send_keys(s.agent, "3")
    rec.update({"stopping_at": None, "bg_until": _pkg.ts() + BG_HOLD_S})
    self.log(f"exit {s.display} cancelled: background work is running; left alone for {BG_HOLD_S // 60} min")
    _close_on_stay(self, s)


def _close_on_stay(self, s: Session):
    """"3" may only move the ❯ to Stay: Enter confirms it there; anywhere else (the ❯ still on "1. Exit and
    stop tasks") Esc cancels the exit, so Enter never stops the work."""
    screen = self.herdr.agent_read(s.agent, lines=20)
    if not _shows_dialog(screen):
        return
    on_stay = any(line.lstrip().startswith("❯") and "3. Stay" in line for line in screen.splitlines())
    self.herdr.agent_send_keys(s.agent, "enter" if on_stay else "esc")
