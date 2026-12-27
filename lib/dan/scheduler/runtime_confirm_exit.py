from dan.model.errors import TerminalError
from dan.model.team import Session

from .answer_exit_dialog import answer_exit_dialog
from .constants import STOP_GRACE_S
from .recorded_address import recorded_address

BG_HOLD_S = 600


def confirm_exit(self, s: Session, st: dict, text: str | None = None) -> None:
    rec = st.setdefault(s.key, {})
    rec["dialog_checked"] = rec.get("state_since")
    if not rec.get("stopping_at") or rec.get("exit_confirmed") or self.terminals is None:
        return
    address = recorded_address(rec)
    if address is None:
        return
    forced = rec.get("stop_reason") == "asked"
    rec["exit_confirmed"] = True
    if not _dialog_shown(self, s, rec, forced, address, text):
        return
    if forced:
        _exit_and_stop(self, s, rec, address)
        return
    rec.update({"stopping_at": None, "bg_until": self.clock.now() + BG_HOLD_S, "clean_on_exit": None,
                "seat_resume": None})
    self.log(f"exit {s.display} cancelled: background work is running; left alone for {BG_HOLD_S // 60} min")
    try:
        answer_exit_dialog(self.terminals, self.ports.screen, address, "3. Stay")
    except TerminalError as e:
        self.log(f"confirm exit {s.display}: {e}")


def _dialog_shown(self, s: Session, rec: dict, forced: bool, address: str, text: str | None) -> bool:
    try:
        if text is None:
            text = self.terminals.read(address, lines=20)
    except TerminalError as e:
        if forced:
            rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}" + ("; exit cancelled, left for a person" if forced else ""))
        return False
    if self.ports.screen.exit_dialog(text):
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


def _exit_and_stop(self, s: Session, rec: dict, address: str) -> None:
    try:
        key = answer_exit_dialog(self.terminals, self.ports.screen, address, "1. Exit and stop tasks")
    except TerminalError as e:
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: {e}; exit cancelled, left for a person")
        return
    if key == "esc":
        rec["stopping_at"] = None
        self.log(f"confirm exit {s.display}: Exit and stop tasks not selected; exit cancelled, left for a person")
    else:
        self.log(f"confirm exit {s.display}: background work stopped")
