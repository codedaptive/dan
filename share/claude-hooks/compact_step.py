"""compact_step: which compaction step codeteam types next, read from a session's last reply.

After the 70% context prompt the session writes its Refocus report, the four headings of the refocus skill
(.claude/skills/refocus/SKILL.md: "### Learned — true", "### Learned — false", "### Completed", "### Pending").
Then codeteam types /prepare-for-compact (the handoff), and when the handoff ends "Run /compact now" it types
/compact. A /refocus the operator typed is the operator's round: no handoff is typed for it.
"""
import json

COMPACT = "Run /compact now"
HEADINGS = {"learned - true", "learned - false", "completed", "pending"}
TYPED_REFOCUS = "<command-name>/refocus</command-name>"


def _heading(line: str) -> str:
    """The line as a heading key: no leading '#'s, '**' or trailing ':', lower case, any dash a hyphen."""
    text = line.strip().lstrip("# ").rstrip(":").strip("*").rstrip(":")
    text = text.replace("—", "-").replace("–", "-")
    return " ".join(text.lower().split())


def _is_report(reply: str) -> bool:
    return HEADINGS <= {_heading(line) for line in reply.splitlines()}


def _last_typed_prompt(lines: list[str]) -> str:
    """The text of the last main-thread prompt typed into the session; "" when none."""
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and not d.get("isSidechain") and not d.get("isMeta") and isinstance(content, str):
            return content
    return ""


def compact_step(state: dict, reply: str, lines: list[str]) -> str | None:
    """"compact", "handoff" or None for a session whose state is `state`, last reply `reply`, transcript `lines`."""
    if not state.get("prompted") or state.get("compact_sent"):
        return None
    if COMPACT in reply:
        return "compact"
    if (_is_report(reply) and not state.get("handoff_sent")
            and TYPED_REFOCUS not in _last_typed_prompt(lines)):
        return "handoff"
    return None
