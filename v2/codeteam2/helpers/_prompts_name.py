"""_prompts_name: whether any prompt of a helper's transcript names one of a set of strings, for lead_state."""
import json

from ._record_text import _text


def _prompts_name(path, names) -> bool:
    """Whether a prompt in the transcript at `path` contains one of `names`: the text of a `user` record (the first
    prompt or a later one) or the prompt of a `queued_command` attachment (a SendMessage that resumes the helper).
    A line that contains none of the names is not parsed. False when the file cannot be read."""
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not any(name in line for name in names):
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and any(name in _prompt(r) for name in names):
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
