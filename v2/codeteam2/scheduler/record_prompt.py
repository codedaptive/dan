"""A transcript record that is codeteam's own prompt."""
import datetime as dt

from .constants import PASTED_OPEN


def _codeteam_prompt(text):
    """True when a user record's text is codeteam's prompt: it starts with "[codeteam]", or Claude Code wrapped it
    as a long typed prompt, `<pasted_content id="189a"> [codeteam] ...` (2.1.307; DECISIONS 106). A task
    notification, and pasted content that is not a [codeteam] prompt, are not."""
    text = text.lstrip()
    m = PASTED_OPEN.match(text)
    return (text[m.end():] if m else text).startswith("[codeteam]")


def _record_prompt(r):
    """Return a [codeteam] user prompt's epoch and text, or None when it is not such a prompt.
    An invalid or missing timestamp gives epoch 0. Text blocks are joined with spaces. _codeteam_prompt
    recognizes bare and pasted prompts so their text can identify held mail."""
    if r.get("type") != "user":
        return None
    c = (r.get("message") or {}).get("content")
    text = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict)) \
        if isinstance(c, list) else ""
    if not _codeteam_prompt(text):
        return None
    try:
        prompt = dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        prompt = 0.0
    return prompt, text
