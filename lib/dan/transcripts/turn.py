"""Main-thread lines and replies for Stop hooks."""
import json


def turn_lines(lines):
    """Transcript lines since the last prompt the session was given."""
    start = 0
    for i, line in enumerate(lines):
        if '"user"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        c = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and not d.get("isSidechain") and (
                isinstance(c, str) or (isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "text" for x in c))):
            start = i
    return lines[start:]


def last_reply(lines):
    """The text of the last main-thread assistant record with text among the turn's lines; "" when none."""
    for line in reversed(lines):
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if x.get("type") == "assistant" and not x.get("isSidechain"):
            content = (x.get("message") or {}).get("content", [])
            parts = [c.get("text", "") for c in content if isinstance(c, dict)] if isinstance(content, list) else [str(content)]
            text = " ".join(parts)
            if text.strip():
                return text
    return ""
