"""A transcript record's turn state."""
from dan.model.records import TranscriptRecord


LOCAL_COMMAND = ("<command-name>", "<local-command-stdout>", "<local-command-stderr>", "<local-command-caveat>")


def _local_command(r: TranscriptRecord):
    c = (r.get("message") or {}).get("content")
    text = c if isinstance(c, str) else ""
    return text.lstrip().startswith(LOCAL_COMMAND)


def record_state(r: TranscriptRecord):
    """A relevant system, user or assistant record's turn state; local commands also count as ended.
    A user record with isCompactSummary true returns None: a compaction summary is not a turn. A scan
    can therefore use an earlier relevant record, whether it indicates an ended or an in-progress turn.
    """
    t = r.get("type")
    if t == "user" and r.get("isCompactSummary") is True:
        return None
    if t == "system" and r.get("subtype") in ("turn_duration", "stop_hook_summary"):
        return "ended"
    if t == "user" and _local_command(r):
        return "ended"         # a slash command run by hand (/mcp): it starts no turn
    if t in ("user", "assistant"):
        return "in-turn"
    return None
