"""_prompts_name: whether any prompt of a helper's transcript names one of a set of strings at a name boundary,
for lead_state."""
import json
import re

from ._record_text import _text


def _prompts_name(path, names) -> bool:
    """Whether a prompt in the transcript at `path` names one of `names`: the text of a `user` record (the first
    prompt or a later one) or the prompt of a `queued_command` attachment (a SendMessage that resumes the helper).
    A name counts only at a name boundary: no character of [A-Za-z0-9._-] before it, and after it end of text, a
    character outside [A-Za-z0-9._-], or a `.` followed by end of text or a character outside [A-Za-z0-9._-]. So
    ".../x-2" and ".../x.y" do not name ".../x", while ".../x." ending a sentence and ".../x/notes.md" (a `/` is a
    boundary) do. A line that contains none of the names is not parsed. False when the file cannot be read."""
    named = re.compile(
        r"(?<![A-Za-z0-9._-])(?:" + "|".join(map(re.escape, names)) + r")(?![A-Za-z0-9_-])(?!\.[A-Za-z0-9._-])")
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not any(name in line for name in names):
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and named.search(_prompt(r)):
                    return True
    except OSError:
        pass
    return False


def _prompt(r: dict) -> str:
    """A record's prompt text: a `user` record's text, a `queued_command` attachment's prompt, else ""."""
    if r.get("type") == "user":
        return _text(r)
    attachment = r.get("attachment")
    if r.get("type") != "attachment" or not isinstance(attachment, dict) or attachment.get("type") != "queued_command":
        return ""
    prompt = attachment.get("prompt")
    return prompt if isinstance(prompt, str) else ""
