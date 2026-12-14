"""Runtime.between_turns: whether a session's transcript says its own turn has ended."""
from .transcript_state import transcript_state


def between_turns(self, k, rec, now):
    """True when the transcript's last relevant record says the session's own turn has ended.
    Records with no verdict from dan.transcripts.state.record_state are skipped, including compaction summaries.
    A background agent can keep herdr at working after the session's turn has ended, so transcript state can
    permit delivery.
    When awaiting_turn, prompt_ran clears the flag if the transcript shows a prompt was taken in since the
    delivery (the delivered one, or another typed into the pane).
    The return value depends only on transcript state. plan applies the awaiting_turn hold to deliveries.
    """
    p = self.transcript(rec)
    if not p:
        return False
    state, _ = transcript_state(self.files, p)
    self.prompt_ran(rec, p)
    return state == "ended"
