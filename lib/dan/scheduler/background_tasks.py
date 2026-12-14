"""The background tasks still running in a Claude Code transcript."""
import json
import re
from datetime import datetime

from dan.transcripts.record_text import blocks

_TASK_ID = re.compile(rb"<tool-use-id>(.*?)</tool-use-id>")


def background_tasks(files, path, since) -> list[str]:
    """The descriptions of the background tasks (a tool_use with run_in_background true, in practice Bash or
    Agent) started after `since` (epoch seconds; None counts every task) and not yet ended by a later record that
    is not the assistant's and either carries a <task-notification> naming its tool-use id (a user message, a
    queue-operation or an attachment record) or holds its tool_result with is_error true (a call refused at once,
    which never gets a notification). A missing or unreadable transcript has none."""
    if not path:
        return []
    running = {}
    try:
        for raw in files.binary_lines(path):
            # Transcripts reach 300 MB: only the lines that can start or end a task are decoded.
            if b"run_in_background" in raw or b"task-notification" in raw or b"is_error" in raw:
                _apply(raw, since, running)
    except OSError:
        return []
    return list(running.values())


def _apply(raw, since, running):
    try:
        rec = json.loads(raw)
        if rec.get("type") != "assistant":
            # The notification sits in a different field for each record type, so the line itself is searched.
            if b"<task-notification>" in raw:
                for tid in _TASK_ID.findall(raw):
                    running.pop(tid.decode(), None)
            for block in blocks(rec, "tool_result"):
                if block.get("is_error") is True:
                    running.pop(block.get("tool_use_id"), None)
        elif _after(rec.get("timestamp"), since):
            running.update(_started(rec))
    except ValueError:
        pass                    # the line Claude Code is still writing, or a timestamp it cannot read


def _after(stamp, since):
    return since is None or (stamp is not None and datetime.fromisoformat(stamp).timestamp() > since)


def _started(rec):
    for block in blocks(rec, "tool_use"):
        inp = block.get("input") or {}
        if inp.get("run_in_background") is True:
            yield block.get("id"), inp.get("description") or (inp.get("command") or inp.get("prompt") or "")[:60]
