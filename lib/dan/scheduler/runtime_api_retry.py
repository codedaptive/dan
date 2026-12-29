"""Runtime.api_retry: a session held in Claude Code's API retry wait, and the interrupt that ends the wait once the
API answers again (SPEC-api-retry-wait-2026-12-02 §1-§2)."""

from dan.manifest.seats import seat_name
from dan.model.errors import TerminalError
from dan.model.team import Session
from dan.timefmt.stamp import Stamp, stamp

from .model_family import model_family
from .model_turn_at import model_turn_at
from .pending_request import pending_request
from .recorded_address import recorded_address
from .turn_source import TurnSource

API_RETRY_S = 300
RESUME = ("codeteam: Claude Code was waiting out an API retry since {since} ({line}); the API answers again, so "
          "codeteam interrupted the wait. Continue the work in progress where it stopped.")


def api_retry(self, s: Session, st: dict, status: str) -> None:
    """One look at a session in the wait (tick calls it for a session with an open episode, or one shown working whose
    transcript ends on an unanswered api-request). The episode, rec["api_retry"], opens at the first read that shows
    the retry line and follows its countdown; rec["api_error"] holds the line meanwhile, as the status note. Once the
    line has stood API_RETRY_S and a seat of the same family has finished a turn after the episode began (the
    machine-wide record), the interrupt goes (_esc), then again each API_RETRY_S while the line stands. The
    orchestrator gets one NOTE per episode at API_RETRY_S, none when the session is the orchestrator. Before an
    interrupt, a read with the line gone ends the episode, with nothing typed (§1.3). After one, only the session's
    idle or error status confirms it (§2.3): that types the resume line and ends the episode, and any other status
    keeps the episode open with nothing typed. The session absent, or its run ended, ends it too, with nothing typed.
    Every sighting, interrupt, line and NOTE is logged (§5)."""
    rec = st.setdefault(s.key, {})
    if TurnSource.disabled(self, s, rec):
        return
    ep = rec.get("api_retry")
    if status == "absent":
        _end(self, s, rec, ep, "the session is absent")
        return
    address = recorded_address(rec)
    if address is None:
        _end(self, s, rec, ep, "the run has ended")
        return
    interrupted = ep is not None and ep["esc_at"] is not None
    if interrupted and status in ("idle", "error"):
        self.store.add("general", "codeteam", "NOTE", s.display, s.key,
                       RESUME.format(since=stamp(ep["since"], Stamp.MINUTE), line=ep["line"]))
        self.log(f"{s.display}: API retry wait interrupted; resume line typed")
        _end(self, s, rec, ep, "the session is idle after the interrupt")
        return
    text = _read(self, s, address)
    if text is None:
        return
    line = self.ports.screen.retry_line(text)
    now = self.clock.now()
    if line is None:
        if not interrupted:
            _end(self, s, rec, ep, "the retry line is gone")
        return
    if ep is None:
        path = self.transcript(rec)
        pending = pending_request(self.files, path) if path else None
        ep = rec["api_retry"] = {"since": now, "line": line, "family": model_family(pending[1] if pending else None),
                                 "esc_at": None, "next_try": now + API_RETRY_S, "noted": False}
        self.log(f"{s.display}: in Claude Code's API retry wait: {line}")
    ep["line"] = rec["api_error"] = line
    if now - ep["since"] < API_RETRY_S:
        return
    turned = (model_turn_at(self.files, ep["family"], self.ports.model_turns()) or 0) > ep["since"]
    done = _esc(self, s, address, ep, now) if turned and now >= ep["next_try"] else None
    if not ep["noted"]:
        ep["noted"] = True
        _note(self, s, ep, done)


def _read(self, s: Session, address: str) -> str | None:
    """The session's screen, or None when its terminal cannot be read."""
    try:
        return self.terminals.read(address)
    except TerminalError as e:
        self.log(f"{s.display}: API retry: its screen could not be read: {e}")
        return None


def _note(self, s: Session, ep: dict, done: str | None) -> None:
    """The episode's one NOTE to the orchestrator (§2.7): what codeteam did, or what it waits for."""
    if s.key == "orc":
        return
    what = {"esc": "codeteam interrupted the wait",
            "failed": "codeteam's interrupt failed, so it stays in the wait"}.get(
        done, f"codeteam waits for a seat of the {ep['family']} family to finish a turn before it interrupts the wait")
    msg = f"{s.display} has been in Claude Code's API retry wait since {stamp(ep['since'], Stamp.MINUTE)} ({ep['line']}); {what}."
    self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", msg, ride=True)
    self.log(f"{s.display}: API retry: NOTE to the orchestrator: {msg}")


def _esc(self, s: Session, address: str, ep: dict, now: float) -> str:
    """The interrupt, sent once to the session's recorded address. Returns "esc" when it went and "failed" when the
    terminal did not take it."""
    ep["next_try"] = now + API_RETRY_S
    try:
        self.terminals.interrupt(address)
    except TerminalError as e:
        self.log(f"{s.display}: API retry: the interrupt failed: {e}")
        return "failed"
    ep["esc_at"] = now
    self.log(f"{s.display}: API retry: sent the interrupt to end the wait (Esc)")
    return "esc"


def _end(self, s: Session, rec: dict, ep: dict | None, why: str) -> None:
    if ep is None:
        return
    rec["api_retry"] = None
    if rec.get("api_error") == ep["line"]:
        rec["api_error"] = None
    self.log(f"{s.display}: API retry episode over: {why}")
