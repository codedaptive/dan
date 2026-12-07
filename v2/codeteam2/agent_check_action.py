"""What the missing-agent check does for one session's start."""
from collections.abc import Mapping, Sequence

# SPEC-agent-check §1.3 "How many": each resume is a new draw of the agent list, and at about one draw in two short,
# three resumes leave about one seat in eight unable to start a lead; each resume holds the machine's one turn.
LEAD_RESUMES = 3


def agent_check_action(rec: Mapping, missing: Sequence[str]) -> str | None:
    """None when this start is already checked (or there is no start); "ok" when no agent is missing; "resume"
    the first time agents are missing, and again after a resume while request-lead is missing and the start's
    chain has had fewer than LEAD_RESUMES resumes (agents_resumes; a resumed start without it has had one);
    "alert" when agents are still missing after the last resume."""
    if rec.get("agents_checked") == rec.get("starting_at"):
        return None
    if not missing:
        return "ok"
    if not rec.get("agents_resumed"):
        return "resume"
    return "resume" if "request-lead" in missing and (rec.get("agents_resumes") or 1) < LEAD_RESUMES else "alert"
