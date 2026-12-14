"""Runtime.confirm_exit: the answer to Claude's question when /exit meets background work."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from dan.model.errors import HerdrError
from ..screen import exit_dialog
from dan.model.team import Session
from .constants import STOP_GRACE_S


BG_HOLD_S = 600              # a session whose /exit was cancelled or withheld for its background work is not ended again for
                             # this long (Orc-Tessera #4220: a lane's own land runs in the background, and an
                             # hour's hold kept its slot long after the land ended while lanes with mail waited)


def confirm_exit(self, s: Session, st):
    """Claude asks before /exit when background work runs (a lane's mail watcher): the first choice is
    "Exit and stop tasks", the second "Move to background and exit", the third "Stay". plan calls this for a
    session whose /exit is not yet confirmed, and once for each blocked episode, since another writer can
    overwrite the stop record; screen_hold calls it on the same terms when its read shows the dialog, since
    herdr can show such a session working rather than blocked. Answer only that dialog (screen.exit_dialog).
    A pending stop whose read shows no dialog while its stopping_at is recent (under STOP_GRACE_S; the /exit's
    time, or when Runtime.stop recorded a forced stop before its screen read) stays pending (_dialog_shown),
    so a dialog that shows a moment after an /exit gets the stop's own answer; on Runtime.stop's own forced path,
    where no /exit was sent, stop puts the record back instead.
    A pending stop with stop_reason "asked" (a forced end) chooses "Exit and stop tasks" ("1", then
    _close_on), so the work stops with the session; when that choice is not taken (its read fails, or shows
    no dialog once stopping_at is STOP_GRACE_S old, "1" or the follow-up fails, or _close_on cancels with Esc)
    the stop is dropped (stopping_at None), which is how Runtime.stop, reading its forced record after
    screen_hold, learns the exit did not happen. Any other stop ("sleep", "idle", "swap", "agents") chooses
    Stay ("3", then _close_on) and leaves the session alone for BG_HOLD_S. A lane that stays is not cleaned for
    an idle exit (clean_on_exit None) and its next start is not a seat resume (seat_resume None).
    "confirm_exit answers only a pending stop whose check has already passed" (SPEC-gortex-additions-2026-11-28,
    section 3, "How the loop applies it" point 3): Runtime.stop checks the session's identity before it writes
    the stop record, so a pending stop whose record holds an identity has passed it. A pending stop with no
    recorded identity (a record written before identities were recorded) never passed it. A dialog with no
    pending stop, or with a pending stop and no recorded identity, is left for a person: nothing is read or
    sent and no hold is set; only dialog_checked is recorded. That covers a halted team or one going down,
    where the halt answers the dialog itself."""
    rec = st.setdefault(s.key, {})
    # Marked before the read: a read that fails is not tried again in this blocked episode, as a pending
    # stop's exit_confirmed is not.
    rec["dialog_checked"] = rec.get("state_since")
    if not rec.get("stopping_at") or rec.get("exit_confirmed") or not rec.get("identity"):
        return              # no stop whose identity check passed: the dialog is left for a person (spec point 3)
    forced = rec.get("stop_reason") == "asked"
    rec["exit_confirmed"] = True
    if not _dialog_shown(self, s, rec, forced):
        return
    if forced:
        _exit_and_stop(self, s, rec)
        return
    # Not a forced end: its background work (a run, a build, its own land) matters more. The hold is
    # recorded before the follow-up read, so a read that fails still leaves the session alone.
    self.herdr.agent_send_keys(s.agent, "3")
    rec.update({"stopping_at": None, "bg_until": _pkg.ts() + BG_HOLD_S, "clean_on_exit": None,
                "seat_resume": None})
    self.log(f"exit {s.display} cancelled: background work is running; left alone for {BG_HOLD_S // 60} min")
    _close_on(self, s, "3. Stay")


def _dialog_shown(self, s: Session, rec, forced: bool) -> bool:
    """Whether a pending stop's session screen shows the exit dialog (screen.exit_dialog). A read that fails
    drops a forced stop (stopping_at None) and is logged. A read without the dialog while stopping_at is recent (under STOP_GRACE_S) puts it back to pending (exit_confirmed False, stopping_at kept), since
    Claude may show the dialog a moment after an /exit (Runtime.stop puts back a forced record it left this
    way); that is logged once per stop (dialog_awaited holds the stopping_at it was logged for). Once
    stopping_at is older, a read without the dialog drops a forced stop and logs "unexpected dialog left for a
    person"."""
    try:
        screen = self.herdr.agent_read(s.agent, lines=20)
    except HerdrError as e:
        if forced:
            rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}" + ("; exit cancelled, left for a person" if forced else ""))
        return False
    if exit_dialog(screen):
        return True
    if _pkg.ts() - rec["stopping_at"] < STOP_GRACE_S:
        rec["exit_confirmed"] = False
        if rec.get("dialog_awaited") != rec["stopping_at"]:
            rec["dialog_awaited"] = rec["stopping_at"]
            self.log(f"confirm exit {s.display}: no exit dialog shown yet; waiting for it")
        return False
    if forced:
        rec["stopping_at"] = None
    self.log(f"confirm exit {s.display}: unexpected dialog left for a person")
    return False


def _exit_and_stop(self, s: Session, rec):
    """Answers "1. Exit and stop tasks"; drops the stop (stopping_at None) when the choice is not taken: "1",
    _close_on's read or its Enter or Esc fails (HerdrError), or _close_on cancels with Esc."""
    try:
        self.herdr.agent_send_keys(s.agent, "1")
        key = _close_on(self, s, "1. Exit and stop tasks")
    except HerdrError as e:
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}; exit cancelled, left for a person")
        return
    if key == "esc":
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: Exit and stop tasks not selected; exit cancelled, left for a person")
    else:
        self.log(f"confirm exit {s.display}: background work stopped")


def _close_on(self, s: Session, choice: str):
    """A digit key may only move the ❯ to its choice row (choice: "1. Exit and stop tasks" or "3. Stay"):
    while the screen still shows the dialog (screen.exit_dialog), Enter confirms that choice only with the ❯
    on its row; on any other row (as "2. Move to background and exit", which would end the session and leave
    its work running) Esc cancels the exit, so Enter never takes a choice the caller did not make. Returns the
    key sent ("enter" or "esc"), or None when the dialog is already gone."""
    screen = self.herdr.agent_read(s.agent, lines=20)
    if not exit_dialog(screen):
        return None
    on_choice = any(line.lstrip().startswith("❯") and choice in line for line in screen.splitlines())
    key = "enter" if on_choice else "esc"
    self.herdr.agent_send_keys(s.agent, key)
    return key
