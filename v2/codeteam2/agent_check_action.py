"""What the missing-agent check does for one session's start."""
from collections.abc import Mapping, Sequence


def agent_check_action(rec: Mapping, missing: Sequence[str]) -> str | None:
    """None when this start is already checked (or there is no start); "ok" when no agent is missing; "resume"
    the first time agents are missing; "alert" when they are still missing after that one resume."""
    if rec.get("agents_checked") == rec.get("starting_at"):
        return None
    if not missing:
        return "ok"
    return "alert" if rec.get("agents_resumed") else "resume"
