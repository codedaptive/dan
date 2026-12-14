"""Text, identity and headers of typed and pasted prompts."""
import re
from collections.abc import Mapping

PASTED_OPEN = re.compile(r"<pasted_content\b[^>]*>\s*")


def message_text(r):
    c = (r.get("message") or {}).get("content")
    return c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict)) \
        if isinstance(c, list) else ""


def _unwrapped(text):
    text = text.lstrip()
    pasted = PASTED_OPEN.match(text)
    return text[pasted.end():] if pasted else text


def record_prompt(r):
    """Original text of a bare or pasted codeteam user prompt, otherwise None."""
    if r.get("type") == "user":
        text = message_text(r)
        if _unwrapped(text).startswith("[codeteam]"):
            return text
    return None


def typed(r):
    """True when a user record shows that a prompt typed into the pane ran: its text, a slash command (/compact
    is recorded as `<command-name>/compact</command-name>` and its output only once the compaction ends), or a
    local command's output. A tool result, a task notification, a skill's expansion (isMeta) and a compaction
    summary are not typed prompts."""
    if r.get("type") != "user" or r.get("isMeta") or r.get("isCompactSummary"):
        return False
    c = (r.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
        return False
    text = message_text(r).lstrip()
    return bool(text) and not text.startswith("<task-notification>")


def prompt_header(m: Mapping[str, object]) -> str:
    """Format the header shared by outgoing bundles and held-message matching."""
    return f"#{m['id']} {m['kind']} from {m['sender']} to {m['recipient']}:"


def prompt_names(text: str, m: Mapping[str, object]) -> bool:
    """Match the exact message header at a line start, optionally after `[codeteam] `, in bare or pasted text.
    Mid-line citations do not match; a body line copying the header does."""
    return re.search(r"^(?:\[codeteam\] )?" + re.escape(prompt_header(m)), _unwrapped(text), re.MULTILINE) is not None
