"""_first_prompt: the text of a transcript's first prompt, read from the file's start."""
import json

from ._record_text import _text
from dan.timefmt.epoch import epoch


def _first_prompt(path, since=None) -> str:
    """The text of the first `user` record that carries text (a prompt, not a tool result) written at or after
    `since` (None: the first of all); "" when there is none or the file cannot be read."""
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if '"user"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(r, dict) or r.get("type") != "user":
                    continue
                text = _text(r)
                if text and (since is None or (epoch(r.get("timestamp")) or 0) >= since):
                    return text
    except OSError:
        pass
    return ""
