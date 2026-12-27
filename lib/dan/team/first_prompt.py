"""first_prompt: the text of the first prompt in a transcript's last TAIL bytes."""
import json

from dan.team.helper_state import TAIL
from dan.timefmt.epoch import epoch
from dan.transcripts.record_text import record_text


def first_prompt(files, path, since=None) -> str:
    """The text of the first `user` record in the file's last TAIL bytes that carries text (a prompt, not a tool
    result) written at or after `since` (None: the first of them); "" when there is none or the file cannot be read.
    Records end at a newline only: a prompt may hold other Unicode line breaks."""
    try:
        data = files.read_bytes(path, offset=max(0, files.info(path).size - TAIL))
    except OSError:
        return ""
    for line in data.decode("utf-8", "ignore").split("\n"):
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
    return ""
