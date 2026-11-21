"""The epoch of a transcript's last typed prompt."""
from .last_epoch import _last_epoch


def _typed(r):
    """True when a user record shows that a prompt typed into the pane ran: its text, a slash command (/compact
    is recorded as `<command-name>/compact</command-name>` and its output only once the compaction ends), or a
    local command's output. A tool result, a task notification, a skill's expansion (isMeta) and a compaction
    summary are not typed prompts."""
    if r.get("type") != "user" or r.get("isMeta") or r.get("isCompactSummary"):
        return False
    c = (r.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return False
        c = " ".join(b.get("text", "") for b in c if isinstance(b, dict))
    return isinstance(c, str) and bool(c.strip()) and not c.lstrip().startswith("<task-notification>")


def last_typed(path, tail=400_000):
    """The epoch of the transcript's last typed prompt (_typed), or None. Between turns it is the only sign that
    a runtime command ran: /compact and the resume line are not [codeteam] prompts, nothing is queued when the
    session's own turn has ended, and a background lead keeps herdr's status and state_change_seq still
    (Orc-Moot #3981: Coord-CorpusKit compacted twice and its mail was held; DECISIONS 351)."""
    return _last_epoch(path, _typed, tail)
