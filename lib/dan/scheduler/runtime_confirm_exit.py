"""Runtime.confirm_exit: the answer to Claude's question when /exit meets background work."""
from dan.model.errors import HerdrError
from dan.model.team import Session

from .constants import STOP_GRACE_S
from .runtime_seat_keys import pane_due, seat_keys
from .screen_for_seat import screen_for_seat
from .trust_prompt_held import trust_prompt_held

BG_HOLD_S = 600              # a session whose /exit was cancelled or withheld for its background work is not ended again for
                             # this long (Orc-Tessera #4220: a lane's own land runs in the background, and an
                             # hour's hold kept its slot long after the land ended while lanes with mail waited)


def confirm_exit(self, s: Session, st, explicit: bool = False):
    """explicit says a person's stop is being issued now: its answer is sent even before a pane's refusal deadline."""
    rec = st.setdefault(s.key, {})
    rec["dialog_checked"] = rec.get("state_since")
    if not rec.get("stopping_at") or rec.get("exit_confirmed") or not rec.get("identity"):
        return
    forced = rec.get("stop_reason") == "asked"
    rec["exit_confirmed"] = True
    if not _dialog_shown(self, s, rec, forced):
        return
    if not explicit and not pane_due(self, rec):
        rec["exit_confirmed"] = False
        return
    if forced:
        _exit_and_stop(self, s, rec, explicit)
        return
    _stay(self, s, rec)


def _stay(self, s: Session, rec: dict) -> None:
    """Presses "3", then the closing key. Once "3" is in, a refused closing key is all this stop retries."""
    if rec.get("stay_closing") != rec["stopping_at"] and not seat_keys(self, s, rec, "3"):
        rec["exit_confirmed"] = False
        return
    try:
        if _close_on(self, s, rec, "3. Stay") is False:
            rec["stay_closing"] = rec["stopping_at"]
            rec["exit_confirmed"] = False
    finally:
        if rec["exit_confirmed"]:
            rec.update(stopping_at=None, bg_until=self.clock.now() + BG_HOLD_S, clean_on_exit=None, seat_resume=None)
            self.log(f"exit {s.display} cancelled: background work is running; left alone for {BG_HOLD_S // 60} min")


def _dialog_shown(self, s: Session, rec, forced: bool) -> bool:
    try:
        screen = self.herdr.agent_screen(s.agent, lines=20)
    except HerdrError as e:
        if forced:
            rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}" + ("; exit cancelled, left for a person" if forced else ""))
        return False
    if trust_prompt_held(self, s, rec, lambda: screen):
        rec["exit_confirmed"] = False
        return False
    if screen_for_seat(self, s).exit_dialog(screen):
        return True
    if self.clock.now() - rec["stopping_at"] < STOP_GRACE_S:
        rec["exit_confirmed"] = False
        if rec.get("dialog_awaited") != rec["stopping_at"]:
            rec["dialog_awaited"] = rec["stopping_at"]
            self.log(f"confirm exit {s.display}: no exit dialog shown yet; waiting for it")
        return False
    if forced:
        rec["stopping_at"] = None
    self.log(f"confirm exit {s.display}: unexpected dialog left for a person")
    return False


def _exit_and_stop(self, s: Session, rec, explicit: bool):
    """Answers "1. Exit and stop tasks"; drops the stop (stopping_at None) when the choice is not taken: "1",
    _close_on's read or its Enter or Esc fails or is refused, or _close_on cancels with Esc."""
    try:
        key = (seat_keys(self, s, rec, "1", explicit=explicit)
               and _close_on(self, s, rec, "1. Exit and stop tasks", explicit))
    except HerdrError as e:
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}; exit cancelled, left for a person")
        return
    if key is False:
        rec["stopping_at"] = None
    elif key == "esc":
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: Exit and stop tasks not selected; exit cancelled, left for a person")
    else:
        self.log(f"confirm exit {s.display}: background work stopped")


def _close_on(self, s: Session, rec: dict, choice: str, explicit: bool = False):
    screen = self.herdr.agent_screen(s.agent, lines=20)
    reader = screen_for_seat(self, s)
    if not reader.exit_dialog(screen):
        return None
    lines = map(reader.plain, screen.splitlines())
    on_choice = any(line.lstrip().startswith("❯") and choice in line for line in lines)
    key = "enter" if on_choice else "esc"
    return key if seat_keys(self, s, rec, key, explicit=explicit) else False
