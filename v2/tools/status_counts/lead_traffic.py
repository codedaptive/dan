"""Coordinator-lead traffic in a window (briefs, hand-backs, rework), from one main session's transcript records."""

import re
from collections.abc import Iterable
from datetime import datetime, timezone

from status_counts.when import when

_TASK_ID = re.compile(r"<task-id>(.*?)</task-id>", re.DOTALL)
_ASYNC_TEXT = "Async agent launched"


def lead_traffic(records: Iterable[dict], start: datetime, end: datetime, lead_ids: set[str]) -> dict:
    """{"briefs", "handbacks", "rework"} counted in [start, end) over the whole transcript in file order.

    The whole file is read because a lead launched before the window can hand back or be reworked inside it.
    Only "assistant" and "user" records count: the same blocks are copied into other record types.
    """
    records = list(records)
    launches = {block.get("id") for record in records for block in _launch_blocks(record)}
    leads = set(lead_ids) | _launched_agents(records, launches)
    briefs, handbacks, rework = set(), set(), set()
    for position, record in enumerate(records):
        moment = when(record.get("timestamp"), timezone.utc)
        if moment is None or not start <= moment < end:
            continue
        if record.get("type") == "assistant":
            briefs.update(block.get("id") for block in _launch_blocks(record))
            rework.update(_rework(record, leads))
        elif record.get("type") == "user":
            handbacks.update(_handbacks(record, position, launches, leads))
    return {"briefs": len(briefs), "handbacks": len(handbacks), "rework": len(rework)}


def _blocks(record: dict) -> list[dict]:
    content = (record.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text") or "" for block in content if isinstance(block, dict))
    return ""


def _launch_blocks(record: dict) -> list[dict]:
    if record.get("type") != "assistant":
        return []
    return [
        block
        for block in _blocks(record)
        if block.get("type") == "tool_use"
        and block.get("name") in ("Agent", "Task")
        and (block.get("input") or {}).get("subagent_type") == "request-lead"
    ]


def _rework(record: dict, leads: set[str]) -> set:
    """Ids of the SendMessage blocks in one record that are addressed to a lead."""
    return {
        block.get("id")
        for block in _blocks(record)
        if block.get("type") == "tool_use"
        and block.get("name") == "SendMessage"
        and (block.get("input") or {}).get("to") in leads
    }


def _launch_result(record: dict) -> dict:
    result = record.get("toolUseResult")
    return result if isinstance(result, dict) else {}


def _results(record: dict, launches: set) -> list[dict]:
    return [
        block
        for block in _blocks(record)
        if block.get("type") == "tool_result" and block.get("tool_use_id") in launches
    ]


def _launched_agents(records: list[dict], launches: set) -> set[str]:
    return {
        _launch_result(record).get("agentId")
        for record in records
        if record.get("type") == "user" and _results(record, launches)
    } - {None}


def _handbacks(record: dict, position: int, launches: set, leads: set[str]) -> set:
    """Keys of the hand-backs one user record carries: a lead's task notification, or a foreground lead's result."""
    found = _notification(record, position, leads)
    if _launch_result(record).get("status") != "async_launched":
        found.update(
            ("result", block.get("tool_use_id"))
            for block in _results(record, launches)
            if not _text(block.get("content")).lstrip().startswith(_ASYNC_TEXT)
        )
    return found


def _notification(record: dict, position: int, leads: set[str]) -> set:
    """The key of a lead's task notification carried by one user record, keyed by its uuid or else its position."""
    text = _text((record.get("message") or {}).get("content"))
    if (record.get("origin") or {}).get("kind") == "task-notification" or "<task-notification>" in text:
        task = _TASK_ID.search(text)
        if task and task.group(1).strip() in leads:
            return {("notification", record.get("uuid") or position)}
    return set()
