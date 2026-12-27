"""Read complete prompt records from a helper transcript."""
import json

from dan.model.files import FilePath
from dan.ports.files import Files
from dan.transcripts.record_text import record_text


def helper_prompts(files: Files, path: FilePath, offset: int, limit: int,
                   rest: bytes = b"") -> tuple[int, bytes, list[str]] | None:
    """Return the next byte offset, unfinished line and complete prompts, or None on read failure."""
    try:
        data = files.read_bytes(path, offset=offset, limit=limit)
    except OSError:
        return None
    lines = (rest + data).split(b"\n")
    rest = lines.pop()
    texts = []
    for line in lines:
        if b'"user"' not in line and b'queued_command' not in line:
            continue
        try:
            record = json.loads(line.decode(errors="ignore"))
        except ValueError:
            continue
        if isinstance(record, dict) and (text := _prompt(record)):
            texts.append(text)
    return offset + len(data), rest, texts


def _prompt(r: dict) -> str:
    """A record's prompt text: a `user` record's text, a `queued_command` attachment's prompt, else ""."""
    if r.get("type") == "user":
        return record_text(r)
    attachment = r.get("attachment")
    if r.get("type") != "attachment" or not isinstance(attachment, dict) or attachment.get("type") != "queued_command":
        return ""
    prompt = attachment.get("prompt")
    return prompt if isinstance(prompt, str) else ""
