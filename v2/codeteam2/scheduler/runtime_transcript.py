"""Runtime.transcript: a session's transcript, and what it says about its turn and its last prompt."""
import os

from .last_enqueue import last_enqueue
from .last_typed import last_typed
from .transcript_state import transcript_state


def transcript(self, rec):
    """The session's Claude Code transcript (~/.claude/projects/<dir>/<sid>.jsonl; a resume appends to it)."""
    sid = rec.get("sid")
    if not sid:
        return None
    p = rec.get("transcript")
    if p and os.path.basename(p) == f"{sid}.jsonl" and os.path.exists(p):
        return p
    import glob
    hits = sorted(glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl")), key=os.path.getmtime)
    if hits:
        rec["transcript"] = hits[-1]
        return hits[-1]
    return None


def between_turns(self, k, rec, now):
    """True when the transcript's last relevant record says the session's own turn has ended.
    Records with no _record_state verdict are skipped, including compaction summaries. A background agent
    can keep herdr at working after the session's turn has ended, so transcript state can permit delivery.
    When awaiting_turn, prompt_ran clears the flag if the transcript shows a prompt was taken in since the
    delivery (the delivered one, or another typed into the pane).
    The return value depends only on transcript state. plan applies the awaiting_turn hold to deliveries.
    """
    p = self.transcript(rec)
    if not p:
        return False
    state, _ = transcript_state(p)
    self.prompt_ran(rec, p)
    return state == "ended"


def prompt_ran(self, rec, p=None):
    """Clear awaiting_turn when the transcript shows a prompt was taken in since the delivery: the last
    [codeteam] prompt, last enqueue or last typed prompt (last_typed: a runtime command such as /compact, /mcp
    or the resume line, or anything else typed into the pane) with a nonzero epoch at least delivered_at minus
    two seconds. tick reads it for a session herdr shows ready too: a slash command starts no turn, so herdr's
    status and state_change_seq stay as they were and the transcript is the only sign it ran (Orc-Moot #4385:
    /mcp reconnect was typed three times into each idle session and held its mail; DECISIONS 493)."""
    p = p or self.transcript(rec)
    if not p or not rec.get("awaiting_turn"):
        return
    since = (rec.get("delivered_at") or 0) - 2
    last_prompt = transcript_state(p)[1]
    if last_prompt and last_prompt >= since:
        rec["awaiting_turn"] = False         # a recent [codeteam] prompt appears in the transcript
    if rec.get("awaiting_turn"):
        enq = last_enqueue(p)
        if enq and enq >= since:
            rec["awaiting_turn"] = False     # a recent enqueue indicates a prompt joined Claude Code's queue
    if rec.get("awaiting_turn"):
        typed = last_typed(p)
        if typed and typed >= since:
            rec["awaiting_turn"] = False     # a runtime command ran: /compact once its compaction has ended
