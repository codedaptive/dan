"""Runtime.stop: /exit to a session, only when its process is the one its start recorded."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from dan.model.errors import HerdrError
from dan.model.team import Session
from .background_tasks import background_tasks
from dan.model.scheduler import READY
from .constants import STOP_RETRY_MAX_S, STOP_RETRY_S
from .identity_refused import identity_refused
from .runtime_confirm_exit import BG_HOLD_S

_STOP_FIELDS = ("stopping_at", "exit_confirmed", "stop_reason")


def stop(self, s: Session, st, reason="asked"):
    """/exit, unless someone is typing into it, it stands at a permission prompt, or its pane
    shows a subagent's view (where /exit would reach that agent, not the session): then False, and no /exit is
    sent (the walk back to main is deliver's); a permission prompt past its wait is answered No by that same
    screen_hold read. With the keyboard in the background-tasks list it sends Esc back to the input box only when
    the session's recorded herdr status is idle or done (Esc would interrupt a turn), otherwise no key; either way
    False. plan passes over a lane recorded in a subagent's view or with a draft until the tick clears the record
    (its screen read, or the session no longer running).
    The loop's own unsent delivery in its input box gets Enter from a forced stop (reason "asked") and the /exit
    follows; any other reason leaves it unsent, held as "typing" (screen_hold's own_paste, SPEC-v2-idle 1.2).
    While it shows Claude's "Background work is running" question, stop sends no /exit. A forced stop
    (reason "asked": sleep --force, down, halt) on a session whose stop is not already answered records itself
    as a pending asked stop before the screen read, so screen_hold has confirm_exit answer "1. Exit and stop
    tasks": True when that answer was given (stopping_at kept, exit_confirmed True), False when
    confirm_exit gave it up (stopping_at None). When confirm_exit's own read does not show the dialog that
    screen_hold's read showed, nothing is answered and no /exit stands behind the pending record: the stop
    fields go back as they were, that is logged, and it is False, the dialog left for a person. Any other
    hold, a screen read that raises, or an /exit herdr refuses puts the stop fields back as they were too.
    Every other reason meets the dialog with False, and screen_hold answers it Stay through confirm_exit when
    its stop is pending.
    reason: "asked" stops background work too; "sleep", "idle", "swap" and "agents" (the missing-agent check's
    resume) leave a session whose background work runs (see confirm_exit). Those four first check for that
    work and send no key at all while its hold (bg_until) runs or its transcript shows a background task
    started since it started and not yet ended: then False, and a task seen sets the hold to BG_HOLD_S, since
    an /exit there opens Claude's "Background work is running" dialog.
    An /exit sent to a lane for "idle" marks it clean_on_exit: once herdr shows it gone, the tick runs zone-clean
    in its zone folder (clean_idle_lane).
    Before all of that, for every reason: a session whose process is not the one this start recorded (its pid
    and birth token, identity_refused) gets no key at all, Esc included, its unknown owner recorded; False.
    Each such refusal backs the next try off (stop_retry_at, STOP_RETRY_S doubling per refusal up to
    STOP_RETRY_MAX_S); until then "sleep", "idle", "swap" and "agents" return False at once, with no herdr call
    and no log line. A forced stop ("asked") always runs the check."""
    rec = st.setdefault(s.key, {})
    if reason in ("sleep", "idle", "swap", "agents") and (rec.get("stop_retry_at") or 0) > _pkg.ts():
        return False
    if identity_refused(self, s, rec):
        rec["stop_refusals"] = (rec.get("stop_refusals") or 0) + 1
        rec["stop_retry_at"] = _pkg.ts() + min(STOP_RETRY_S * 2 ** (rec["stop_refusals"] - 1), STOP_RETRY_MAX_S)
        return False
    if reason in ("sleep", "idle", "swap", "agents") and _background_held(self, s, st):
        return False
    saved = _force(st, s) if reason == "asked" else None
    try:
        hold = self.screen_hold(s, st, esc_ok=st.get(s.key, {}).get("status") in READY,
                                own_paste="key" if reason == "asked" else None)
    except Exception:
        _restore(st, s, saved)
        raise
    if hold == "exit dialog" and saved is not None:
        rec = st[s.key]
        if rec.get("stopping_at") and not rec.get("exit_confirmed"):
            _restore(st, s, saved)
            self.log(f"stop {s.display}: its exit question went before it was answered; left for a person")
            return False
        return bool(rec.get("stopping_at"))
    if hold:
        _restore(st, s, saved)
        return False
    try:
        self.herdr.agent_prompt(s.agent, "/exit")
        rec = st.setdefault(s.key, {})
        rec.update({"stopping_at": _pkg.ts(), "exit_confirmed": False, "stop_reason": reason})
        if reason == "idle" and s.kind == "lane":
            rec["clean_on_exit"] = True       # the tick cleans its zone folder once it has exited
        self.log(f"stop {s.display} (/exit, {reason})")
        return True
    except HerdrError as e:
        _restore(st, s, saved)
        self.log(f"stop {s.display}: {e}")
        return False


def _force(st, s):
    """Records a pending asked stop and returns the stop fields it replaced, exactly as present; None (nothing
    recorded) when the session's stop is already answered (a dialog already answered is not answered again)."""
    prior = st.get(s.key, {})
    if prior.get("stopping_at") and prior.get("exit_confirmed"):
        return None
    rec = st.setdefault(s.key, {})
    saved = {k: rec[k] for k in _STOP_FIELDS if k in rec}
    rec.update({"stopping_at": _pkg.ts(), "exit_confirmed": False, "stop_reason": "asked"})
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
    if (rec.get("bg_until") or 0) > _pkg.ts():
        self.log(f"stop {s.display} skipped: held for its background work")
        return True
    tasks = background_tasks(self.transcript(rec), rec.get("starting_at"))
    if not tasks:
        return False
    rec["bg_until"] = _pkg.ts() + BG_HOLD_S
    self.log(f"stop {s.display} skipped: background work is running ({tasks[0]}); left alone for "
             f"{BG_HOLD_S // 60} min")
    return True
