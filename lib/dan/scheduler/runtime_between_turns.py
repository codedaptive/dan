"""Runtime.between_turns: whether a session's transcript says its own turn has ended."""
from dan.timefmt.epoch import epoch
from dan.transcripts.read_tail import read_tail
from dan.transcripts.state import record_state
from dan.transcripts.tail import decoded

from .last_mids import last_mids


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
    # Every working seat is checked, even without mail. Stop at the first verdict instead of
    # scanning the whole tail for a prompt that only an awaiting seat needs.
    lines = read_tail(self.files, p, 400_000) or []
    state, stamp = next(((verdict, r.get("timestamp")) for r in decoded(reversed(lines))
                         if (verdict := record_state(r))), (None, None))
    ended = state == "ended"
    if rec.get("refresh_mids") and any(mid in rec["refresh_mids"] for mid in last_mids(rec)):
        if ended and (epoch(stamp) or 0) > rec["delivered_at"]:
            rec["awaiting_turn"] = False
            return True
        if rec.get("compacting"):
            # A sequence change can precede /compact's output while the old turn end is still visible.
            return False
    self.prompt_ran(rec, p)
    return ended
