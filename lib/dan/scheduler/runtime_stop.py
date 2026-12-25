"""Runtime.stop: send /exit to the seat's recorded terminal without waiting for it to exit."""
from dan.model.errors import TerminalError
from dan.model.team import Session
from dan.policy.at_input import AT_INPUT
from dan.seat.stop_seat import stop_seat

from .background_tasks import background_tasks
from .constants import STOP_RETRY_MAX_S, STOP_RETRY_S
from .identity_refused import identity_refused
from .recorded_address import recorded_address
from .runtime_confirm_exit import BG_HOLD_S

_STOP_FIELDS = ("stopping_at", "exit_confirmed", "stop_reason")


def stop(self, s: Session, st: dict, reason: str = "asked") -> bool:
    """The recorded address identifies the run. Without one no key is sent. A forced stop may answer
    an existing exit dialog; other stops spare background work. Restore a forced stop's previous fields
    if the screen holds it or the terminal refuses /exit. The loop observes the actual exit separately."""
    rec = st.setdefault(s.key, {})
    address = recorded_address(rec)
    if address is None:
        _unrecorded(self, s, rec, reason)
        return False
    if self.terminals is None:
        self.log(f"stop {s.display}: no terminals (HC_SESSION is not set)")
        return False
    if reason in ("sleep", "idle", "swap", "agents") and _background_held(self, s, st):
        return False
    saved = _force(self, st, s) if reason == "asked" else None
    try:
        hold = self.screen_hold(s, st, esc_ok=rec.get("status") in AT_INPUT,
                                own_paste="key" if reason == "asked" else None)
    except Exception:
        _restore(st, s, saved)
        raise
    if not hold:
        return _send_exit(self, s, st, address, reason, saved)
    return _held_stop(self, s, st, hold, saved)


def _held_stop(self, s, st, hold, saved):
    if hold == "exit dialog" and saved is not None:
        rec = st[s.key]
        if not rec.get("stopping_at") or rec.get("exit_confirmed"):
            return bool(rec.get("stopping_at"))
        self.log(f"stop {s.display}: its exit question went before it was answered; left for a person")
    _restore(st, s, saved)
    return False


def _unrecorded(self, s, rec, reason):
    if reason != "asked" and (rec.get("stop_retry_at") or 0) > self.clock.now():
        return
    if "address" not in rec and rec.get("identity") and identity_refused(self, s, rec):
        rec["stop_refusals"] = (rec.get("stop_refusals") or 0) + 1
        rec["stop_retry_at"] = self.clock.now() + min(STOP_RETRY_S * 2 ** (rec["stop_refusals"] - 1), STOP_RETRY_MAX_S)
        return
    self.log(f"stop {s.display}: no recorded terminal address")


def _send_exit(self, s, st, address, reason, saved):
    try:
        stop_seat(self.terminals, address)
    except TerminalError as e:
        _restore(st, s, saved)
        self.log(f"stop {s.display}: {e}")
        return False
    rec = st[s.key]
    rec.update({"stopping_at": self.clock.now(), "exit_confirmed": False, "stop_reason": reason})
    if reason == "idle" and s.kind == "lane":
        rec["clean_on_exit"] = True
    if reason == "swap":
        rec["start_reason"] = "swap"
    self.log(f"stop {s.display} (/exit, {reason})")
    return True


def _force(self, st, s):
    """Records a pending asked stop and returns the stop fields it replaced, exactly as present; None (nothing
    recorded) when the session's stop is already answered (a dialog already answered is not answered again)."""
    prior = st.get(s.key, {})
    if prior.get("stopping_at") and prior.get("exit_confirmed"):
        return None
    rec = st.setdefault(s.key, {})
    saved = {k: rec[k] for k in _STOP_FIELDS if k in rec}
    rec.update({"stopping_at": self.clock.now(), "exit_confirmed": False, "stop_reason": "asked"})
    return saved


def _restore(st, s, saved):
    """Puts the stop fields back as _force found them; absent ones stay absent (saved None: nothing forced)."""
    if saved is None:
        return
    rec = st[s.key]
    for k in _STOP_FIELDS:
        rec.pop(k, None)
    rec.update(saved)


def _background_held(self, s, st):
    rec = st.setdefault(s.key, {})
    if (rec.get("bg_until") or 0) > self.clock.now():
        self.log(f"stop {s.display} skipped: held for its background work")
        return True
    tasks = background_tasks(self.files, self.transcript(rec), rec.get("starting_at"))
    if not tasks:
        return False
    rec["bg_until"] = self.clock.now() + BG_HOLD_S
    self.log(f"stop {s.display} skipped: background work is running ({tasks[0]}); left alone for "
             f"{BG_HOLD_S // 60} min")
    return True
