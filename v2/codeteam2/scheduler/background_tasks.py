"""The background tasks still running in a Claude Code transcript."""
import json
import re
from datetime import datetime

_TASK_ID = re.compile(r"<tool-use-id>(.*?)</tool-use-id>")


def background_tasks(path, since) -> list[str]:
    """The descriptions of the background tasks (a Bash or Agent tool_use with run_in_background) started after
    `since` (epoch seconds; None counts every task) and not yet ended by a user record's <task-notification>
    naming its tool-use id. A missing or unreadable transcript has none."""
    if not path:
        return []
    running = {}
    try:
        with open(path, "rb") as f:
            for raw in f:
                # Transcripts reach 300 MB: only the lines that can start or end a task are decoded.
                if b"run_in_background" in raw or b"task-notification" in raw:
                    _apply(raw, since, running)
    except OSError:
        return []
    return list(running.values())


def _apply(raw, since, running):
    try:
        rec = json.loads(raw)
        if rec.get("type") == "assistant" and _after(rec.get("timestamp"), since):
            running.update(_started(rec))
        elif rec.get("type") == "user":
            for tid in _ended(rec):
                running.pop(tid, None)
    except ValueError:
        pass                    # the line Claude Code is still writing, or a timestamp it cannot read


def _after(stamp, since):
    return since is None or (stamp is not None and datetime.fromisoformat(stamp).timestamp() > since)


def _started(rec):
    for block in _blocks(rec):
        inp = block.get("input") or {}
        if block.get("type") == "tool_use" and inp.get("run_in_background") is True:
            yield block.get("id"), inp.get("description") or (inp.get("command") or inp.get("prompt") or "")[:60]


def _ended(rec):
    content = rec.get("message", {}).get("content")
    texts = [content] if isinstance(content, str) else [b.get("text", "") for b in _blocks(rec)
                                                         if b.get("type") == "text"]
    return [tid for text in texts if "<task-notification>" in text for tid in _TASK_ID.findall(text)]


def _blocks(rec):
    content = rec.get("message", {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
