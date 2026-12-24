"""Runtime.api_stall: a session whose turn ended on an API error, resumed once the API answers again
(SPEC-api-retry-wait-2026-12-02 §3)."""

from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.timefmt.stamp import Stamp, stamp

from .finished_turn import finished_turn
from .model_turn_at import model_turn_at

RESUME = ("codeteam: your last turn ended on an API error at {since} ({line}); the API answers again. Continue the "
          "work in progress where it stopped.")


def api_stall(self, s: Session, st: dict, status: str) -> None:
    """One look at an open stall, rec["api_stall"] (opened by check_api_error). The session absent, or a turn it
    finished (its transcript's last answer from a model, §2.1) after the stall began, ends it, and the status note
    goes with it. Otherwise, once a seat of the same family has finished a turn after the stall began (the
    machine-wide record), the resume line is typed as mail, once per stall and with no Esc: there is nothing to
    interrupt (§3.5, §3.6)."""
    rec = st.setdefault(s.key, {})
    stall = rec["api_stall"]
    if status == "absent":
        _end(self, s, rec, stall, "the session is absent")
        return
    path = self.transcript(rec)
    turn = finished_turn(self.files, path) if path else None
    if turn and turn[0] is not None and turn[0] > stall["since"]:
        _end(self, s, rec, stall, "it finished a turn")
        return
    if stall["resumed"] or (model_turn_at(self.files, stall["family"], self.ports.model_turns()) or 0) <= stall["since"]:
        return
    stall["resumed"] = True
    self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key,
                   RESUME.format(since=stamp(stall["since"], Stamp.MINUTE), line=stall["line"]))
    self.log(f"{s.display}: a seat of the {stall['family']} family finished a turn since its API error; resume "
             "line typed")


def _end(self, s: Session, rec: dict, stall: dict, why: str) -> None:
    rec["api_stall"] = None
    if rec.get("api_error") == stall["line"]:
        rec["api_error"] = None
    self.log(f"{s.display}: API error stall over: {why}")
