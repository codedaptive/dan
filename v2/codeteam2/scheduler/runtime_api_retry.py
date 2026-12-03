"""Runtime.api_retry: a session held in Claude Code's API retry wait, and the Esc that ends the wait once the API
answers again (SPEC-api-retry-wait-2026-12-02 §1-§2)."""
import time

# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..screen.insert_mode import insert_mode
from ..screen.retry_line import retry_line
from ..team import Session
from .identity_refused import identity_refused
from .model_family import model_family
from .model_turn_at import model_turn_at
from .pending_request import pending_request

# §2.1 and §2.3: the line must stand 5 minutes before the Esc, and an Esc that is not confirmed is tried again after
# another 5 minutes.
API_RETRY_S = 300
RESUME = ("codeteam: Claude Code was waiting out an API retry since {since} ({line}); the API answers again, so "
          "codeteam interrupted the wait. Continue the work in progress where it stopped.")


def _hhmm(t: float) -> str:
    return time.strftime("%H:%M", time.localtime(t))


def api_retry(self, s: Session, st: dict, status: str) -> None:
    """One look at a session in the wait (tick calls it for a session with an open episode, or one herdr shows working
    whose transcript ends on an unanswered api-request). The episode, rec["api_retry"], opens at the first read that
    shows the retry line and follows its countdown; rec["api_error"] holds the line meanwhile, as the status note.
    Once the line has stood API_RETRY_S and a seat of the same family has finished a turn after the episode began
    (the machine-wide record), the Esc goes (_esc), then again each API_RETRY_S while the line stands. The
    orchestrator gets one NOTE per episode at API_RETRY_S, none when the session is the orchestrator. Before an Esc,
    a read with the line gone ends the episode, with nothing typed (§1.3). After one, the interrupt is confirmed
    only by a read with the line gone while herdr no longer shows the session working (§2.3): that read types the
    resume line and ends the episode; a read with the line gone while it still shows working keeps the episode
    open and rec["api_error"] as they are, and types nothing. The session absent ends it too. Every sighting, key,
    line and NOTE is logged (§5)."""
    rec = st.setdefault(s.key, {})
    ep = rec.get("api_retry")
    if status == "absent":
        _end(self, s, rec, ep, "the session is absent")
        return
    text = self.screen(s)
    if text is None:
        return
    line = retry_line(text)
    now = _pkg.ts()
    if line is None:
        if ep and ep["esc_at"] is not None:
            if status == "working":
                return          # the interrupt is not confirmed yet: the episode stays open, nothing is typed
            self.store.add("general", "codeteam", "NOTE", s.display, s.key,
                           RESUME.format(since=_hhmm(ep["since"]), line=ep["line"]))
            self.log(f"{s.display}: API retry wait interrupted; resume line typed")
        _end(self, s, rec, ep, "the retry line is gone")
        return
    if ep is None:
        path = self.transcript(rec)
        pending = pending_request(path) if path else None
        ep = rec["api_retry"] = {"since": now, "line": line, "family": model_family(pending[1] if pending else None),
                                 "esc_at": None, "next_try": now + API_RETRY_S, "noted": False}
        self.log(f"{s.display}: in Claude Code's API retry wait: {line}")
    ep["line"] = rec["api_error"] = line
    if now - ep["since"] < API_RETRY_S:
        return
    turned = (model_turn_at(ep["family"]) or 0) > ep["since"]
    done = _esc(self, s, rec, ep, text, now) if turned and now >= ep["next_try"] else None
    if not ep["noted"]:
        ep["noted"] = True
        _note(self, s, ep, done)


def _note(self, s: Session, ep: dict, done: str | None) -> None:
    """The episode's one NOTE to the orchestrator (§2.7): what codeteam did, or what it waits for."""
    if s.key == "orc":
        return
    what = {"esc": "codeteam interrupted the wait",
            "refused": "the identity check refused codeteam's Esc, so it stays in the wait"}.get(
        done, f"codeteam waits for a seat of the {ep['family']} family to finish a turn before it interrupts the wait")
    msg = f"{s.display} has been in Claude Code's API retry wait since {_hhmm(ep['since'])} ({ep['line']}); {what}."
    self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc", msg, ride=True)
    self.log(f"{s.display}: API retry: NOTE to the orchestrator: {msg}")


def _esc(self, s: Session, rec: dict, ep: dict, text: str, now: float) -> str:
    """The Esc, after the identity check (§2.5; refused: no key, "refused"). In vim mode an Esc while the box shows
    `-- INSERT --` only leaves insert mode, so a second Esc goes only when the box showed it before the first and a
    read after it still shows the line: two Escs at an idle prompt open the rewind menu (§2.2)."""
    ep["next_try"] = now + API_RETRY_S
    if identity_refused(self, s, rec, what="api retry"):
        self.log(f"{s.display}: API retry: the identity check refused the Esc; left in the wait")
        return "refused"
    insert = insert_mode(text)
    self.herdr.agent_send_keys(s.agent, "esc")
    after = self.screen(s)
    second = insert and after is not None and retry_line(after) is not None
    if second:
        self.herdr.agent_send_keys(s.agent, "esc")
    ep["esc_at"] = now
    self.log(f"{s.display}: API retry: sent {'Esc twice (the box was in insert mode)' if second else 'Esc'} "
             "to end the wait")
    return "esc"


def _end(self, s: Session, rec: dict, ep: dict | None, why: str) -> None:
    if ep is None:
        return
    rec["api_retry"] = None
    if rec.get("api_error") == ep["line"]:
        rec["api_error"] = None
    self.log(f"{s.display}: API retry episode over: {why}")
