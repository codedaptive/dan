"""Track background launches, notifications, errors and confirmed stops in a transcript."""
import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from dan.transcripts.record_text import blocks, blocks_text

_TOOL_ID = re.compile(rb"<tool-use-id>(.*?)</tool-use-id>")
_TASK_ID = re.compile(rb"<task-id>([\w-]+)</task-id>")
_MOVED = re.compile(r"moved to the background \(ID: ([\w-]+)\)")
_LAUNCH = re.compile(r"(?:running in background with ID|agentId): ([\w-]+)")
_MARKERS = (b"run_in_background", b"backgroundTaskId", b"<task-notification>", b"is_error",
            b"TaskStop", b"KillShell", b"agentId", b"running in background with ID", b"moved to the background")


@dataclass
class _Ids:
    tasks: dict[str, str] = field(default_factory=dict)
    stops: dict[str, str] = field(default_factory=dict)


def background_tasks(files, path, since) -> list[str]:
    """Describe tasks started after `since` that have not failed, been notified or successfully stopped."""
    if not path:
        return []
    running = {}
    ids = _Ids()
    try:
        for raw in files.binary_lines(path):
            if (ids.stops and b"tool_result" in raw) or any(marker in raw for marker in _MARKERS):
                _apply(raw, since, running, ids)
    except OSError:
        return []
    return list(running.values())


def _apply(raw, since, running, ids):
    try:
        rec = json.loads(raw)
        if rec.get("type") == "assistant":
            _calls(rec, since, running, ids)
            return
        for block in blocks(rec, "tool_result"):
            _result(rec, block, since, running, ids)
        if b"<task-notification>" in raw:
            for tool in _TOOL_ID.findall(raw):
                running.pop(tool.decode(), None)
            _finish(running, ids, {task.decode() for task in _TASK_ID.findall(raw)})
    except ValueError:
        pass


def _after(stamp, since):
    return since is None or (stamp is not None and datetime.fromisoformat(stamp).timestamp() > since)


def _calls(rec, since, running, ids):
    for block in blocks(rec, "tool_use"):
        inp = block.get("input") or {}
        tool = block.get("id")
        if block.get("name") in ("TaskStop", "KillShell"):
            ids.stops[tool] = inp.get("task_id") or inp.get("shell_id")
        elif inp.get("run_in_background") is True and _after(rec.get("timestamp"), since):
            running[tool] = inp.get("description") or (inp.get("command") or inp.get("prompt") or "")[:60]


def _result(rec, block, since, running, ids):
    tool = block.get("tool_use_id")
    target = ids.stops.pop(tool, None)
    if block.get("is_error") is True:
        running.pop(tool, None)
    elif target:
        _finish(running, ids, {target})
    else:
        task, moved = _launch(rec.get("toolUseResult"), block)
        if moved and _after(rec.get("timestamp"), since):
            running.setdefault(tool, f"shell {task}")
        if task and tool in running:
            ids.tasks[tool] = task


def _launch(result, block):
    if isinstance(result, dict):
        if task := result.get("backgroundTaskId"):
            return task, True
        if task := result.get("agentId"):
            return task, False
    text = blocks_text(block.get("content"))
    match = _MOVED.search(text) or _LAUNCH.search(text)
    return match.group(1) if match else None, False


def _finish(running, ids, targets):
    for tool in list(running):
        if ids.tasks.get(tool) in targets:
            del running[tool]
