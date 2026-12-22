"""The background tasks still running in a Claude Code transcript."""
import json
import re
from datetime import datetime

from dan.transcripts.record_text import blocks

_TASK_ID = re.compile(rb"<tool-use-id>(.*?)</tool-use-id>")


def background_tasks(files, path, since) -> list[str]:
    """The descriptions of the background tasks started after `since` (epoch seconds; None counts every task)
    and not yet ended. A task starts with a tool_use with run_in_background true, or with a tool_result whose
    record's toolUseResult holds a backgroundTaskId (a foreground call Claude Code moved to the background at
    its timeout). It ends at a later record that is not the assistant's and either carries a
    <task-notification> naming its tool-use id or holds its tool_result with is_error true. A missing or
    unreadable transcript has none."""
    if not path:
        return []
    running = {}
    try:
        for raw in files.binary_lines(path):
            if (b"run_in_background" in raw or b"backgroundTaskId" in raw or b"task-notification" in raw
                    or b"is_error" in raw):
                _apply(raw, since, running)
    except OSError:
        return []
    return list(running.values())


def _apply(raw, since, running):
    try:
        rec = json.loads(raw)
        if rec.get("type") != "assistant":
            if b"<task-notification>" in raw:
                for tid in _TASK_ID.findall(raw):
                    running.pop(tid.decode(), None)
            moved = rec.get("toolUseResult")
            task = moved.get("backgroundTaskId") if isinstance(moved, dict) else None
            for block in blocks(rec, "tool_result"):
                if block.get("is_error") is True:
                    running.pop(block.get("tool_use_id"), None)
                elif task and _after(rec.get("timestamp"), since):
                    running.setdefault(block.get("tool_use_id"), f"shell {task}")
        elif _after(rec.get("timestamp"), since):
            running.update(_started(rec))
    except ValueError:
        pass


def _after(stamp, since):
    return since is None or (stamp is not None and datetime.fromisoformat(stamp).timestamp() > since)


def _started(rec):
    for block in blocks(rec, "tool_use"):
        inp = block.get("input") or {}
        if inp.get("run_in_background") is True:
            yield block.get("id"), inp.get("description") or (inp.get("command") or inp.get("prompt") or "")[:60]
