"""Runtime.prompt_ran: awaiting_turn cleared once the transcript shows a prompt was taken in."""
from .last_enqueue import last_enqueue
from .last_typed import last_typed
from .transcript_state import transcript_state
from .turn_source import TurnSource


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
    if isinstance(p, TurnSource) and TurnSource.tracked_refresh(rec):
        rec["awaiting_turn"] = not p.between_turns(self.files)
        return
    since = (rec.get("delivered_at") or 0) - 2
    last_prompt = transcript_state(self.files, p)[1]
    if last_prompt and last_prompt >= since:
        rec["awaiting_turn"] = False
    elif not isinstance(p, TurnSource):
        rec["awaiting_turn"] = not any(at and at >= since for at in _other_prompts(self.files, p))


def _other_prompts(files, path):
    yield last_enqueue(files, path)
    yield last_typed(files, path)
