"""Runtime.between_turns: whether a session's transcript says its own turn has ended."""
from dan.timefmt.epoch import epoch
from dan.transcripts.state import record_state
from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def between_turns(self, k, rec, now):
    """True when the transcript's last relevant record says the session's own turn has ended.
    Records with no verdict from dan.transcripts.state.record_state are skipped, including compaction summaries.
    A background agent can keep herdr at working after the session's turn has ended, so transcript state can
    permit delivery.
    When awaiting_turn, prompt_ran clears the flag if the transcript shows a prompt was taken in since the
    delivery (the delivered one, or another typed into the pane).
    During a tracked compaction the ending must be newer than the delivery.
    """
    p = self.transcript(rec)
    if not p:
        return False
    if isinstance(p, TurnSource):
        self.prompt_ran(rec, p)
        return p.between_turns(self.files)
    ended, stamp = _claude_verdict(TurnSource.lines(self.files, p) or [])
    if TurnSource.tracked_refresh(rec):
        if ended and (epoch(stamp) or 0) > rec["delivered_at"]:
            rec["awaiting_turn"] = False
            return True
        if rec.get("compacting"):
            return False
    self.prompt_ran(rec, p)
    return ended


def _claude_verdict(lines):
    for record in decoded(reversed(lines)):
        if verdict := record_state(record):
            return verdict == "ended", record.get("timestamp")
    return False, None
