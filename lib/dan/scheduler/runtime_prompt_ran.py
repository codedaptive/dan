"""Runtime.prompt_ran: awaiting_turn cleared once the transcript shows a prompt was taken in."""
from .last_enqueue import last_enqueue
from .last_typed import last_typed
from .transcript_state import transcript_state


def prompt_ran(self, rec, p=None):
    """Clear awaiting_turn when the transcript shows a prompt was taken in since the delivery: the last
    [codeteam] prompt, last enqueue or last typed prompt (last_typed: a runtime command such as /compact, /mcp
    or the resume line, or anything else typed into the pane) with a nonzero epoch at least delivered_at minus
    two seconds. tick reads it for a session herdr shows ready too: a slash command starts no turn, so herdr's
    status and state_change_seq stay as they were and the transcript is the only sign it ran (Orc-Moot #4385:
    /mcp reconnect was typed three times into each idle session and held its mail)."""
    p = p or self.transcript(rec)
    if not p or not rec.get("awaiting_turn"):
        return
    since = (rec.get("delivered_at") or 0) - 2
    last_prompt = transcript_state(self.files, p)[1]
    if last_prompt and last_prompt >= since:
        rec["awaiting_turn"] = False         # a recent [codeteam] prompt appears in the transcript
    if rec.get("awaiting_turn"):
        enq = last_enqueue(self.files, p)
        if enq and enq >= since:
            rec["awaiting_turn"] = False     # a recent enqueue indicates a prompt joined Claude Code's queue
    if rec.get("awaiting_turn"):
        typed = last_typed(self.files, p)
        if typed and typed >= since:
            rec["awaiting_turn"] = False     # a runtime command ran: /compact once its compaction has ended
