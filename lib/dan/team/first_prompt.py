"""first_prompt: the text of a transcript's first prompt, read from the file's start."""
import json

from dan.timefmt.epoch import epoch
from dan.transcripts.record_text import record_text


def first_prompt(files, path, since=None) -> str:
    """The text of the first `user` record that carries text (a prompt, not a tool result) written at or after
    `since` (None: the first of all); "" when there is none or the file cannot be read."""
    try:
        for line in files.lines(path, errors="ignore"):
            if '"user"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or r.get("type") != "user":
                continue
            text = record_text(r)
            if text and (since is None or (epoch(r.get("timestamp")) or 0) >= since):
                return text
    except OSError:
        pass
    return ""
