from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.timefmt.stamp import Stamp, stamp

from .codex_seat import codex_seat
from .identity_refused import identity_refused
from .model_family import model_family
from .model_turn_at import model_turn_at
from .pending_request import pending_request
from .screen_for_seat import screen_for_seat
from .seat_turn import seat_turn

API_RETRY_S = 300
RESUME = ("codeteam: Claude Code was waiting out an API retry since {since} ({line}); the API answers again, so "
          "codeteam interrupted the wait. Continue the work in progress where it stopped.")


def api_retry(self, s: Session, st: dict, status: str) -> None:
    rec = st.setdefault(s.key, {})
    ep = rec.get("api_retry")
    if status == "absent":
        _end(self, s, rec, ep, "the session is absent")
        return
    text = self.screen(s)
    if text is None:
        return
    line = screen_for_seat(self, s).retry_line(text)
    now = self.clock.now()
    if line is None:
        if ep and ep["esc_at"] is not None:
            if status == "working":
                return
            self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key,
                           RESUME.format(since=stamp(ep["since"], Stamp.MINUTE), line=ep["line"]))
            self.log(f"{s.display}: API retry wait interrupted; resume line typed")
        _end(self, s, rec, ep, "the retry line is gone")
        return
    if ep is None:
        ep = rec["api_retry"] = {"since": now, "line": line, "family": model_family(_model(self, s, rec)),
                                 "esc_at": None, "next_try": now + API_RETRY_S, "noted": False}
        self.log(f"{s.display}: in Claude Code's API retry wait: {line}")
    ep["line"] = rec["api_error"] = line
    if now - ep["since"] < API_RETRY_S:
        return
    turned = (model_turn_at(self.files, ep["family"], self.ports.model_turns()) or 0) > ep["since"]
    done = _esc(self, s, rec, ep, text, now) if turned and now >= ep["next_try"] else None
    if not ep["noted"]:
        ep["noted"] = True
        _note(self, s, ep, done)


def _model(self, s: Session, rec: dict) -> str | None:
    if codex_seat(self, s.key):
        turn = seat_turn(self, s, rec)
        return turn.model if turn else None
    path = self.transcript(rec)
    pending = pending_request(self.files, path) if path else None
    return pending[1] if pending else None


def _note(self, s: Session, ep: dict, done: str | None) -> None:
    """The episode's one NOTE to the orchestrator (§2.7): what codeteam did, or what it waits for."""
    if s.key == "orc":
        return
    what = {"esc": "codeteam interrupted the wait",
            "refused": "the identity check refused codeteam's Esc, so it stays in the wait"}.get(
        done, f"codeteam waits for a seat of the {ep['family']} family to finish a turn before it interrupts the wait")
    msg = f"{s.display} has been in Claude Code's API retry wait since {stamp(ep['since'], Stamp.MINUTE)} ({ep['line']}); {what}."
    self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", msg, ride=True)
    self.log(f"{s.display}: API retry: NOTE to the orchestrator: {msg}")


def _esc(self, s: Session, rec: dict, ep: dict, text: str, now: float) -> str:
    ep["next_try"] = now + API_RETRY_S
    if identity_refused(self, s, rec, what="api retry"):
        self.log(f"{s.display}: API retry: the identity check refused the Esc; left in the wait")
        return "refused"
    screen = screen_for_seat(self, s)
    insert = screen.insert_mode(text)
    self.herdr.agent_send_keys(s.agent, "esc")
    after = self.screen(s)
    second = insert and after is not None and screen.retry_line(after) is not None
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
