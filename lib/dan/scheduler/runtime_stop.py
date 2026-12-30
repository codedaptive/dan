"""Runtime.stop: /exit to a session, only when its process is the one its start recorded."""
from dan.manifest.seats import loop_seat_name
from dan.model.errors import HerdrError, Refused
from dan.model.scheduler import READY
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .background_tasks import background_tasks
from .codex_pane_transport import CodexPaneTransport
from .constants import STOP_RETRY_MAX_S, STOP_RETRY_S
from .identity_refused import identity_refused
from .orc_send import orc_send
from .runtime_confirm_exit import BG_HOLD_S
from .runtime_seat_keys import (clear_owed, composer_takes, current_pane, exit_owed, exit_refused, owed_exit,
                                pane_retry_at, pane_seat, pane_sent)
from .trust_prompt_held import trust_prompt_held

OWN_EXIT = "own exit"
_STOP_FIELDS = ("stopping_at", "exit_confirmed", "stop_reason")


def _can_stop(self, s, rec, reason):
    rec.pop("stop_screen_hold", None)
    unasked = reason in ("sleep", "idle", "swap", "agents")
    episode = _refusal_episode(rec)
    agent_due = episode["retry_at"] if episode else 0
    if unasked and max(rec.get("stop_retry_at") or 0, agent_due, pane_retry_at(rec)) > self.clock.now():
        return False
    refused = identity_refused(self, s, rec)
    if refused:
        rec["stop_refusals"] = (rec.get("stop_refusals") or 0) + 1
        rec["stop_retry_at"] = self.clock.now() + _retry_delay(rec["stop_refusals"])
    if agent_due > self.clock.now():
        rec["stop_retry_at"] = max(rec.get("stop_retry_at") or 0, agent_due)
    if refused:
        return False
    return not (unasked and _background_held(self, s, rec))


def retry_exit(self, s: Session, rec: dict) -> bool:
    """The one decision to press Enter on an owed /exit, for the loop and halt alike. It is never an explicit
    request, so it waits out the identity and refusal deadlines."""
    owed = owed_exit(rec)
    if not owed or max(rec.get("stop_retry_at") or 0, pane_retry_at(rec)) > self.clock.now():
        return False
    screen = self.screen(s)
    if trust_prompt_held(self, s, rec, lambda: screen) or not exit_owed(self, s, rec, screen):
        return False
    return _can_stop(self, s, rec, owed["reason"]) and _send_exit(self, s, rec, owed["reason"], None, owed["pane"])


def stop(self, s: Session, st, reason="asked") -> bool:
    """Send /exit only to this start's process and only when the screen allows it."""
    rec = st.setdefault(s.key, {})
    if not _can_stop(self, s, rec, reason):
        return False
    saved = _force(self, rec) if reason == "asked" else None
    try:
        hold = self.screen_hold(s, st, esc_ok=rec.get("status") in READY,
                                own_paste="asked" if reason == "asked" else None)
    except Exception:
        _restore(rec, saved)
        raise
    if hold == "exit dialog" and saved is not None:
        if rec.get("stopping_at") and rec.get("exit_confirmed"):
            return True
        rec["stop_screen_hold"] = hold
        if rec.get("stopping_at"):
            _restore(rec, saved)
            self.log(f"stop {s.display}: its exit question went before it was answered; left for a person")
        return False
    if hold and hold != OWN_EXIT:
        rec["stop_screen_hold"] = hold
        _restore(rec, saved)
        return False
    pane = owed_exit(rec)["pane"] if hold == OWN_EXIT else None
    return _send_exit(self, s, rec, reason, saved, pane)


def _send_exit(self, s, rec, reason, saved, pane):
    """pane holds this start's typed /exit that still needs its Enter; None when /exit is still to be sent."""
    by_pane = pane_seat(self, s.key)
    if by_pane and not composer_takes(self, s, rec, pane):
        _restore(rec, saved)
        return False
    try:
        if pane and current_pane(self, s) != pane:
            _restore(rec, saved)
            return False
        if by_pane:
            CodexPaneTransport(herdr=self.herdr, clock=self.clock).send_exit(s.agent, pane)
        else:
            self.herdr.agent_prompt(s.agent, "/exit")
    except (HerdrError, Refused) as e:
        _restore(rec, saved)
        (_pane_exit_refused if by_pane else _herdr_refused)(self, s, rec, reason, e)
        return False
    if by_pane:
        pane_sent(self, rec)
    if rec.pop("stop_refused", None):
        rec["stop_retry_at"] = None
    clear_owed(rec, "exit")
    rec.update({"stopping_at": self.clock.now(), "exit_confirmed": False, "stop_reason": reason})
    if reason == "idle" and s.kind == "lane":
        rec["clean_on_exit"] = True
    self.log(f"stop {s.display} (/exit, {reason})")
    return True


def _pane_exit_refused(self, s, rec, reason, error):
    if exit_refused(self, s, rec, reason, error):
        self.log(f"stop {s.display}: {error}")


def _refusal_episode(rec):
    episode = rec.get("stop_refused")
    return episode if episode and episode["start"] == rec.get("starting_at") else None


def _herdr_refused(self, s, rec, reason, error):
    episode = _refusal_episode(rec)
    first = not episode
    if first:
        episode = rec["stop_refused"] = {"start": rec.get("starting_at"), "delays": 0, "retry_at": 0}
    if reason != "asked":
        episode["delays"] += 1
        episode["retry_at"] = rec["stop_retry_at"] = self.clock.now() + _retry_delay(episode["delays"])
    if not first:
        return
    self.log(f"stop {s.display}: {error}")
    home = self.ports.child_env().get("HOME")
    record_seat_fault(
        self.files, self.clock, fault_log_path(home) if home else None, reason="stop-refused", folder=str(s.cwd),
        log=self.log, who=s.display, orchestrator=loop_seat_name(self.team.data.manifest, "orchestrator"),
        send=orc_send(self))


def _retry_delay(refusals):
    return min(STOP_RETRY_S * 2 ** (refusals - 1), STOP_RETRY_MAX_S)


def _force(self, rec):
    """Save the fields replaced by an asked stop unless its dialog was already answered."""
    if rec.get("stopping_at") and rec.get("exit_confirmed"):
        return None
    saved = {k: rec[k] for k in _STOP_FIELDS if k in rec}
    rec.update({"stopping_at": self.clock.now(), "exit_confirmed": False, "stop_reason": "asked"})
    return saved


def _restore(rec, saved):
    """Puts the stop fields back as _force found them; absent ones stay absent (saved None: nothing forced)."""
    if saved is None:
        return
    for k in _STOP_FIELDS:
        rec.pop(k, None)
    rec.update(saved)


def _background_held(self, s, rec):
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
