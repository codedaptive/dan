"""Runtime.hung_helpers: a session's helper agents hung on an API request, and those its records show dead, named to
the session (SPEC-api-retry-wait-2026-12-02 §4.2-4.5)."""

from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.policy.read_budget import ReadBudget
from dan.timefmt.stamp import Stamp, stamp

from ._dead_helpers import _dead_helpers
from .model_turn_at import model_turn_at
from .waiting_helpers import waiting_helpers

DEAD_CHECK_S = 60


def hung_helpers(self, s: Session, st: dict, status: str) -> None:
    """Each helper of the session's current start whose transcript ends on an api-request more than 15 minutes old
    (waiting_helpers, which reads only the transcripts changed since its last pass) is recorded in
    rec["helpers"][id] with when the loop first found it waiting. Once a seat of its family has finished a turn after
    that, it is hung: every helper found hung in one tick goes in ONE NOTE to the session, which stops its own helper
    that is hung or holds a hung one and starts it again (the parent knows what it was doing, §7.5). A helper
    is named once; deferred helpers keep their wait clocks. A separate NOTE names dead helpers once a minute;
    a helper whose stop record stays unreadable for 30 minutes is named once marked unknown-stop, and an
    unfinished pass retries on the next tick."""
    rec = st.setdefault(s.key, {})
    path = self.transcript(rec)
    if not path:
        return
    now = self.clock.now()
    deferred = set()
    waiting = waiting_helpers(self.files, path, rec.get("starting_at"), now, reads=self.transcript_reads,
                              deferred=deferred)
    seen = rec.setdefault("helpers", {})
    _drop_waits(seen, deferred | {h["id"] for h in waiting})
    hung = []
    for h in waiting:
        entry = seen.setdefault(h["id"], {})
        entry.setdefault("found", now)
        if not entry.get("named") and (model_turn_at(self.files, h["family"], self.ports.model_turns()) or 0) > entry["found"]:
            entry["named"] = True
            hung.append(h)
    checked = rec.setdefault("helpers_checked_at", now)
    if now - checked >= DEAD_CHECK_S:
        before = ReadBudget.deferred(self.transcript_reads)
        dead = _dead_helpers(self.files, rec, path, now=now, reads=self.transcript_reads)
        if ReadBudget.deferred(self.transcript_reads) == before:
            rec["helpers_checked_at"] = now
        _note_dead(self, s, dead)
    if not hung:
        return
    msg = ("codeteam: these helper agents of yours have waited on an API request for over 15 minutes while the API "
           f"answers again, so they look hung: {'; '.join(_named(h) for h in hung)}. Stop each of your own helpers "
           "that is hung or holds a hung one, and start it again.")
    self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key, msg)
    self.log(f"{s.display}: NOTE naming hung helper(s) {', '.join(h['id'] for h in hung)}")


def _drop_waits(seen: dict, ids: set[str]) -> None:
    for i, e in list(seen.items()):
        if not e.get("named") and i not in ids:
            e.pop("found", None)
            if not e:
                del seen[i]


def _named(h: dict) -> str:
    """One helper in the NOTE: its id, description and since when, and for a nested one the session's own helper it
    runs under (§4.3)."""
    text = f"{h['id']} ({h['description']}), waiting since {stamp(h['since'], Stamp.MINUTE)}"
    return text if h["top"] == h["id"] else f"{text}, under your helper {h['top']} ({h['top_description']})"


def _note_dead(self, s: Session, dead: list[dict]) -> None:
    """ONE NOTE to the session naming every helper found dead in this pass, and the log line (§4.5)."""
    if not dead:
        return
    msg = ("codeteam: these helper agents of yours ended without handing back, as their records show: "
           f"{'; '.join(_named_dead(h) for h in dead)}. Start a new helper for each one's work in the same folder, "
           "from what that folder holds; where one ran under one of your own helpers, stop that helper and start it "
           "again.")
    self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key, msg)
    self.log(f"{s.display}: NOTE naming dead helper(s) {', '.join(h['id'] for h in dead)}")


def _named_dead(h: dict) -> str:
    """One dead helper in the NOTE: id, description, folder, its last entry's time and what it was, and for a nested
    one the session's own helper it runs under."""
    at = "?" if h["last_at"] is None else stamp(h["last_at"], Stamp.MINUTE)
    text = f"{h['id']} ({h['description']}), records in {h['folder']}, last entry at {at} ({h['last_what']})"
    if h["top"] != h["id"]:
        text += f", under your helper {h['top']} ({h['top_description']})"
    if h.get("unknown_stop"):
        text += ", unknown-stop: its stop record could not be read for 30 minutes, so it may have been stopped"
    return text
